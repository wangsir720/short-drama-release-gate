# -*- coding: utf-8 -*-
import unittest

from src import checks
from src.model import Assets, Cue, Episode, Paywall, Severity

CLEAN_TELEMETRY = ["episode_impression", "episode_click", "play_3s",
                   "episode_complete", "paywall_view", "paywall_click", "d1_retention"]


def build(cues=None, **kw):
    return Episode(
        series_id="s", episode=kw.pop("episode", 4),
        duration_sec=kw.pop("duration_sec", 40.0),
        markets=kw.pop("markets", ["US"]),
        languages=kw.pop("languages", ["en"]),
        cues=cues if cues is not None else {
            "en": [Cue(1.0, 4.0, "a"), Cue(10.0, 14.0, "b"),
                   Cue(20.0, 24.0, "c"), Cue(30.0, 34.0, "d")]},
        paywall=kw.pop("paywall", Paywall(free_episodes=3, unlock_episode=4, cliffhanger_at=38.0)),
        assets=kw.pop("assets", Assets(cover_text="短标题")),
        telemetry=kw.pop("telemetry", list(CLEAN_TELEMETRY)),
        content_flags=kw.pop("content_flags", []),
        hook_events=kw.pop("hook_events", [0.5, 2.0, 4.0, 8.0]),
    )


def only(found, code):
    return [f for f in found if f.code == code]


class TestHook(unittest.TestCase):
    def test_missing_hook_warns(self):
        e = build(hook_events=[15.0, 20.0, 25.0])
        self.assertEqual(len(only(checks.check_hook(e), "C08_HOOK_MISSING")), 1)

    def test_thin_hook_info(self):
        e = build(hook_events=[0.5])
        self.assertEqual(len(only(checks.check_hook(e), "C09_HOOK_THIN")), 1)

    def test_dense_hook_passes(self):
        e = build(hook_events=[0.5, 1.5, 3.0, 6.0])
        self.assertEqual(checks.check_hook(e), [])

    def test_falls_back_to_cue_starts(self):
        e = build(cues={"en": [Cue(12.0, 16.0, "a")]}, hook_events=[])
        self.assertEqual(len(only(checks.check_hook(e), "C08_HOOK_MISSING")), 1)

    def test_thin_severity_is_info(self):
        e = build(hook_events=[0.5])
        found = only(checks.check_hook(e), "C09_HOOK_THIN")
        self.assertEqual(found[0].severity, Severity.INFO)


class TestPaywall(unittest.TestCase):
    def test_unlock_before_free_blocks(self):
        e = build(paywall=Paywall(free_episodes=3, unlock_episode=2, cliffhanger_at=38.0), episode=4)
        self.assertEqual(len(only(checks.check_paywall(e), "C10_PAYWALL_ORDER")), 1)

    def test_free_episode_also_locked_blocks(self):
        e = build(paywall=Paywall(free_episodes=3, unlock_episode=3, cliffhanger_at=38.0), episode=3)
        self.assertEqual(len(only(checks.check_paywall(e), "C11_PAYWALL_SELF")), 1)

    def test_cliffhanger_early_warns(self):
        e = build(paywall=Paywall(free_episodes=3, unlock_episode=4, cliffhanger_at=20.0))
        found = only(checks.check_paywall(e), "C12_CLIFFHANGER_EARLY")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.WARN)

    def test_cliffhanger_at_end_passes(self):
        e = build(paywall=Paywall(free_episodes=3, unlock_episode=4, cliffhanger_at=38.0))
        self.assertEqual(only(checks.check_paywall(e), "C12_CLIFFHANGER_EARLY"), [])

    def test_cold_cliffhanger_info_when_dialogue_thin(self):
        e = build(cues={"en": [Cue(1.0, 4.0, "a"), Cue(2.0, 4.0, "b")]},
                  paywall=Paywall(free_episodes=3, unlock_episode=4, cliffhanger_at=38.0))
        found = only(checks.check_paywall(e), "C13_CLIFFHANGER_COLD")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.INFO)

    def test_clean_paywall(self):
        e = build()
        self.assertEqual(checks.check_paywall(e), [])


class TestRating(unittest.TestCase):
    def test_id_stricter_blocks_only_id(self):
        e = build(markets=["US", "ID"], content_flags=["violence:moderate"])
        found = only(checks.check_rating(e), "C14_RATING_EXCEED")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].scope, "ID")

    def test_both_markets_blocked(self):
        e = build(markets=["US", "ID"], content_flags=["violence:strong"])
        found = only(checks.check_rating(e), "C14_RATING_EXCEED")
        self.assertEqual({f.scope for f in found}, {"US", "ID"})

    def test_clean_flags_pass(self):
        e = build(markets=["US", "ID"], content_flags=["violence:mild", "language:mild"])
        self.assertEqual(checks.check_rating(e), [])


class TestTelemetry(unittest.TestCase):
    def test_missing_core_blocks(self):
        e = build(telemetry=["episode_impression"], markets=["ID"])
        found = only(checks.check_telemetry(e), "C15_TELEMETRY_CORE")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.BLOCK)

    def test_core_ok_market_specific_warns(self):
        e = build(telemetry=["episode_impression", "episode_click", "play_3s",
                             "episode_complete", "paywall_view", "paywall_click"],
                  markets=["US"])
        self.assertEqual(only(checks.check_telemetry(e), "C15_TELEMETRY_CORE"), [])
        self.assertEqual(len(only(checks.check_telemetry(e), "C16_TELEMETRY_MARKET")), 1)

    def test_id_needs_no_d1(self):
        e = build(telemetry=["episode_impression", "episode_click", "play_3s",
                             "episode_complete", "paywall_view", "paywall_click"],
                  markets=["ID"])
        self.assertEqual(checks.check_telemetry(e), [])

    def test_full_telemetry_passes(self):
        e = build(markets=["US"])
        self.assertEqual(checks.check_telemetry(e), [])


class TestCover(unittest.TestCase):
    def test_non_portrait_ratio_warns(self):
        e = build(assets=Assets(cover_text="短", cover_ratio="16:9"))
        self.assertEqual(len(only(checks.check_cover(e), "C17_COVER_RATIO")), 1)

    def test_safe_area_blocks(self):
        e = build(assets=Assets(cover_text="短", safe_area_ok=False))
        found = only(checks.check_cover(e), "C18_SAFE_AREA")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.BLOCK)

    def test_long_cover_text_warns(self):
        e = build(assets=Assets(cover_text="这是一个特别特别长的封面文案超过限制"))
        self.assertEqual(len(only(checks.check_cover(e), "C19_COVER_TEXT")), 1)

    def test_short_cover_text_passes(self):
        e = build(assets=Assets(cover_text="替身站上舞台"))
        self.assertEqual(checks.check_cover(e), [])


class TestCheckEpisode(unittest.TestCase):
    def test_clean_episode_has_no_findings(self):
        e = build()
        self.assertEqual(checks.check_episode(e), [])

    def test_dirty_episode_collects_many(self):
        e = build(telemetry=["episode_impression"],
                  content_flags=["violence:strong"],
                  markets=["US", "ID"],
                  assets=Assets(cover_text="长" * 20, safe_area_ok=False))
        self.assertGreaterEqual(len(checks.check_episode(e)), 3)


if __name__ == "__main__":
    unittest.main()
