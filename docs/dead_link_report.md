# 会员空间平台 · 官网死链检查报告（S4-UAT-020）

## 1. 检查概述

- **检查工具**：`scripts/audit_site.py`（静态 HTML 解析与全量链接/锚点可达性校验）
- **检查范围**：`site_mock/` 全部 6 个 HTML 页面（`index.html`、`spaces.html`、`membership.html`、`events.html`、`about.html`、`join.html`）
- **检查对象**：页面内全部 `<a href>`、`<link href>`、`<form action>` 等站内路径与 `#anchor` 锚点
- **结构化明细**：详见同目录 [dead_link_report.json](dead_link_report.json)

## 2. 汇总结果（按页面）

| 页面 | 检查链接数 | 死链数 | `<title>` 状态 | `<meta description>` 状态 | 优先级 | 结论 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `about.html` | 10 | 0 | OK | OK | - | PASS |
| `events.html` | 11 | 0 | OK | OK | - | PASS |
| `index.html` | 14 | 0 | OK | OK | - | PASS |
| `join.html` | 11 | 0 | OK | OK | - | PASS |
| `membership.html` | 11 | 0 | OK | OK | - | PASS |
| `spaces.html` | 11 | 0 | OK | OK | - | PASS |
| **合计** | **68** | **0** | **6/6** | **6/6** | - | **PASS** |

## 3. 工具真实输出

执行命令：

```bash
python scripts/audit_site.py --json-out docs/dead_link_report.json
```

终端输出：

```text
=== 官网文案与链接走查报告 (audit_site.py) ===
扫描页面数: 6
检查链接总数: 68
死链数量: 0
遗留问题总数: 0
走查结论: PASS

- about.html | 链接: 10 (死链 0) | 标题: OK | 描述: OK | 问题数: 0
- events.html | 链接: 11 (死链 0) | 标题: OK | 描述: OK | 问题数: 0
- index.html | 链接: 14 (死链 0) | 标题: OK | 描述: OK | 问题数: 0
- join.html | 链接: 11 (死链 0) | 标题: OK | 描述: OK | 问题数: 0
- membership.html | 链接: 11 (死链 0) | 标题: OK | 描述: OK | 问题数: 0
- spaces.html | 链接: 11 (死链 0) | 标题: OK | 描述: OK | 问题数: 0
```
