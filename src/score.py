# -*- coding: utf-8 -*-
"""评分与结论。

结论只分三种，因为发行侧真正要的决策就这三个：能发、先压着、这个市场发不了。
风险分是给排序用的，不是给老板看的 KPI——它只回答「先修哪一集」。
"""
from typing import Dict, List

from .markets import get_market
from .model import Episode, Finding, MarketVerdict, SeriesReport, Severity

BLOCK_WEIGHT = 20
WARN_WEIGHT = 4
INFO_WEIGHT = 1


def verdict_for(market: str, findings: List[Finding]) -> MarketVerdict:
    rel = [f for f in findings if f.scope in (market, "*")]
    blocks = [f for f in rel if f.severity == Severity.BLOCK]
    warns = [f for f in rel if f.severity == Severity.WARN]
    if blocks:
        state = "BLOCKED"
    elif warns:
        state = "HOLD"
    else:
        state = "SHIP"
    reasons = []
    if blocks:
        reasons.append("阻断 %d 项：%s" % (len(blocks), "、".join(sorted({f.code for f in blocks}))))
    if warns:
        reasons.append("警告 %d 项：%s" % (len(warns), "、".join(sorted({f.code for f in warns}))))
    if not reasons:
        reasons.append("无阻断项与警告项")
    return MarketVerdict(market=market, verdict=state, blocks=len(blocks),
                         warns=len(warns), reasons=reasons)


def risk_score(findings: List[Finding]) -> int:
    blocks = sum(1 for f in findings if f.severity == Severity.BLOCK)
    warns = sum(1 for f in findings if f.severity == Severity.WARN)
    infos = sum(1 for f in findings if f.severity == Severity.INFO)
    raw = blocks * BLOCK_WEIGHT + warns * WARN_WEIGHT + infos * INFO_WEIGHT
    return min(100, raw)


def sort_findings(findings: List[Finding]) -> List[Finding]:
    return sorted(findings, key=lambda f: (-f.severity.rank, f.scope, f.code, f.episode_tag))


def build_verdicts(episodes: List[Episode], findings: List[Finding]) -> List[MarketVerdict]:
    markets = sorted({m for ep in episodes for m in ep.markets})
    return [verdict_for(m, findings) for m in markets]


def episode_rank(report: SeriesReport) -> List[Dict[str, object]]:
    """按集汇总，回答「先修哪一集」。"""
    rows = []
    tags = sorted({e.tag() for e in report.episodes}) or sorted({f.episode_tag for f in report.findings})
    for tag in tags:
        rel = [f for f in report.findings if f.episode_tag == tag]
        rows.append({
            "episode": tag,
            "blocks": sum(1 for f in rel if f.severity == Severity.BLOCK),
            "warns": sum(1 for f in rel if f.severity == Severity.WARN),
            "infos": sum(1 for f in rel if f.severity == Severity.INFO),
            "score": risk_score(rel),
        })
    rows.sort(key=lambda r: (-int(r["score"]), str(r["episode"])))
    return rows
