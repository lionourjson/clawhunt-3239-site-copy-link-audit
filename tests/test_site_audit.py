"""官网文案与死链走查验收测试。"""

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import audit_site  # noqa: E402


EXPECTED_PAGES = {
    "index.html",
    "spaces.html",
    "membership.html",
    "events.html",
    "about.html",
    "join.html",
}


def test_dead_link_coverage_and_zero_broken_links():
    """验收标准 1：死链检查覆盖全部页面链接并附工具输出，且全部链接可达（无 404）。"""
    site_dir = ROOT_DIR / "site_mock"
    report = audit_site.audit_site(site_dir)

    scanned_pages = {p["page"] for p in report["pages"]}
    assert scanned_pages == EXPECTED_PAGES
    assert report["summary"]["total_pages"] == 6
    assert report["summary"]["total_links"] >= 60
    assert report["summary"]["broken_links"] == 0

    for page in report["pages"]:
        assert page["total_links"] > 0
        assert page["broken_links"] == 0
        for link in page["links"]:
            assert link["status"] == "OK"

    # 验证已留存的工具 JSON 输出与当前扫描结果一致
    json_report_path = ROOT_DIR / "docs" / "dead_link_report.json"
    assert json_report_path.exists()
    saved_report = json.loads(json_report_path.read_text(encoding="utf-8"))
    assert saved_report["summary"]["total_pages"] == report["summary"]["total_pages"]
    assert saved_report["summary"]["total_links"] == report["summary"]["total_links"]
    assert saved_report["summary"]["broken_links"] == 0


def test_absolute_claims_detection_and_clean_site():
    """验收标准 2：绝对化用语全部列出并给出替换建议，且当前站点无遗留绝对化用语。"""
    sample = "我们是行业第一、唯一的平台，提供最优方案，保证100%满意。"
    findings = audit_site.find_absolute_claims(sample)
    found_terms = {term for term, _ in findings}

    assert {"第一", "唯一", "最优", "保证", "100%"}.issubset(found_terms)
    for _, suggestion in findings:
        assert suggestion.strip()

    # 验证当前 site_mock 无绝对化用语遗留
    report = audit_site.audit_site(ROOT_DIR / "site_mock")
    for page in report["pages"]:
        abs_issues = [i for i in page["issues"] if i["category"] == "absolute_claim"]
        assert abs_issues == []


def test_no_residual_placeholder_text_and_meta_complete():
    """验收标准 3：没有残留的待填/预留文字，且页面标题、描述、排版均规范。"""
    report = audit_site.audit_site(ROOT_DIR / "site_mock")
    assert report["summary"]["status"] == "PASS"
    assert report["summary"]["total_issues"] == 0

    for page in report["pages"]:
        assert page["title"].strip() != ""
        assert page["meta_description"].strip() != ""
        assert page["issues"] == []


def test_negative_fixtures_detected_by_auditor(tmp_path: Path):
    """验证走查工具能够准确捕获死链、绝对化用语、缺空格与待填文字。"""
    bad_html = tmp_path / "bad.html"
    bad_html.write_text(
        """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title></title></head>
<body>
  <p>最好服务，TODO待补充，CRM系统，请访问<a href="missing.html">缺失页</a>。</p>
</body>
</html>
""",
        encoding="utf-8",
    )

    report = audit_site.audit_site(tmp_path)
    categories = {issue["category"] for issue in report["pages"][0]["issues"]}
    assert "dead_link" in categories
    assert "absolute_claim" in categories
    assert "placeholder" in categories
    assert "spacing" in categories
    assert "meta" in categories
    assert report["summary"]["broken_links"] == 1
