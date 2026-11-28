# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from src import report as rp
from src import score
from src.model import Episode, Finding, SeriesReport, Severity


def f(code, sev, scope="*", ep="s-E01"):
    return Finding(code, sev, scope, ep, "msg-" + code, "fix-" + code)


def sample_report():
    rep = SeriesReport(series_id="demo", episodes=[Episode("demo", 1, 40.0, ["US"], ["en"])],
                       notes=["口径一"])
    rep.findings = [
        f("C15_TELEMETRY_CORE", Severity.BLOCK),
        f("C06_CPS_HIGH", Severity.WARN, "US"),
        f("C13_CLIFFHANGER_COLD", Severity.INFO),
    ]
    rep.verdicts = score.build_verdicts(rep.episodes, rep.findings)
    rep.risk_score = score.risk_score(rep.findings)
    return rep


class TestVerdict(unittest.TestCase):
    def test_blocked_when_block(self):
        v = score.verdict_for("US", [f("A", Severity.BLOCK)])
        self.assertEqual(v.verdict, "BLOCKED")
        self.assertEqual(v.blocks, 1)

    def test_hold_when_only_warn(self):
        v = score.verdict_for("US", [f("A", Severity.WARN)])
        self.assertEqual(v.verdict, "HOLD")

    def test_ship_when_clean(self):
        v = score.verdict_for("US", [f("A", Severity.INFO)])
        self.assertEqual(v.verdict, "SHIP")

    def test_wildcard_counts_for_every_market(self):
        v = score.verdict_for("BR", [f("A", Severity.BLOCK, "*")])
        self.assertEqual(v.verdict, "BLOCKED")

    def test_other_market_finding_ignored(self):
        v = score.verdict_for("US", [f("A", Severity.BLOCK, "ID")])
        self.assertEqual(v.verdict, "SHIP")

    def test_reasons_not_empty(self):
        v = score.verdict_for("US", [])
        self.assertTrue(v.reasons)


class TestRiskScore(unittest.TestCase):
    def test_zero_when_clean(self):
        self.assertEqual(score.risk_score([]), 0)

    def test_block_weight(self):
        self.assertEqual(score.risk_score([f("A", Severity.BLOCK)]), 20)

    def test_warn_weight(self):
        self.assertEqual(score.risk_score([f("A", Severity.WARN)]), 4)

    def test_info_weight(self):
        self.assertEqual(score.risk_score([f("A", Severity.INFO)]), 1)

    def test_capped_at_100(self):
        items = [f("C%d" % i, Severity.BLOCK) for i in range(10)]
        self.assertEqual(score.risk_score(items), 100)


class TestSorting(unittest.TestCase):
    def test_block_first(self):
        items = score.sort_findings([f("A", Severity.INFO), f("B", Severity.BLOCK),
                                     f("C", Severity.WARN)])
        self.assertEqual([x.severity for x in items],
                         [Severity.BLOCK, Severity.WARN, Severity.INFO])

    def test_stable_by_code(self):
        items = score.sort_findings([f("Z", Severity.BLOCK), f("A", Severity.BLOCK)])
        self.assertEqual([x.code for x in items], ["A", "Z"])


class TestBuildVerdicts(unittest.TestCase):
    def test_markets_union(self):
        eps = [Episode("d", 1, 40.0, ["US", "BR"], ["en"]),
               Episode("d", 2, 40.0, ["ID"], ["en"])]
        got = {v.market for v in score.build_verdicts(eps, [])}
        self.assertEqual(got, {"US", "BR", "ID"})

    def test_sorted_output(self):
        eps = [Episode("d", 1, 40.0, ["US", "BR"], ["en"])]
        markets = [v.market for v in score.build_verdicts(eps, [])]
        self.assertEqual(markets, sorted(markets))


class TestEpisodeRank(unittest.TestCase):
    def test_higher_score_first(self):
        rep = SeriesReport(series_id="d")
        rep.findings = [f("A", Severity.INFO, ep="d-E01"),
                        f("B", Severity.BLOCK, ep="d-E02")]
        rows = score.episode_rank(rep)
        self.assertEqual(rows[0]["episode"], "d-E02")

    def test_counts_per_episode(self):
        rep = SeriesReport(series_id="d")
        rep.findings = [f("A", Severity.BLOCK, ep="d-E01"),
                        f("B", Severity.WARN, ep="d-E01")]
        row = score.episode_rank(rep)[0]
        self.assertEqual((row["blocks"], row["warns"]), (1, 1))


class TestRenderMarkdown(unittest.TestCase):
    def setUp(self):
        self.rep = sample_report()
        self.text = "\n".join(rp.render_markdown(self.rep))

    def test_has_title(self):
        self.assertIn("上线体检报告：demo", self.text)

    def test_has_verdict_table(self):
        self.assertIn("| 市场 | 结论 |", self.text)

    def test_verdict_translated(self):
        self.assertIn("不可上线", self.text)

    def test_lists_block_section(self):
        self.assertIn("阻断项", self.text)

    def test_block_code_present(self):
        self.assertIn("C15_TELEMETRY_CORE", self.text)

    def test_notes_rendered(self):
        self.assertIn("口径一", self.text)

    def test_wildcard_shown_as_all_markets(self):
        self.assertIn("全市场", self.text)

    def test_fix_column_present(self):
        self.assertIn("怎么改", self.text)


class TestSummaryRows(unittest.TestCase):
    def test_one_row_per_market(self):
        rep = sample_report()
        self.assertEqual(len(rp.summary_rows(rep)), 1)

    def test_columns(self):
        row = rp.summary_rows(sample_report())[0]
        self.assertEqual(set(row.keys()),
                         {"series", "market", "verdict", "blocks", "warns",
                          "risk_score", "block_codes", "warn_codes"})

    def test_block_codes_joined(self):
        row = rp.summary_rows(sample_report())[0]
        self.assertIn("C15_TELEMETRY_CORE", row["block_codes"])


class TestWriteOutputs(unittest.TestCase):
    def test_write_false_creates_nothing(self):
        out = tempfile.mkdtemp()
        paths = rp.write_outputs(sample_report(), out, write=False)
        self.assertTrue(paths["markdown"].endswith(".md"))
        self.assertEqual(os.listdir(out), [])

    def test_writes_markdown(self):
        out = tempfile.mkdtemp()
        paths = rp.write_outputs(sample_report(), out)
        self.assertTrue(os.path.exists(paths["markdown"]))

    def test_summary_has_header_once(self):
        out = tempfile.mkdtemp()
        rp.write_outputs(sample_report(), out)
        rp.write_outputs(sample_report(), out)
        with open(os.path.join(out, "summary.csv"), encoding="utf-8-sig") as fh:
            lines = [l for l in fh.read().splitlines() if l.strip()]
        self.assertEqual(sum(1 for l in lines if l.startswith("series")), 1)
        self.assertEqual(len(lines), 3)


if __name__ == "__main__":
    unittest.main()
