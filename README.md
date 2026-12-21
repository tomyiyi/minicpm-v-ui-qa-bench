# MiniCPM-V UI 截图质检轻量多模态评测基准（UI-QA-Bench）

![minicpm-v-ui-qa-bench cover](assets/cover.png)


> 作者：汤彪龙（tom） · 个人开发者 · 联系邮箱：`6691770@qq.com`
>
> 面向 OpenBMB 火种计划 · 学术赛道（评测基准与复现方向）：对比轻量多模态模型 `MiniCPM-V-4.7-1B` 与 `MiniCPM-V-4.7-35B-A3B` 在真实桌面/Web UI 截图质检任务中的准确率、幻觉率与首包时延。

## 评测维度
| 维度 | 说明 | 计分方式 |
| --- | --- | --- |
| 文本截断检测 | 识别被容器裁剪/省略但影响语义的文本 | Precision / Recall / F1 |
| 布局重叠与错位 | 识别弹窗遮挡、按钮错位、导航溢出 | 二分类准确率 |
| 状态徽章一致性 | 核对截图内红/绿状态灯与报错文字是否自洽 | 精确匹配率 |
| 推理时延与成本 | 端到端响应延迟（ms）与 Token 消耗 | P50 / P95 时延 |

## 快速运行与复现
```bash
# 1. 一键生成 8 张零依赖合成 UI 质检测试样本（纯标准库 PNG 生成）
python3 scripts/generate_synthetic_dataset.py

# 2. 离线管道自检（无需 API Key）
python3 eval/run_bench.py --dataset dataset/manifest.synthetic.jsonl --dry-run --report-md reports/dry_run.md

# 3. 连接真实 ModelBest API 评测
export MODELBEST_API_KEY="your_api_key_here"
python3 eval/run_bench.py --dataset dataset/manifest.synthetic.jsonl --models MiniCPM-V-4.7-1B,MiniCPM-V-4.7-35B-A3B --report-md reports/latest.md

# 4. 单元测试
python3 -m unittest discover -s tests -v
```

## 目录结构
- `eval/run_bench.py`：可复现评测驱动脚本（Precision / Recall / F1 / P50 / P95 / Markdown 报告 / `--dry-run`）
- `scripts/generate_synthetic_dataset.py`：零依赖 PNG 合成数据集生成器（覆盖截断、按钮重叠、报错徽章组合）
- `dataset/manifest.example.jsonl`：脱敏样例标注规范
- `tests/test_bench.py`：指标计算、JSON 容错提取与样本生成单元测试

## 致谢
感谢 OpenBMB 社区与面壁书院提供火种计划学术赛道支持。

## 实测对比结果（`MiniCPM-V-4.7-35B-A3B`，2026-12-21）

| 实验轮次 | 数据集 | 精确匹配率 | `truncated` F1 | `overlap` F1 | `error_badge` F1 | P50 / P95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **v1 Baseline** | 抽象纯色块合成图（8 张） | `0.250` (2/8) | `0.000` | `1.000` | `0.000` | `658 / 863 ms` |
| **v2 中文真实 UI** | 含中文文案/按钮/徽章 UI 图（8 张） | **`1.000`** (8/8) | **`1.000`** | **`1.000`** | **`1.000`** | `825 / 1044 ms` |

详细报告见 [eval/results_2026-12-21_35b.md](eval/results_2026-12-21_35b.md) 与 [eval/results_2026-12-21_35b_v2_zh.md](eval/results_2026-12-21_35b_v2_zh.md)。
