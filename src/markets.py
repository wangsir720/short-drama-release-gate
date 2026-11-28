# -*- coding: utf-8 -*-
"""分市场规则表。

同一集内容在不同市场能上线到什么程度，不是一个总判断——这正是海外发行的真问题。
把「内容标记等级上限」「字幕可读性阈值」「必需埋点」三张表按市场拆开，
才能回答「这集能不能在 ID 上，US 上能不能」。
"""
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

LEVEL = {"none": 0, "mild": 1, "moderate": 2, "strong": 3}
LEVEL_NAME = {0: "none", 1: "mild", 2: "moderate", 3: "strong"}

DIMENSIONS = ("violence", "language", "sexual", "drugs")


@dataclass
class MarketRule:
    code: str
    label: str
    rating: str
    # 每个维度的等级上限；超出即该市场不可上线
    ceiling: Dict[str, int] = field(default_factory=dict)
    # 字幕可读性：每秒最大宽度（按 Cue.width 口径）与单行最大宽度
    cps_limit: float = 20.0
    max_line_width: int = 42
    min_cue_sec: float = 0.8
    # 该市场发布前必须存在的埋点事件
    required_events: List[str] = field(default_factory=list)


MARKETS: Dict[str, MarketRule] = {
    "US": MarketRule(
        code="US", label="北美", rating="PG-13",
        ceiling={"violence": 2, "language": 2, "sexual": 1, "drugs": 1},
        cps_limit=20.0, max_line_width=42, min_cue_sec=0.8,
        required_events=["episode_impression", "episode_click", "play_3s",
                         "episode_complete", "paywall_view", "paywall_click", "d1_retention"],
    ),
    "BR": MarketRule(
        code="BR", label="巴西", rating="14",
        ceiling={"violence": 2, "language": 2, "sexual": 1, "drugs": 0},
        cps_limit=19.0, max_line_width=40, min_cue_sec=0.9,
        required_events=["episode_impression", "episode_click", "play_3s",
                         "episode_complete", "paywall_view", "paywall_click", "d1_retention"],
    ),
    "ID": MarketRule(
        code="ID", label="印尼", rating="13+",
        ceiling={"violence": 1, "language": 1, "sexual": 0, "drugs": 0},
        cps_limit=18.0, max_line_width=38, min_cue_sec=1.0,
        required_events=["episode_impression", "episode_click", "play_3s",
                         "episode_complete", "paywall_view", "paywall_click"],
    ),
    "JP": MarketRule(
        code="JP", label="日本", rating="G",
        ceiling={"violence": 1, "language": 1, "sexual": 1, "drugs": 0},
        cps_limit=22.0, max_line_width=36, min_cue_sec=0.8,
        required_events=["episode_impression", "episode_click", "play_3s",
                         "episode_complete", "paywall_view", "paywall_click", "d1_retention"],
    ),
}

# 全市场通用的埋点契约：缺了这条，任何市场的付费漏斗都算不出来
CORE_EVENTS = [
    "episode_impression", "episode_click", "play_3s",
    "episode_complete", "paywall_view", "paywall_click",
]

EVENT_LABELS = {
    "episode_impression": "剧集曝光",
    "episode_click": "剧集点击",
    "play_3s": "前 3 秒播放",
    "episode_complete": "单集完播",
    "paywall_view": "付费页曝光",
    "paywall_click": "付费点击",
    "d1_retention": "次日留存",
}


def get_market(code: str) -> MarketRule:
    rule = MARKETS.get(code.upper())
    if rule is None:
        raise KeyError("未登记的市场：%s" % code)
    return rule


def parse_flags(flags: List[str]) -> Dict[str, int]:
    """把 violence:moderate 这类标记转成维度等级；未声明的维度按 none 处理。"""
    out = {d: 0 for d in DIMENSIONS}
    for raw in flags:
        if ":" not in raw:
            continue
        dim, lvl = raw.split(":", 1)
        dim, lvl = dim.strip().lower(), lvl.strip().lower()
        if dim in out and lvl in LEVEL:
            out[dim] = max(out[dim], LEVEL[lvl])
    return out


def violations(flags: List[str], rule: MarketRule) -> List[Tuple[str, int, int]]:
    """返回 [(维度, 实际等级, 上限等级)]，非空即为该市场不可上线。"""
    levels = parse_flags(flags)
    bad = []
    for dim in DIMENSIONS:
        cap = rule.ceiling.get(dim, 0)
        if levels[dim] > cap:
            bad.append((dim, levels[dim], cap))
    return bad
