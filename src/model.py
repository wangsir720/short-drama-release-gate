# -*- coding: utf-8 -*-
"""数据结构。

一集短剧上线海外前，要同时通过四类关卡：字幕可读、内容分级、付费卡点、埋点契约。
这四类问题的代价完全不同——字幕错了能改，埋点缺了上线就永远补不回来，
所以严重度不是按「看起来严重」排，而是按「上线后还能不能修」排。
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Severity(str, Enum):
    BLOCK = "BLOCK"      # 上线后无法补救，必须上线前解决
    WARN = "WARN"        # 能补救，但会损失留存或转化
    INFO = "INFO"        # 建议项，不影响上线

    @property
    def rank(self) -> int:
        return {"BLOCK": 3, "WARN": 2, "INFO": 1}[self.value]


SEVERITY_ORDER = {s.value: s.rank for s in Severity}


@dataclass
class Cue:
    start: float
    end: float
    text: str

    @property
    def span(self) -> float:
        return round(self.end - self.start, 3)

    def width(self) -> int:
        """西文按字符数，中日韩按全角宽度 2 计，避免中英混排被低估。"""
        n = 0
        for ch in self.text:
            n += 2 if _is_wide(ch) else 1
        return n


def _is_wide(ch: str) -> bool:
    code = ord(ch)
    return (
        0x1100 <= code <= 0x115F
        or 0x2E80 <= code <= 0xA4CF
        or 0xAC00 <= code <= 0xD7A3
        or 0xF900 <= code <= 0xFAFF
        or 0xFE30 <= code <= 0xFE4F
        or 0xFF00 <= code <= 0xFF60
        or 0xFFE0 <= code <= 0xFFE6
    )


@dataclass
class Paywall:
    """付费卡点配置。短剧的转化几乎全压在这三个数上。"""
    free_episodes: int = 0
    unlock_episode: int = 0
    cliffhanger_at: float = 0.0        # 悬念落点，秒
    unlock_price_usd: float = 0.0

    def gap_from_end(self, duration: float) -> float:
        return round(duration - self.cliffhanger_at, 2)


@dataclass
class Assets:
    cover_text: str = ""
    cover_ratio: str = "9:16"
    safe_area_ok: bool = True

    @property
    def cover_width(self) -> int:
        return Cue(0, 0, self.cover_text).width()


@dataclass
class Episode:
    series_id: str
    episode: int
    duration_sec: float = 0.0
    markets: List[str] = field(default_factory=list)
    languages: List[str] = field(default_factory=list)
    grade: Dict[str, str] = field(default_factory=dict)
    cues: Dict[str, List[Cue]] = field(default_factory=dict)
    paywall: Paywall = field(default_factory=Paywall)
    assets: Assets = field(default_factory=Assets)
    telemetry: List[str] = field(default_factory=list)
    content_flags: List[str] = field(default_factory=list)
    hook_events: List[float] = field(default_factory=list)   # 前段发生「有信息量的事」的时间点

    def tag(self) -> str:
        return "%s-E%02d" % (self.series_id, self.episode)

    def cue_count(self, lang: str) -> int:
        return len(self.cues.get(lang, []))


@dataclass
class Finding:
    code: str
    severity: Severity
    scope: str            # 市场代码，或 "*" 表示全市场
    episode_tag: str
    message: str
    fix: str = ""
    detail: Dict[str, Any] = field(default_factory=dict)

    def as_row(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "scope": self.scope,
            "episode": self.episode_tag,
            "message": self.message,
            "fix": self.fix,
        }


@dataclass
class MarketVerdict:
    market: str
    verdict: str                       # SHIP / HOLD / BLOCKED
    blocks: int = 0
    warns: int = 0
    reasons: List[str] = field(default_factory=list)


@dataclass
class SeriesReport:
    series_id: str
    episodes: List[Episode] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    verdicts: List[MarketVerdict] = field(default_factory=list)
    risk_score: int = 0
    notes: List[str] = field(default_factory=list)

    def add(self, findings: List[Finding]) -> None:
        self.findings.extend(findings)

    def by_severity(self, sev: Severity) -> List[Finding]:
        return [f for f in self.findings if f.severity == sev]

    def for_market(self, market: str) -> List[Finding]:
        return [f for f in self.findings if f.scope in (market, "*")]
