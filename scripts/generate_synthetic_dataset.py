#!/usr/bin/env python3
"""纯标准库 PNG 合成 UI 质检测试集生成器（零 Pillow/numpy 依赖，可一键复现）。"""
from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

W, H = 320, 180


def _write_png(path: Path, rgb_rows: list[bytes]) -> None:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + row for row in rgb_rows)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _render_card(truncated: bool, overlap: bool, error_badge: bool) -> list[bytes]:
    # 暖纸背景 #F3F2E9
    canvas = [[(243, 242, 233) for _ in range(W)] for _ in range(H)]

    def fill_rect(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        for y in range(max(0, y0), min(H, y1)):
            row = canvas[y]
            for x in range(max(0, x0), min(W, x1)):
                row[x] = color

    # 主卡片
    fill_rect(20, 20, 300, 160, (255, 253, 247))
    # 顶栏标题条
    fill_rect(36, 36, 200, 52, (40, 44, 52))
    # 正文行（truncated 时模拟右边溢出裁剪到卡片边界外）
    if truncated:
        fill_rect(36, 72, 316, 84, (90, 96, 108))
        fill_rect(36, 94, 312, 106, (120, 126, 136))
    else:
        fill_rect(36, 72, 260, 84, (90, 96, 108))
        fill_rect(36, 94, 220, 106, (120, 126, 136))

    # 按钮区域（overlap 时模拟两个按钮重叠）
    fill_rect(36, 122, 126, 148, (37, 99, 235))
    if overlap:
        fill_rect(90, 128, 190, 154, (245, 158, 11))
    else:
        fill_rect(146, 122, 236, 148, (226, 232, 240))

    # 右上角状态徽章（红色报错 vs 绿色正常）
    badge_color = (220, 38, 38) if error_badge else (22, 163, 74)
    fill_rect(256, 34, 286, 54, badge_color)

    return [bytes(c for rgb in row for c in rgb) for row in canvas]


def generate(out_dir: Path) -> Path:
    img_dir = out_dir / "samples" / "generated"
    manifest_path = out_dir / "dataset" / "manifest.synthetic.jsonl"
    cases = [
        ("syn-001", False, False, False, "正常暖纸卡片"),
        ("syn-002", False, False, True, "正常排版但右上角红色报错徽章"),
        ("syn-003", True, False, False, "正文行向右溢出卡片边界（模拟截断）"),
        ("syn-004", False, True, False, "双按钮水平与垂直重叠"),
        ("syn-005", True, True, False, "截断叠加按钮重叠"),
        ("syn-006", True, False, True, "截断叠加红色报错徽章"),
        ("syn-007", False, True, True, "按钮重叠叠加红色报错徽章"),
        ("syn-008", True, True, True, "三类缺陷同时出现"),
    ]
    lines = []
    for cid, trunc, ovl, err, note in cases:
        rel_img = f"samples/generated/{cid}.png"
        _write_png(out_dir / rel_img, _render_card(trunc, ovl, err))
        lines.append(
            json.dumps(
                {
                    "id": cid,
                    "image": rel_img,
                    "expected": {
                        "truncated": trunc,
                        "overlap": ovl,
                        "has_error_badge": err,
                    },
                    "note": note,
                },
                ensure_ascii=False,
            )
        )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest_path


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    mp = generate(root)
    print(f"generated synthetic manifest: {mp}")
