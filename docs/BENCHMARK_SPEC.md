# UI-QA-Bench 评测集构建与复现规范

## 1. 样本字段规范（JSONL）
每行一条样本：
```json
{"id": "syn-001", "image": "samples/generated/syn-001.png", "expected": {"truncated": false, "overlap": false, "has_error_badge": false}, "note": "正常暖纸卡片"}
```

## 2. 缺陷定义
- `truncated`：文字/条块超出卡片内容边界被裁剪。
- `overlap`：两个及以上可交互控件发生矩形重叠。
- `has_error_badge`：界面出现红色错误徽章或告警状态灯。

## 3. 指标口径
- **精确匹配率（Exact Match）**：3 个布尔字段同时与真值一致的样本占比。
- **P50 / P95 时延**：端到端 HTTP 调用毫秒数分位数。
- **分字段 F1**：分别计算 `truncated` / `overlap` / `has_error_badge` 的 Precision / Recall / F1。

## 4. 隐私与脱敏底线
真实桌面截图公开前必须遮挡邮箱、密钥、聊天记录与个人身份信息；未脱敏样本严禁提交至公开仓库。
