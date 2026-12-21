#!/usr/bin/env python3
"""MiniCPM-V UI 截图质检评测脚本（标准库零依赖，支持 F1 / P50 / P95 / Markdown 报告 / --dry-run）。"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import time
import urllib.request
from pathlib import Path

PROMPT = (
    "你是一名严格的 UI 视觉质检员。请检查截图并只输出 JSON："
    '{"truncated": bool, "overlap": bool, "has_error_badge": bool, "reason": "不超过40字"}'
)
JSON_RE = re.compile(r"\{.*\}", re.S)
KEYS = ("truncated", "overlap", "has_error_badge")


def extract_json_object(raw: str) -> dict | None:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    m = JSON_RE.search(text)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def compute_metrics(records: list[dict]) -> dict:
    total = len(records)
    if total == 0:
        return {"total": 0, "exact_match": 0.0, "p50_ms": 0, "p95_ms": 0, "per_field": {}}
    exact = sum(1 for r in records if r["matched"])
    latencies = sorted(r["latency_ms"] for r in records)
    p50 = latencies[len(latencies) // 2]
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
    per_field = {}
    for k in KEYS:
        tp = sum(1 for r in records if r["expected"].get(k) is True and r["pred"].get(k) is True)
        fp = sum(1 for r in records if r["expected"].get(k) is False and r["pred"].get(k) is True)
        fn = sum(1 for r in records if r["expected"].get(k) is True and r["pred"].get(k) is False)
        prec = tp / (tp + fp) if (tp + fp) else 1.0
        rec = tp / (tp + fn) if (tp + fn) else 1.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        per_field[k] = {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3)}
    return {
        "total": total,
        "exact_match": round(exact / total, 3),
        "p50_ms": p50,
        "p95_ms": p95,
        "per_field": per_field,
    }


def query_model(base_url: str, api_key: str, model: str, img_path: Path) -> tuple[str, int]:
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    body = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                ],
            }
        ],
        "temperature": 0.0,
    }
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    latency_ms = int((time.time() - t0) * 1000)
    return data["choices"][0]["message"]["content"], latency_ms


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--models", default="MiniCPM-V-4.7-1B,MiniCPM-V-4.7-35B-A3B")
    ap.add_argument("--base-url", default=os.environ.get("MODELBEST_BASE_URL", "https://api.modelbest.cn/v1"))
    ap.add_argument("--report-md", default="")
    ap.add_argument("--dry-run", action="store_true", help="离线管道校验模式（不调用远程 API）")
    args = ap.parse_args(argv)

    api_key = os.environ.get("MODELBEST_API_KEY", "").strip()
    if not args.dry_run and not api_key:
        raise RuntimeError("请先设置 MODELBEST_API_KEY，或传 --dry-run 跑离线管道校验")

    ds_path = Path(args.dataset)
    rows = [json.loads(ln) for ln in ds_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    base_dir = ds_path.resolve().parents[1] if ds_path.parent.name == "dataset" else ds_path.resolve().parent
    summaries = []

    for model in [m.strip() for m in args.models.split(",") if m.strip()]:
        records = []
        for row in rows:
            img = Path(row["image"])
            if not img.is_file():
                img = base_dir / row["image"]
            if not img.is_file():
                continue
            if args.dry_run:
                raw, ms = json.dumps(row["expected"]), 0
            else:
                raw, ms = query_model(args.base_url, api_key, model, img)
            pred = extract_json_object(raw) or {}
            exp = row["expected"]
            matched = all(pred.get(k) == exp.get(k) for k in KEYS)
            rec = {"model": model, "id": row["id"], "matched": matched, "latency_ms": ms, "expected": exp, "pred": pred}
            records.append(rec)
            print(json.dumps({"model": model, "id": row["id"], "matched": matched, "latency_ms": ms}, ensure_ascii=False))
        metrics = compute_metrics(records)
        summaries.append((model, metrics))
        print(f"[SUMMARY] model={model} exact={metrics['exact_match']} p50_ms={metrics['p50_ms']} p95_ms={metrics['p95_ms']} total={metrics['total']}")

    if args.report_md:
        out = ["# UI-QA-Bench 评测报告", "", "| 模型 | 样本数 | 精确匹配率 | P50 (ms) | P95 (ms) | truncated F1 | overlap F1 | error_badge F1 |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for model, m in summaries:
            pf = m["per_field"]
            out.append(
                f"| `{model}` | {m['total']} | {m['exact_match']:.3f} | {m['p50_ms']} | {m['p95_ms']} | "
                f"{pf.get('truncated', {}).get('f1', 0):.3f} | {pf.get('overlap', {}).get('f1', 0):.3f} | {pf.get('has_error_badge', {}).get('f1', 0):.3f} |"
            )
        rp = Path(args.report_md)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text("\n".join(out) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
