# -*- coding: utf-8 -*-
import unittest

from src import checks
from src.model import Assets, Cue, Episode, Paywall, Severity


def build(cues, **kw):
    markets = kw.pop("markets", ["US"])
    languages = kw.pop("languages", ["en"])
    data = dict(
        series_id="s", episode=1, duration_sec=kw.pop("duration_sec", 40.0),
        markets=markets, languages=languages,
        cues=cues, paywall=kw.pop("paywall", Paywall()),
        assets=kw.pop("assets", Assets(cover_text="短标题")),
        telemetry=kw.pop("telemetry", ["episode_impression"]),
        content_flags=kw.pop("content_flags", []),
        hook_events=kw.pop("hook_events", [0.5, 2.0, 4.0]),
    )
    return Episode(**data)


def codes(findings):
    return [f.code for f in findings]


def only(findings, code):
    return [f for f in findings if f.code == code]


class TestLanguages(unittest.TestCase):
    def test_missing_language_blocks(self):
        e = build({"en": [Cue(0.5, 2.0, "hi")], "ja": []}, languages=["en", "ja"])
        found = checks.check_languages(e)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.BLOCK)

    def test_present_language_passes(self):
        e = build({"en": [Cue(0.5, 2.0, "hi")]})
        self.assertEqual(checks.check_languages(e), [])

    def test_fix_mentions_language(self):
        e = build({"en": [], "id": []}, languages=["en", "id"])
        found = checks.check_languages(e)
        self.assertEqual(len(found), 2)
        self.assertTrue(all("补" in f.fix for f in found))


class TestTimeline(unittest.TestCase):
    def test_overlap_blocks(self):
        e = build({"en": [Cue(0.0, 3.0, "a"), Cue(2.0, 5.0, "b")]})
        found = only(checks.check_timeline(e), "C02_OVERLAP")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.BLOCK)

    def test_touching_boundary_is_not_overlap(self):
        e = build({"en": [Cue(0.0, 2.0, "a"), Cue(2.0, 4.0, "b")]})
        self.assertEqual(only(checks.check_timeline(e), "C02_OVERLAP"), [])

    def test_out_of_range_warns(self):
        e = build({"en": [Cue(0.0, 99.0, "a")]}, duration_sec=40.0)
        self.assertEqual(len(only(checks.check_timeline(e), "C03_OUT_OF_RANGE")), 1)

    def test_too_short_warns(self):
        e = build({"en": [Cue(0.0, 0.3, "a")]})
        found = only(checks.check_timeline(e), "C04_TOO_SHORT")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.WARN)

    def test_too_short_scope_is_strict_market(self):
        e = build({"en": [Cue(0.0, 0.3, "a")]}, markets=["US", "ID"])
        found = only(checks.check_timeline(e), "C04_TOO_SHORT")
        self.assertEqual(found[0].scope, "ID")

    def test_clean_timeline(self):
        e = build({"en": [Cue(0.0, 2.0, "a"), Cue(2.5, 4.5, "b")]})
        self.assertEqual(checks.check_timeline(e), [])


class TestAlignment(unittest.TestCase):
    def test_mismatch_blocks(self):
        e = build({"en": [Cue(0, 2, "a"), Cue(2, 4, "b")],
                   "pt": [Cue(0, 2, "a")]}, languages=["en", "pt"])
        found = checks.check_alignment(e)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.BLOCK)

    def test_equal_counts_pass(self):
        e = build({"en": [Cue(0, 2, "a")], "pt": [Cue(0, 2, "b")]}, languages=["en", "pt"])
        self.assertEqual(checks.check_alignment(e), [])

    def test_single_language_skipped(self):
        e = build({"en": [Cue(0, 2, "a")]})
        self.assertEqual(checks.check_alignment(e), [])

    def test_empty_language_not_counted(self):
        e = build({"en": [Cue(0, 2, "a")], "ja": []}, languages=["en", "ja"])
        self.assertEqual(checks.check_alignment(e), [])


class TestReadability(unittest.TestCase):
    def test_cps_high_warns(self):
        e = build({"en": [Cue(0.0, 1.0, "a" * 60)]})
        found = only(checks.check_readability(e), "C06_CPS_HIGH")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.WARN)

    def test_cps_ok(self):
        e = build({"en": [Cue(0.0, 4.0, "a" * 40)]})
        self.assertEqual(only(checks.check_readability(e), "C06_CPS_HIGH"), [])

    def test_line_too_long(self):
        e = build({"en": [Cue(0.0, 8.0, "a" * 60)]})
        self.assertEqual(len(only(checks.check_readability(e), "C07_LINE_TOO_LONG")), 1)

    def test_line_width_ok(self):
        e = build({"en": [Cue(0.0, 8.0, "a" * 20)]})
        self.assertEqual(only(checks.check_readability(e), "C07_LINE_TOO_LONG"), [])

    def test_cjk_width_counted_as_two(self):
        # 20 个汉字 = 40 字位，US 上限 42 通过，ID 上限 38 超
        e = build({"zh": [Cue(0.0, 10.0, "字" * 20)]}, languages=["zh"], markets=["US"])
        self.assertEqual(only(checks.check_readability(e), "C07_LINE_TOO_LONG"), [])
        e2 = build({"zh": [Cue(0.0, 10.0, "字" * 20)]}, languages=["zh"], markets=["ID"])
        self.assertEqual(len(only(checks.check_readability(e2), "C07_LINE_TOO_LONG")), 1)

    def test_strict_market_scope(self):
        e = build({"en": [Cue(0.0, 1.0, "a" * 60)]}, markets=["US", "BR", "ID"])
        found = only(checks.check_readability(e), "C06_CPS_HIGH")
        self.assertEqual(found[0].scope, "ID")

    def test_zero_span_ignored(self):
        e = build({"en": [Cue(2.0, 2.0, "a")]})
        self.assertEqual(only(checks.check_readability(e), "C06_CPS_HIGH"), [])


if __name__ == "__main__":
    unittest.main()
