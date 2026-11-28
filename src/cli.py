# -*- coding: utf-8 -*-
"""命令行入口。

退出码约定：有阻断项返回 1，否则 0 —— 这样可以直接挂到发布流水线里当门禁，
而不是靠人再看一遍报告。
"""
import argparse
import json
import os
import sys
from typing import Dict, List

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src import checks, loader, report as rp, score
    from src.model import Finding, SeriesReport, Severity
else:
    from . import checks, loader, report as rp, score
    from .model import Finding, SeriesReport, Severity

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(HERE, "data", "series")
DEFAULT_OUT = os.path.join(HERE, "output")

NOTES = [
    "严重度按「上线后还能不能补救」定：埋点缺失与多语言轴错位判阻断，因为它上线即永久失真。",
    "分级结论按市场分别出，同一集在 A 市场能发、B 市场不能发是常态。",
    "语速与行宽取该集覆盖市场里最严格的那个阈值，并标出是哪个市场。",
    "卡点前的信息密度用该集字幕条数衡量，因为制作侧不一定给信息点标注，字幕一定有。",
]


def collect(paths: List[str], directory: str) -> List[str]:
    if paths:
        return paths
    return loader.discover(directory)


def group_by_series(files: List[str]):
    """按 series_id 分组：不同剧的结论不能混在一张表里。"""
    episodes, errors = loader.load_series(files)
    buckets: Dict[str, list] = {}
    for ep in episodes:
        buckets.setdefault(ep.series_id, []).append(ep)
    return buckets, errors


def run_series(series_id: str, episodes: list, errors: List[str]) -> SeriesReport:
    rep = SeriesReport(series_id=series_id, episodes=episodes, notes=list(NOTES))
    for e in errors:
        rep.findings.append(Finding(
            code="C00_SCHEMA", severity=Severity.BLOCK, scope="*",
            episode_tag="-", message=e, fix="按 data/series 的字段说明补齐",
        ))
    for ep in episodes:
        rep.add(checks.check_episode(ep))
    rep.findings = score.sort_findings(rep.findings)
    rep.verdicts = score.build_verdicts(episodes, rep.findings)
    rep.risk_score = score.risk_score(rep.findings)
    return rep


def main(argv: List[str] = None) -> int:
    ap = argparse.ArgumentParser(description="短剧上线体检")
    ap.add_argument("--case", action="append", default=[], help="单个清单文件，可重复")
    ap.add_argument("--dir", default=DEFAULT_DIR, help="清单目录，默认 data/series")
    ap.add_argument("--out", default=DEFAULT_OUT, help="输出目录")
    ap.add_argument("--check-only", action="store_true", help="只跑检查，不写任何文件")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出机器可读结果")
    ap.add_argument("--quiet", action="store_true", help="只输出结论行")
    args = ap.parse_args(argv)

    files = collect(args.case, args.dir)
    if not files:
        print("没找到清单文件：%s" % args.dir)
        return 2

    buckets, errors = group_by_series(files)
    if not buckets:
        print("清单里没有可解析的剧集：%s" % "；".join(errors) if errors else "空清单")
        return 2

    reports = [run_series(sid, eps, errors) for sid, eps in sorted(buckets.items())]

    if args.json:
        payload = []
        for rep in reports:
            payload.append({
                "series": rep.series_id,
                "risk_score": rep.risk_score,
                "verdicts": [
                    {"market": v.market, "verdict": v.verdict, "blocks": v.blocks, "warns": v.warns}
                    for v in rep.verdicts
                ],
                "findings": [f.as_row() for f in rep.findings],
            })
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for rep in reports:
            if not args.quiet:
                print("\n".join(rp.render_markdown(rep)))
            blocks = rep.by_severity(Severity.BLOCK)
            warns = rep.by_severity(Severity.WARN)
            infos = rep.by_severity(Severity.INFO)
            verdict = " ｜ ".join("%s=%s" % (v.market, v.verdict) for v in rep.verdicts)
            print("==" * 30)
            print("%s ｜ %s ｜ 阻断 %d 警告 %d 建议 %d ｜ 风险分 %d"
                  % (rep.series_id, verdict, len(blocks), len(warns), len(infos), rep.risk_score))

    if not args.check_only:
        for rep in reports:
            paths = rp.write_outputs(rep, args.out)
            if not args.quiet:
                print("报告：%s" % paths["markdown"])
                print("汇总：%s" % paths["summary"])

    return 1 if any(r.by_severity(Severity.BLOCK) for r in reports) else 0


if __name__ == "__main__":
    sys.exit(main())
