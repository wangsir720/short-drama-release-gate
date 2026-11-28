# -*- coding: utf-8 -*-
"""清单加载与结构校验。

校验原则：一次把所有结构错误列全再返回。上线流程里最烦的是「改一个错、再跑一次、又冒一个」，
所以这里宁可返回一屏问题，也不做 first-error 提前退出。
"""
import json
import os
from typing import Any, Dict, List, Tuple

from .model import Assets, Cue, Episode, Paywall

REQUIRED_TOP = ["series_id", "episode", "duration_sec", "markets", "languages", "cues"]


def load_manifest(path: str) -> Tuple[List[Episode], List[str]]:
    """返回 (episodes, errors)。errors 非空时 episodes 仍尽量给出可解析的部分。"""
    if not os.path.exists(path):
        return [], ["文件不存在：%s" % path]
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except json.JSONDecodeError as e:
        return [], ["JSON 解析失败：%s（第 %d 行）" % (e.msg, e.lineno)]

    items = raw if isinstance(raw, list) else [raw]
    episodes: List[Episode] = []
    errors: List[str] = []

    for idx, item in enumerate(items):
        ep, errs = parse_episode(item, idx)
        errors.extend(errs)
        if ep is not None:
            episodes.append(ep)
    return episodes, errors


def parse_episode(data: Dict[str, Any], idx: int = 0) -> Tuple[Any, List[str]]:
    errors: List[str] = []
    if not isinstance(data, dict):
        return None, ["第 %d 个条目不是对象" % (idx + 1)]

    for k in REQUIRED_TOP:
        if k not in data:
            errors.append("缺少字段：%s" % k)
    if errors:
        return None, errors

    try:
        duration = float(data["duration_sec"])
    except (TypeError, ValueError):
        return None, ["duration_sec 必须是数字"]

    if duration <= 0:
        errors.append("duration_sec 必须大于 0")

    markets = [str(m).upper() for m in data.get("markets") or []]
    languages = [str(g).lower() for g in data.get("languages") or []]
    if not markets:
        errors.append("markets 不能为空")
    if not languages:
        errors.append("languages 不能为空")

    cues: Dict[str, List[Cue]] = {}
    raw_cues = data.get("cues") or {}
    if not isinstance(raw_cues, dict):
        errors.append("cues 必须是 {语言: [字幕条目]} 的对象")
        raw_cues = {}

    for lang in languages:
        if lang not in raw_cues:
            # 缺整条语言的字幕不在结构层报错，交给 C 类检查算「阻断」
            cues[lang] = []
            continue
        rows = raw_cues.get(lang) or []
        parsed: List[Cue] = []
        for i, row in enumerate(rows):
            try:
                start = float(row["start"])
                end = float(row["end"])
                text = str(row.get("text", ""))
            except (KeyError, TypeError, ValueError):
                errors.append("%s 字幕第 %d 条缺 start/end" % (lang, i + 1))
                continue
            if end <= start:
                errors.append("%s 字幕第 %d 条 end 必须大于 start" % (lang, i + 1))
            parsed.append(Cue(start=start, end=end, text=text))
        cues[lang] = parsed

    pw_raw = data.get("paywall") or {}
    paywall = Paywall(
        free_episodes=int(pw_raw.get("free_episodes", 0) or 0),
        unlock_episode=int(pw_raw.get("unlock_episode", 0) or 0),
        cliffhanger_at=float(pw_raw.get("cliffhanger_at", 0.0) or 0.0),
        unlock_price_usd=float(pw_raw.get("unlock_price_usd", 0.0) or 0.0),
    )

    a_raw = data.get("assets") or {}
    assets = Assets(
        cover_text=str(a_raw.get("cover_text", "")),
        cover_ratio=str(a_raw.get("cover_ratio", "9:16")),
        safe_area_ok=bool(a_raw.get("safe_area_ok", True)),
    )

    ep = Episode(
        series_id=str(data["series_id"]),
        episode=int(data["episode"]),
        duration_sec=duration,
        markets=markets,
        languages=languages,
        grade={str(k).upper(): str(v) for k, v in (data.get("grade") or {}).items()},
        cues=cues,
        paywall=paywall,
        assets=assets,
        telemetry=[str(t) for t in (data.get("telemetry") or [])],
        content_flags=[str(f) for f in (data.get("content_flags") or [])],
        hook_events=[float(x) for x in (data.get("hook_events") or [])],
    )
    return ep, errors


def load_series(paths: List[str]) -> Tuple[List[Episode], List[str]]:
    episodes: List[Episode] = []
    errors: List[str] = []
    for p in paths:
        eps, errs = load_manifest(p)
        episodes.extend(eps)
        errors.extend("%s：%s" % (os.path.basename(p), e) for e in errs)
    return episodes, errors


def discover(directory: str) -> List[str]:
    if not os.path.isdir(directory):
        return []
    out = []
    for name in sorted(os.listdir(directory)):
        if name.endswith(".json"):
            out.append(os.path.join(directory, name))
    return out
