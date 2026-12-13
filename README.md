# 会员空间平台 · 官网文案与链接走查（S4-UAT-020）

本项目面向「会员空间平台」官网（依赖 `S4-SITE` 静态模拟站点），提供自动化文案与死链走查脚本、静态官网模拟页面、按页面汇总的文案问题清单与死链检查报告，以及对应的自动化验收测试。

## 目录结构

```text
.
├── site_mock/                  # S4-SITE 官网静态模拟页面（已整改清零）
│   ├── assets/style.css        # 公共样式表
│   ├── index.html              # 首页
│   ├── spaces.html             # 空间与工位
│   ├── membership.html         # 会员服务与权益
│   ├── events.html             # 产业活动与路演
│   ├── about.html              # 关于平台
│   └── join.html               # 入会申请与联系我们
├── scripts/
│   └── audit_site.py           # 官网文案与死链自动化走查工具（纯标准库）
├── docs/
│   ├── copy_issue_list.md      # 官网文案问题清单（Markdown）
│   ├── copy_issue_list.csv     # 官网文案问题清单（CSV）
│   ├── dead_link_report.md     # 死链检查结果报告（Markdown）
│   └── dead_link_report.json   # 死链检查结构化输出（JSON）
├── tests/
│   └── test_site_audit.py      # 验收标准自动化测试
├── .gitignore
└── README.md
```

## 依赖与对接说明

- **依赖工单**：`S4-SITE`（官网与入会申请）。当前使用 `site_mock/` 作为静态站点桩进行走查与验证；`site_mock/join.html` 中的入会表单以本地 `#submit-receipt` 锚点模拟回执，联调生产环境时对接 `/api/v1/site/applications`。
- **隐私与数据安全**：全部页面与测试数据均为虚构示例，不包含任何真实企业或个人信息；走查工具仅使用 Python 标准库，无向境外发送数据的第三方依赖。

## 运行与测试方法

1. 运行官网文案与死链走查工具：

```bash
python scripts/audit_site.py --json-out docs/dead_link_report.json
```

2. 运行自动化验收测试：

```bash
python -m pytest -v
```

## 测试结果

```text
collecting ... collected 4 items

tests/test_site_audit.py::test_dead_link_coverage_and_zero_broken_links PASSED [ 25%]
tests/test_site_audit.py::test_absolute_claims_detection_and_clean_site PASSED [ 50%]
tests/test_site_audit.py::test_no_residual_placeholder_text_and_meta_complete PASSED [ 75%]
tests/test_site_audit.py::test_negative_fixtures_detected_by_auditor PASSED [100%]

============================== 4 passed in 0.42s ==============================
```
