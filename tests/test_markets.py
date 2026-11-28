# -*- coding: utf-8 -*-
import unittest

from src.markets import CORE_EVENTS, EVENT_LABELS, LEVEL, get_market, parse_flags, violations


class TestParseFlags(unittest.TestCase):
    def test_single(self):
        self.assertEqual(parse_flags(["violence:mild"])["violence"], LEVEL["mild"])

    def test_absent_dimension_is_none(self):
        self.assertEqual(parse_flags(["violence:mild"])["drugs"], 0)

    def test_takes_max_of_duplicates(self):
        got = parse_flags(["language:mild", "language:strong"])
        self.assertEqual(got["language"], LEVEL["strong"])

    def test_unknown_level_ignored(self):
        self.assertEqual(parse_flags(["violence:brutal"])["violence"], 0)

    def test_malformed_entry_ignored(self):
        self.assertEqual(parse_flags(["violence"])["violence"], 0)

    def test_empty_list(self):
        self.assertEqual(set(parse_flags([]).values()), {0})


class TestGetMarket(unittest.TestCase):
    def test_case_insensitive(self):
        self.assertEqual(get_market("us").code, "US")

    def test_unknown_raises(self):
        with self.assertRaises(KeyError):
            get_market("ZZ")


class TestViolations(unittest.TestCase):
    def test_within_ceiling(self):
        rule = get_market("US")
        self.assertEqual(violations(["violence:moderate"], rule), [])

    def test_over_ceiling_reported(self):
        rule = get_market("US")
        bad = violations(["violence:strong"], rule)
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0][0], "violence")

    def test_indonesia_stricter_than_us(self):
        flags = ["violence:moderate"]
        self.assertEqual(violations(flags, get_market("US")), [])
        self.assertTrue(violations(flags, get_market("ID")))

    def test_drugs_zero_tolerance_in_id(self):
        bad = violations(["drugs:mild"], get_market("ID"))
        self.assertEqual(len(bad), 1)

    def test_multiple_dimensions(self):
        bad = violations(["violence:strong", "sexual:strong"], get_market("JP"))
        self.assertEqual(len(bad), 2)

    def test_none_flags_never_violate(self):
        for code in ("US", "BR", "ID", "JP"):
            self.assertEqual(violations([], get_market(code)), [])


class TestMarketTables(unittest.TestCase):
    def test_core_events_subset_of_us(self):
        us = get_market("US")
        for e in CORE_EVENTS:
            self.assertIn(e, us.required_events)

    def test_id_has_no_d1_requirement(self):
        self.assertNotIn("d1_retention", get_market("ID").required_events)

    def test_every_event_has_label(self):
        for code in ("US", "BR", "ID", "JP"):
            for e in get_market(code).required_events:
                self.assertIn(e, EVENT_LABELS)

    def test_cps_limits_ordered(self):
        self.assertLess(get_market("ID").cps_limit, get_market("US").cps_limit)


if __name__ == "__main__":
    unittest.main()
