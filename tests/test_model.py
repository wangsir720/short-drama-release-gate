# -*- coding: utf-8 -*-
import unittest

from src.model import Cue, Episode, Finding, Paywall, SeriesReport, Severity


def ep(**kw):
    base = dict(series_id="s", episode=1, duration_sec=40.0,
                markets=["US"], languages=["en"])
    base.update(kw)
    return Episode(**base)


class TestCueWidth(unittest.TestCase):
    def test_ascii_counts_one(self):
        self.assertEqual(Cue(0, 1, "abcd").width(), 4)

    def test_cjk_counts_two(self):
        self.assertEqual(Cue(0, 1, "豪门").width(), 4)

    def test_mixed(self):
        self.assertEqual(Cue(0, 1, "ab豪门").width(), 6)

    def test_empty_is_zero(self):
        self.assertEqual(Cue(0, 1, "").width(), 0)

    def test_span_rounded(self):
        self.assertEqual(Cue(1.0, 1.5001, "x").span, 0.5)


class TestEpisodeHelpers(unittest.TestCase):
    def test_tag_pads_episode(self):
        self.assertEqual(ep(episode=7).tag(), "s-E07")

    def test_cue_count_absent_language(self):
        e = ep()
        self.assertEqual(e.cue_count("ja"), 0)

    def test_markets_uppercased_by_loader_only(self):
        e = ep(markets=["US", "BR"])
        self.assertEqual(e.markets, ["US", "BR"])


class TestPaywall(unittest.TestCase):
    def test_gap_from_end(self):
        pw = Paywall(cliffhanger_at=30.0)
        self.assertEqual(pw.gap_from_end(40.0), 10.0)

    def test_gap_negative_when_overflow(self):
        pw = Paywall(cliffhanger_at=45.0)
        self.assertEqual(pw.gap_from_end(40.0), -5.0)


class TestSeverity(unittest.TestCase):
    def test_rank_order(self):
        self.assertGreater(Severity.BLOCK.rank, Severity.WARN.rank)
        self.assertGreater(Severity.WARN.rank, Severity.INFO.rank)


class TestFinding(unittest.TestCase):
    def test_as_row_keys(self):
        row = Finding("C01", Severity.BLOCK, "*", "s-E01", "msg", "fix").as_row()
        self.assertEqual(set(row.keys()),
                         {"code", "severity", "scope", "episode", "message", "fix"})
        self.assertEqual(row["severity"], "BLOCK")


class TestSeriesReport(unittest.TestCase):
    def test_by_severity_filters(self):
        rep = SeriesReport(series_id="s")
        rep.add([Finding("A", Severity.BLOCK, "*", "x", "", ""),
                 Finding("B", Severity.WARN, "*", "x", "", "")])
        self.assertEqual(len(rep.by_severity(Severity.BLOCK)), 1)
        self.assertEqual(len(rep.by_severity(Severity.WARN)), 1)

    def test_for_market_includes_wildcard(self):
        rep = SeriesReport(series_id="s")
        rep.add([Finding("A", Severity.BLOCK, "*", "x", "", ""),
                 Finding("B", Severity.BLOCK, "ID", "x", "", "")])
        self.assertEqual(len(rep.for_market("US")), 1)
        self.assertEqual(len(rep.for_market("ID")), 2)


if __name__ == "__main__":
    unittest.main()
