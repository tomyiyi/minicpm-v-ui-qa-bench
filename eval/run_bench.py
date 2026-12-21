#!/usr/bin/env python3
"""MiniCPM-V UI 截图质检评测脚本（标准库零依赖，可复现）。"""
from __future__ import annotations

import argparse
import base64
import json
import os
import time
import urllib.request
from pathlib import Path

PROMPT = (
    "你是一名严格的 UI 视觉质检员。请检查截图并只输出 JSON："
    '{"truncated": bool, "overlap": bool, "has_error_badge": bool, "reason": "不超过40字"}'
)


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--models", default="MiniCPM-V-4.7-1B,MiniCPM-V-4.7-35B-A3B")
    ap.add_argument("--base-url", default=os.environ.get("MODELBEST_BASE_URL", "https://api.modelbest.cn/v1"))
    args = ap.parse_args()

    api_key = os.environ.get("MODELBEST_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("请先设置 MODELBEST_API_KEY")

    rows = [json.loads(ln) for ln in Path(args.dataset).read_text(encoding="utf-8").splitlines() if ln.strip()]
    for model in [m.strip() for m in args.models.split(",") if m.strip()]:
        ok_cnt = 0
        total = 0
        for row in rows:
            img = Path(row["image"])
            if not img.is_file():
                continue
            raw, ms = query_model(args.base_url, api_key, model, img)
            total += 1
            try:
                pred = json.loads(raw.strip().strip("`").replace("json\n", "", 1))
                exp = row["expected"]
                matched = all(pred.get(k) == exp.get(k) for k in exp)
            except Exception:
                matched = False
            if matched:
                ok_cnt += 1
            print(json.dumps({"model": model, "id": row["id"], "matched": matched, "latency_ms": ms}, ensure_ascii=False))
        print(f"[SUMMARY] model={model} matched={ok_cnt}/{total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
