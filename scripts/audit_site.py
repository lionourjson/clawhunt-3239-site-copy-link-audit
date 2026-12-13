#!/usr/bin/env python3
"""
会员空间平台官网文案与链接自动化走查工具。
零外部依赖，仅使用 Python 标准库，不向境外发送任何数据。
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse


# 绝对化 / 夸大用语及推荐替换建议
ABSOLUTE_CLAIM_SUGGESTIONS: Dict[str, str] = {
    "第一": "替换为「行业领先之一」「早期」或删除序数绝对表述",
    "唯一": "替换为「特色」「核心」或说明具体适用范围",
    "保证": "替换为「致力于」「力求」「协助提升」",
    "100%": "替换为「高比例」「覆盖多数场景」或给出可核验统计口径",
    "最好": "替换为「优质」「适配度高」",
    "最优": "替换为「较优」「高效」",
    "最大": "替换为「规模较大」「覆盖较广」",
    "最强": "替换为「成熟」「稳定」",
    "最低": "替换为「极具性价比」「透明公开」",
    "最高": "替换为「高标准」「良好」",
    "最": "排查是否构成绝对化用语，建议替换为具体可量化描述",
}

# 残留待填/预留文字正则（不区分大小写）
PLACEHOLDER_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("占位", re.compile(r"占位")),
    ("lorem ipsum", re.compile(r"lorem\s+ipsum", re.IGNORECASE)),
    ("TODO", re.compile(r"\bTODO\b", re.IGNORECASE)),
    ("TBD", re.compile(r"\bTBD\b", re.IGNORECASE)),
    ("XXX", re.compile(r"\bXXX\b")),
    ("待补充", re.compile(r"待补充")),
    ("示例文字", re.compile(r"示例文字")),
    ("敬请期待", re.compile(r"敬请期待")),
]

# 常见错别字映射
TYPO_SUGGESTIONS: Dict[str, str] = {
    "帐号": "账号",
    "登陆": "登录（用于系统认证场景时）",
    "以经": "已经",
    "即然": "既然",
    "园满": "圆满",
    "做为": "作为",
    "必须品": "必需品",
}

# 中英文混排缺空格正则
CJK_LATIN_MISSING_SPACE = re.compile(
    r"([\u4e00-\u9fff][A-Za-z0-9]|[A-Za-z0-9][\u4e00-\u9fff])"
)
DUPLICATE_PUNCTUATION = re.compile(r"([。，！？；：]{2,})")


@dataclass
class LinkCheckResult:
    source_page: str
    tag: str
    attr: str
    raw_url: str
    resolved_target: str
    status: str  # "OK" | "BROKEN" | "EXTERNAL_SKIPPED"
    reason: str = ""


@dataclass
class CopyIssue:
    page: str
    category: str  # absolute_claim | placeholder | typo | spacing | punctuation | meta | dead_link
    priority: str  # P0 | P1 | P2
    snippet: str
    suggestion: str


@dataclass
class PageReport:
    page: str
    title: str
    meta_description: str
    total_links: int = 0
    broken_links: int = 0
    issues: List[CopyIssue] = field(default_factory=list)
    links: List[LinkCheckResult] = field(default_factory=list)


class SiteHTMLParser(HTMLParser):
    """提取页面文本、标题、meta description、元素 ID 及全部链接。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.in_ignored_text = False
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []
        self.meta_description: str = ""
        self.ids: Set[str] = set()
        self.links: List[Tuple[str, str, str]] = []  # (tag, attr, url)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if "id" in attr_map and attr_map["id"]:
            self.ids.add(attr_map["id"])

        tag_lower = tag.lower()
        if tag_lower == "title":
            self.in_title = True
        elif tag_lower in {"script", "style"}:
            self.in_ignored_text = True
        elif tag_lower == "meta":
            if attr_map.get("name", "").lower() == "description":
                self.meta_description = attr_map.get("content", "").strip()

        for attr_name in ("href", "src", "action"):
            if attr_name in attr_map and attr_map[attr_name].strip():
                self.links.append((tag_lower, attr_name, attr_map[attr_name].strip()))

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower == "title":
            self.in_title = False
        elif tag_lower in {"script", "style"}:
            self.in_ignored_text = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if not self.in_ignored_text:
            stripped = data.strip()
            if stripped:
                self.text_parts.append(stripped)

    @property
    def title(self) -> str:
        return "".join(self.title_parts).strip()

    @property
    def visible_text(self) -> str:
        return "\n".join(self.text_parts)


def find_absolute_claims(text: str) -> List[Tuple[str, str]]:
    """检测文本中的绝对化/夸大用语，返回 (命中词, 替换建议) 列表。"""
    findings: List[Tuple[str, str]] = []
    # 按长度降序匹配，避免「最好」同时触发「最」重复上报
    ordered_terms = sorted(ABSOLUTE_CLAIM_SUGGESTIONS.keys(), key=len, reverse=True)
    masked_text = text
    for term in ordered_terms:
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        if pattern.search(masked_text):
            findings.append((term, ABSOLUTE_CLAIM_SUGGESTIONS[term]))
            masked_text = pattern.sub(" " * len(term), masked_text)
    return findings


def find_placeholders(text: str) -> List[str]:
    """检测文本中残留的待填/预留文字。"""
    found: List[str] = []
    for label, pattern in PLACEHOLDER_PATTERNS:
        if pattern.search(text):
            found.append(label)
    return found


def find_spacing_issues(text: str) -> List[str]:
    """检测中英文/数字混排缺少半角空格的片段。"""
    snippets: List[str] = []
    for line in text.splitlines():
        for match in CJK_LATIN_MISSING_SPACE.finditer(line):
            start = max(0, match.start() - 4)
            end = min(len(line), match.end() + 4)
            snippet = line[start:end].strip()
            if snippet not in snippets:
                snippets.append(snippet)
    return snippets


def _parse_all_pages(site_dir: Path) -> Dict[str, Tuple[Path, SiteHTMLParser]]:
    parsed: Dict[str, Tuple[Path, SiteHTMLParser]] = {}
    for html_file in sorted(site_dir.rglob("*.html")):
        rel = html_file.relative_to(site_dir).as_posix()
        parser = SiteHTMLParser()
        parser.feed(html_file.read_text(encoding="utf-8"))
        parsed[rel] = (html_file, parser)
    return parsed


def _check_single_link(
    source_rel: str,
    tag: str,
    attr: str,
    raw_url: str,
    site_dir: Path,
    parsed_pages: Dict[str, Tuple[Path, SiteHTMLParser]],
) -> LinkCheckResult:
    if raw_url.startswith(("mailto:", "tel:", "javascript:")):
        return LinkCheckResult(source_rel, tag, attr, raw_url, raw_url, "OK", "协议链接跳过文件校验")

    parsed_url = urlparse(raw_url)
    if parsed_url.scheme in {"http", "https"}:
        return LinkCheckResult(
            source_rel, tag, attr, raw_url, raw_url, "EXTERNAL_SKIPPED", "离线静态走查未发起外网请求"
        )

    source_dir = (site_dir / source_rel).parent
    if not parsed_url.path:
        target_file = site_dir / source_rel
    else:
        target_file = (source_dir / parsed_url.path).resolve()

    try:
        target_rel = target_file.relative_to(site_dir.resolve()).as_posix()
    except ValueError:
        return LinkCheckResult(
            source_rel, tag, attr, raw_url, str(target_file), "BROKEN", "链接越界指向站点目录之外"
        )

    if not target_file.exists():
        return LinkCheckResult(
            source_rel, tag, attr, raw_url, target_rel, "BROKEN", "目标文件不存在 (404)"
        )

    if parsed_url.fragment:
        if target_rel in parsed_pages:
            target_ids = parsed_pages[target_rel][1].ids
            if parsed_url.fragment not in target_ids:
                return LinkCheckResult(
                    source_rel,
                    tag,
                    attr,
                    raw_url,
                    f"{target_rel}#{parsed_url.fragment}",
                    "BROKEN",
                    f"目标页面缺少锚点 id='{parsed_url.fragment}'",
                )

    resolved_display = f"{target_rel}#{parsed_url.fragment}" if parsed_url.fragment else target_rel
    return LinkCheckResult(source_rel, tag, attr, raw_url, resolved_display, "OK")


def audit_site(site_dir: Path) -> Dict[str, object]:
    """对指定静态站点目录执行完整文案与死链走查，返回结构化报告字典。"""
    site_dir = site_dir.resolve()
    parsed_pages = _parse_all_pages(site_dir)
    page_reports: List[PageReport] = []

    for rel, (_, parser) in parsed_pages.items():
        report = PageReport(
            page=rel,
            title=parser.title,
            meta_description=parser.meta_description,
        )

        # 1. 页面标题与描述检查
        if not parser.title:
            report.issues.append(
                CopyIssue(rel, "meta", "P1", "<title> 缺失或为空", "补充准确且包含业务核心词的页面标题")
            )
        if not parser.meta_description:
            report.issues.append(
                CopyIssue(
                    rel,
                    "meta",
                    "P1",
                    "<meta name='description'> 缺失或为空",
                    "补充 30-120 字页面摘要描述，便于搜索与分享展示",
                )
            )

        text = parser.visible_text

        # 2. 绝对化用语检查
        for term, suggestion in find_absolute_claims(text):
            report.issues.append(
                CopyIssue(rel, "absolute_claim", "P0", f"绝对化用语：{term}", suggestion)
            )

        # 3. 残留待填/预留文字检查
        for ph in find_placeholders(text):
            report.issues.append(
                CopyIssue(rel, "placeholder", "P0", f"残留待填文字：{ph}", "替换为正式业务文案或删除")
            )

        # 4. 错别字检查
        for typo, fix in TYPO_SUGGESTIONS.items():
            if typo in text:
                report.issues.append(
                    CopyIssue(rel, "typo", "P1", f"疑似错别字：{typo}", f"建议修改为「{fix}」")
                )

        # 5. 重复标点检查
        for dup in DUPLICATE_PUNCTUATION.findall(text):
            report.issues.append(
                CopyIssue(rel, "punctuation", "P2", f"连续重复标点：{dup}", "保留单个规范中文标点")
            )

        # 6. 中英文混排空格检查
        for snippet in find_spacing_issues(text):
            report.issues.append(
                CopyIssue(
                    rel,
                    "spacing",
                    "P2",
                    f"中英文/数字混排缺空格：{snippet}",
                    "在中文与英文/数字之间补充半角空格",
                )
            )

        # 7. 死链检查
        for tag, attr, raw_url in parser.links:
            link_res = _check_single_link(rel, tag, attr, raw_url, site_dir, parsed_pages)
            report.links.append(link_res)
            report.total_links += 1
            if link_res.status == "BROKEN":
                report.broken_links += 1
                report.issues.append(
                    CopyIssue(
                        rel,
                        "dead_link",
                        "P0",
                        f"死链 [{tag} {attr}='{raw_url}']",
                        f"修复链接目标：{link_res.reason}",
                    )
                )

        page_reports.append(report)

    total_pages = len(page_reports)
    total_links = sum(p.total_links for p in page_reports)
    total_broken = sum(p.broken_links for p in page_reports)
    total_issues = sum(len(p.issues) for p in page_reports)

    return {
        "summary": {
            "total_pages": total_pages,
            "total_links": total_links,
            "broken_links": total_broken,
            "total_issues": total_issues,
            "status": "PASS" if total_broken == 0 and total_issues == 0 else "ISSUES_FOUND",
        },
        "pages": [asdict(p) for p in page_reports],
    }


def write_outputs(
    report: Dict[str, object],
    json_out: Optional[Path] = None,
    csv_out: Optional[Path] = None,
) -> None:
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if csv_out is not None:
        csv_out.parent.mkdir(parents=True, exist_ok=True)
        with csv_out.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["page", "category", "priority", "snippet", "suggestion"])
            for page in report["pages"]:  # type: ignore[index]
                for issue in page["issues"]:
                    writer.writerow(
                        [
                            issue["page"],
                            issue["category"],
                            issue["priority"],
                            issue["snippet"],
                            issue["suggestion"],
                        ]
                    )


def format_console_summary(report: Dict[str, object]) -> str:
    summary = report["summary"]  # type: ignore[index]
    lines = [
        "=== 官网文案与链接走查报告 (audit_site.py) ===",
        f"扫描页面数: {summary['total_pages']}",
        f"检查链接总数: {summary['total_links']}",
        f"死链数量: {summary['broken_links']}",
        f"遗留问题总数: {summary['total_issues']}",
        f"走查结论: {summary['status']}",
        "",
    ]
    for page in report["pages"]:  # type: ignore[index]
        lines.append(
            f"- {page['page']} | 链接: {page['total_links']} (死链 {page['broken_links']}) | "
            f"标题: {'OK' if page['title'] else 'MISSING'} | 描述: {'OK' if page['meta_description'] else 'MISSING'} | "
            f"问题数: {len(page['issues'])}"
        )
        for issue in page["issues"]:
            lines.append(
                f"    [{issue['priority']}] ({issue['category']}) {issue['snippet']} -> {issue['suggestion']}"
            )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="会员空间平台官网文案与死链走查工具")
    parser.add_argument(
        "--site-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "site_mock",
        help="待走查的静态站点目录（默认: site_mock）",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="可选：导出 JSON 报告路径")
    parser.add_argument("--csv-out", type=Path, default=None, help="可选：导出 CSV 问题清单路径")
    args = parser.parse_args()

    report = audit_site(args.site_dir)
    write_outputs(report, json_out=args.json_out, csv_out=args.csv_out)
    print(format_console_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
