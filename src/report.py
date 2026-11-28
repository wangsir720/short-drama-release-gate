# -*- coding: utf-8 -*-
"""报告输出：markdown 报告 + summary.csv。

报告写给两类人看：发行运营看结论，后期看要改哪一条。
所以先给结论，再给按集排序，最后才是逐条明细。
"""
import csv
import os
from typing import Dict, List

from .model import SeriesReport, Severity
from .score import episode_rank


def render_markdown(report: SeriesReport) -> List[str]:
    lines: List[str] = []
    blocks = report.by_severity(Severity.BLOCK)
    warns = report.by_severity(Severity.WARN)
    infos = report.by_severity(Severity.INFO)

    ship = [v.market for v in report.verdicts if v.verdict == "SHIP"]
    hold = [v.market for v in report.verdicts if v.verdict == "HOLD"]
    blocked = [v.market for v in report.verdicts if v.verdict == "BLOCKED"]

    lines.append("# 上线体检报告：%s" % report.series_id)
    lines.append("")
    summary = []
    if ship:
        summary.append("可直接发：%s" % "、".join(ship))
    if hold:
        summary.append("压着改：%s" % "、".join(hold))
    if blocked:
        summary.append("发不了：%s" % "、".join(blocked))
    lines.append("结论：%s。阻断 %d 项，警告 %d 项，建议 %d 项，风险分 %d。"
                 % ("；".join(summary) if summary else "无数据",
                    len(blocks), len(warns), len(infos), report.risk_score))
    lines.append("")

    lines.append("## 分市场结论")
    lines.append("")
    lines.append("| 市场 | 结论 | 阻断 | 警告 | 依据 |")
    lines.append("|---|---|---|---|---|")
    for v in report.verdicts:
        lines.append("| %s | %s | %d | %d | %s |"
                     % (v.market, _cn(v.verdict), v.blocks, v.warns, "；".join(v.reasons)))
    lines.append("")

    lines.append("## 按集排优先级")
    lines.append("")
    lines.append("| 集 | 阻断 | 警告 | 建议 | 风险分 |")
    lines.append("|---|---|---|---|---|")
    for row in episode_rank(report):
        lines.append("| %s | %d | %d | %d | %d |"
                     % (row["episode"], row["blocks"], row["warns"], row["infos"], row["score"]))
    lines.append("")

    for title, items in (("阻断项（上线后补不回来）", blocks),
                         ("警告项（能改，但会掉留存或转化）", warns),
                         ("建议项", infos)):
        lines.append("## %s" % title)
        lines.append("")
        if not items:
            lines.append("无。")
            lines.append("")
            continue
        lines.append("| 代码 | 集 | 市场 | 问题 | 怎么改 |")
        lines.append("|---|---|---|---|---|")
        for f in items:
            lines.append("| %s | %s | %s | %s | %s |"
                         % (f.code, f.episode_tag, "全市场" if f.scope == "*" else f.scope,
                            f.message, f.fix or "-"))
        lines.append("")

    if report.notes:
        lines.append("## 口径说明")
        lines.append("")
        for n in report.notes:
            lines.append("- %s" % n)
        lines.append("")
    return lines


def _cn(verdict: str) -> str:
    return {"SHIP": "可上线", "HOLD": "压着改", "BLOCKED": "不可上线"}.get(verdict, verdict)


def summary_rows(report: SeriesReport) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    for v in report.verdicts:
        rel = [f for f in report.findings if f.scope in (v.market, "*")]
        rows.append({
            "series": report.series_id,
            "market": v.market,
            "verdict": v.verdict,
            "blocks": str(v.blocks),
            "warns": str(v.warns),
            "risk_score": str(report.risk_score),
            "block_codes": " ".join(sorted({f.code for f in rel if f.severity == Severity.BLOCK})),
            "warn_codes": " ".join(sorted({f.code for f in rel if f.severity == Severity.WARN})),
        })
    return rows


def write_outputs(report: SeriesReport, outdir: str, write: bool = True) -> Dict[str, str]:
    paths = {
        "markdown": os.path.join(outdir, "%s-体检报告.md" % report.series_id),
        "summary": os.path.join(outdir, "summary.csv"),
    }
    if not write:
        return paths

    os.makedirs(outdir, exist_ok=True)
    with open(paths["markdown"], "w", encoding="utf-8") as f:
        f.write("\n".join(render_markdown(report)))

    rows = summary_rows(report)
    new_file = not os.path.exists(paths["summary"])
    with open(paths["summary"], "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else
                                ["series", "market", "verdict", "blocks", "warns",
                                 "risk_score", "block_codes", "warn_codes"])
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    return paths
