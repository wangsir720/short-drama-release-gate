# -*- coding: utf-8 -*-
"""十类上线前检查。

严重度的判据是「上线之后还能不能补救」，不是「看起来严重不严重」：
- 埋点缺字段 → 上线后这段数据永久空白，算 BLOCK；
- 字幕语速太快 → 上线后还能重压一版，算 WARN；
- 某市场分级超限 → 该市场直接不能上，但别的市场照发，所以按市场出结论。
"""
from typing import Dict, List, Optional, Tuple

from .markets import CORE_EVENTS, EVENT_LABELS, LEVEL_NAME, get_market, violations
from .model import Cue, Episode, Finding, Severity

HOOK_WINDOW_SEC = 3.0
HOOK_WINDOW_SEC_WIDE = 10.0
HOOK_MIN_EVENTS = 1
HOOK_MIN_EVENTS_WIDE = 3
CLIFFHANGER_MAX_GAP = 8.0
CLIFFHANGER_LOOKBACK = 30.0
COVER_MAX_WIDTH = 24          # 竖屏封面折两行，每行 12 个全角位


def check_episode(ep: Episode) -> List[Finding]:
    out: List[Finding] = []
    out += check_languages(ep)
    out += check_timeline(ep)
    out += check_alignment(ep)
    out += check_readability(ep)
    out += check_hook(ep)
    out += check_paywall(ep)
    out += check_rating(ep)
    out += check_telemetry(ep)
    out += check_cover(ep)
    return out


# ---------------------------------------------------------------- C01 语言覆盖
def check_languages(ep: Episode) -> List[Finding]:
    out = []
    for lang in ep.languages:
        if ep.cue_count(lang) == 0:
            out.append(Finding(
                code="C01_LANG_MISSING", severity=Severity.BLOCK, scope="*",
                episode_tag=ep.tag(),
                message="声明要发 %s，但 %s 字幕一条都没有" % (lang, lang),
                fix="补 %s 字幕，或从本集 languages 里去掉 %s，别让空语言进发布包" % (lang, lang),
                detail={"language": lang},
            ))
    return out


# ---------------------------------------------------------------- C02 时间轴
def check_timeline(ep: Episode) -> List[Finding]:
    out = []
    base = ep.languages[0] if ep.languages else ""
    cues = ep.cues.get(base) or []
    strict_cap = min(get_market(m).min_cue_sec for m in ep.markets) if ep.markets else 0.8
    strict_market = _strict_market(ep, "min_cue_sec", reverse=True)

    prev_end = -1.0
    for i, c in enumerate(cues):
        if c.start < prev_end - 1e-6:
            out.append(Finding(
                code="C02_OVERLAP", severity=Severity.BLOCK, scope="*",
                episode_tag=ep.tag(),
                message="第 %d 条字幕起点 %.2fs 早于上一条结束 %.2fs，两条会撞在一起"
                        % (i + 1, c.start, prev_end),
                fix="把第 %d 条起点推到 %.2fs 之后，或缩短上一条" % (i + 1, prev_end),
                detail={"index": i, "start": c.start, "prev_end": prev_end},
            ))
        if c.end > ep.duration_sec + 1e-6:
            out.append(Finding(
                code="C03_OUT_OF_RANGE", severity=Severity.WARN, scope="*",
                episode_tag=ep.tag(),
                message="第 %d 条字幕结束 %.2fs 超出本集时长 %.2fs" % (i + 1, c.end, ep.duration_sec),
                fix="核对成片时长，尾条字幕会被直接截断",
                detail={"index": i},
            ))
        if c.span < strict_cap:
            out.append(Finding(
                code="C04_TOO_SHORT", severity=Severity.WARN, scope=strict_market,
                episode_tag=ep.tag(),
                message="第 %d 条字幕只停留 %.2fs，低于 %s 的下限 %.2fs"
                        % (i + 1, c.span, strict_market, strict_cap),
                fix="合并到相邻条目，或把停留拉到 %.2fs 以上" % strict_cap,
                detail={"index": i, "span": c.span},
            ))
        prev_end = max(prev_end, c.end)
    return out


def _strict_market(ep: Episode, attr: str, reverse: bool = False) -> str:
    """找出阈值最严的那个市场，用于给阈值类问题定 scope。"""
    best, best_val = "", None
    for m in ep.markets:
        rule = get_market(m)
        val = getattr(rule, attr)
        if best_val is None or (val > best_val if reverse else val < best_val):
            best, best_val = m, val
    return best


# ---------------------------------------------------------------- C05 轴对齐
def check_alignment(ep: Episode) -> List[Finding]:
    out = []
    counts = {lang: ep.cue_count(lang) for lang in ep.languages if ep.cue_count(lang) > 0}
    if len(counts) < 2:
        return out
    values = set(counts.values())
    if len(values) > 1:
        base_lang = max(counts, key=lambda k: counts[k])
        out.append(Finding(
            code="C05_AXIS_MISMATCH", severity=Severity.BLOCK, scope="*",
            episode_tag=ep.tag(),
            message="各语言字幕条数不一致：%s，多语言切换时画面与台词会错位"
                    % "，".join("%s=%d" % (k, v) for k, v in sorted(counts.items())),
            fix="以 %s（%d 条）为基准重新对齐时间轴，合并或拆分其余语言" % (base_lang, counts[base_lang]),
            detail={"counts": counts},
        ))
    return out


# ---------------------------------------------------------------- C06 可读性
def check_readability(ep: Episode) -> List[Finding]:
    out = []
    if not ep.markets:
        return out
    strict = _strict_market(ep, "cps_limit")
    rule = get_market(strict)

    for lang in ep.languages:
        cues = ep.cues.get(lang) or []
        worst: Optional[Tuple[int, float]] = None
        for i, c in enumerate(cues):
            if c.span <= 0:
                continue
            cps = c.width() / c.span
            if worst is None or cps > worst[1]:
                worst = (i, round(cps, 1))
        if worst and worst[1] > rule.cps_limit:
            out.append(Finding(
                code="C06_CPS_HIGH", severity=Severity.WARN, scope=strict,
                episode_tag=ep.tag(),
                message="%s 字幕最挤的一条 %.1f 字/秒（第 %d 条），超过 %s 的 %.1f"
                        % (lang, worst[1], worst[0] + 1, strict, rule.cps_limit),
                fix="拆成两条并各延长 0.3s，或删掉修饰词只留主谓宾",
                detail={"language": lang, "cps": worst[1], "index": worst[0]},
            ))

        longest = max((c.width() for c in cues), default=0)
        if longest > rule.max_line_width:
            out.append(Finding(
                code="C07_LINE_TOO_LONG", severity=Severity.WARN, scope=strict,
                episode_tag=ep.tag(),
                message="%s 字幕单行最宽 %d，超过 %s 的 %d 字位"
                        % (lang, longest, strict, rule.max_line_width),
                fix="按 %d 字位重新断行，优先在逗号与从句边界断" % rule.max_line_width,
                detail={"language": lang, "width": longest},
            ))
    return out


# ---------------------------------------------------------------- C08 钩子
def check_hook(ep: Episode) -> List[Finding]:
    out = []
    events = ep.hook_events
    if not events:
        base = ep.languages[0] if ep.languages else ""
        events = [c.start for c in (ep.cues.get(base) or [])]
    near = [t for t in events if t <= HOOK_WINDOW_SEC]
    wide = [t for t in events if t <= HOOK_WINDOW_SEC_WIDE]
    if len(near) < HOOK_MIN_EVENTS:
        out.append(Finding(
            code="C08_HOOK_MISSING", severity=Severity.WARN, scope="*",
            episode_tag=ep.tag(),
            message="前 %.0f 秒没有任何信息点，第一屏大概率被划走"
                    % HOOK_WINDOW_SEC,
            fix="把冲突或反转提到 %.0f 秒内，开场别用空镜和片头字" % HOOK_WINDOW_SEC,
            detail={"near": len(near)},
        ))
    if len(wide) < HOOK_MIN_EVENTS_WIDE:
        out.append(Finding(
            code="C09_HOOK_THIN", severity=Severity.INFO, scope="*",
            episode_tag=ep.tag(),
            message="前 %.0f 秒只有 %d 个信息点，低于 %d 个的密度基准"
                    % (HOOK_WINDOW_SEC_WIDE, len(wide), HOOK_MIN_EVENTS_WIDE),
            fix="在 3 至 10 秒之间补一个反转或一个明确目标",
            detail={"wide": len(wide)},
        ))
    return out


# ---------------------------------------------------------------- C10 付费卡点
def check_paywall(ep: Episode) -> List[Finding]:
    out = []
    pw = ep.paywall
    if pw.unlock_episode and pw.free_episodes and pw.unlock_episode < pw.free_episodes:
        out.append(Finding(
            code="C10_PAYWALL_ORDER", severity=Severity.BLOCK, scope="*",
            episode_tag=ep.tag(),
            message="解锁集 %d 早于免费集数 %d，配置自相矛盾"
                    % (pw.unlock_episode, pw.free_episodes),
            fix="确认免费集数，解锁集应大于等于免费集数",
            detail={"free": pw.free_episodes, "unlock": pw.unlock_episode},
        ))
    if pw.free_episodes and ep.episode <= pw.free_episodes and pw.unlock_episode == ep.episode:
        out.append(Finding(
            code="C11_PAYWALL_SELF", severity=Severity.BLOCK, scope="*",
            episode_tag=ep.tag(),
            message="第 %d 集既是免费集又要求解锁，用户会看到付费墙但已解锁"
                    % ep.episode,
            fix="把解锁集推到免费集之后，或把本集移出免费区间",
            detail={"episode": ep.episode},
        ))
    gap = pw.gap_from_end(ep.duration_sec)
    if pw.cliffhanger_at and gap > CLIFFHANGER_MAX_GAP:
        out.append(Finding(
            code="C12_CLIFFHANGER_EARLY", severity=Severity.WARN, scope="*",
            episode_tag=ep.tag(),
            message="悬念落点距本集结束还有 %.1fs，超过 %.0fs，尾段会泄气" % (gap, CLIFFHANGER_MAX_GAP),
            fix="把悬念推到结尾 %.0fs 内，或剪掉尾段铺垫" % CLIFFHANGER_MAX_GAP,
            detail={"gap": gap},
        ))
    if pw.cliffhanger_at:
        base = ep.languages[0] if ep.languages else ""
        cues = ep.cues.get(base) or []
        lo = pw.cliffhanger_at - CLIFFHANGER_LOOKBACK
        back = [c for c in cues if lo <= c.start <= pw.cliffhanger_at]
        if len(back) < 3:
            out.append(Finding(
                code="C13_CLIFFHANGER_COLD", severity=Severity.INFO, scope="*",
                episode_tag=ep.tag(),
                message="卡点前 %.0f 秒只有 %d 条对白，付费转化会吃亏"
                        % (CLIFFHANGER_LOOKBACK, len(back)),
                fix="在卡点前补一层压力递进，每 8 到 10 秒推一个信息点",
                detail={"cliffhanger_at": pw.cliffhanger_at, "cues_before": len(back)},
            ))
    return out


# ---------------------------------------------------------------- C14 分级
def check_rating(ep: Episode) -> List[Finding]:
    out = []
    for market in ep.markets:
        rule = get_market(market)
        bad = violations(ep.content_flags, rule)
        if not bad:
            continue
        detail = "，".join("%s 到 %s（上限 %s）" % (d, LEVEL_NAME[a], LEVEL_NAME[c]) for d, a, c in bad)
        out.append(Finding(
            code="C14_RATING_EXCEED", severity=Severity.BLOCK, scope=market,
            episode_tag=ep.tag(),
            message="按 %s 的 %s 判定，%s 超出上限" % (rule.label, rule.rating, detail),
            fix="该市场单独换剪辑版：删掉超限镜头，或按 %s 重新送审" % rule.rating,
            detail={"market": market, "bad": bad},
        ))
    return out


# ---------------------------------------------------------------- C15 埋点
def check_telemetry(ep: Episode) -> List[Finding]:
    out = []
    have = set(ep.telemetry)
    missing_core = [e for e in CORE_EVENTS if e not in have]
    if missing_core:
        out.append(Finding(
            code="C15_TELEMETRY_CORE", severity=Severity.BLOCK, scope="*",
            episode_tag=ep.tag(),
            message="缺核心埋点：%s。这部分数据上线后补不回来"
                    % "、".join(EVENT_LABELS.get(e, e) for e in missing_core),
            fix="上线前把事件接进埋点表，缺一个都别发",
            detail={"missing": missing_core},
        ))
    for market in ep.markets:
        rule = get_market(market)
        missing = [e for e in rule.required_events if e not in have and e not in missing_core]
        if missing:
            out.append(Finding(
                code="C16_TELEMETRY_MARKET", severity=Severity.WARN, scope=market,
                episode_tag=ep.tag(),
                message="%s 口径要求的事件缺：%s"
                        % (market, "、".join(EVENT_LABELS.get(e, e) for e in missing)),
                fix="按该市场口径补齐，否则留存与转化无法归因",
                detail={"market": market, "missing": missing},
            ))
    return out


# ---------------------------------------------------------------- C17 封面
def check_cover(ep: Episode) -> List[Finding]:
    out = []
    a = ep.assets
    if a.cover_ratio not in ("9:16",):
        out.append(Finding(
            code="C17_COVER_RATIO", severity=Severity.WARN, scope="*",
            episode_tag=ep.tag(),
            message="封面比例 %s 不是竖屏，信息流里会被裁掉大半" % a.cover_ratio,
            fix="补一版 9:16 竖屏封面",
            detail={"ratio": a.cover_ratio},
        ))
    if not a.safe_area_ok:
        out.append(Finding(
            code="C18_SAFE_AREA", severity=Severity.BLOCK, scope="*",
            episode_tag=ep.tag(),
            message="封面文字进入安全区外，机型裁切后会被切掉",
            fix="重出封面，文字收进中间 80% 区域",
            detail={},
        ))
    if a.cover_width > COVER_MAX_WIDTH:
        out.append(Finding(
            code="C19_COVER_TEXT", severity=Severity.WARN, scope="*",
            episode_tag=ep.tag(),
            message="封面文案宽 %d 字位，超过 %d，缩略图上读不完" % (a.cover_width, COVER_MAX_WIDTH),
            fix="压到 %d 字位以内，一句钩子就够" % COVER_MAX_WIDTH,
            detail={"width": a.cover_width},
        ))
    return out
