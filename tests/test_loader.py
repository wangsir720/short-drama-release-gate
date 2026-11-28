# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from src import loader

GOOD = {
    "series_id": "demo", "episode": 1, "duration_sec": 30.0,
    "markets": ["us"], "languages": ["en"],
    "cues": {"en": [{"start": 0.5, "end": 2.0, "text": "hi"}]},
}


def write(payload, name="m.json"):
    d = tempfile.mkdtemp()
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    return p


class TestLoadManifest(unittest.TestCase):
    def test_missing_file(self):
        eps, errs = loader.load_manifest("no-such-file.json")
        self.assertEqual(eps, [])
        self.assertIn("文件不存在", errs[0])

    def test_bad_json(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "bad.json")
        with open(p, "w", encoding="utf-8") as f:
            f.write("{oops")
        eps, errs = loader.load_manifest(p)
        self.assertEqual(eps, [])
        self.assertIn("JSON 解析失败", errs[0])

    def test_single_object_accepted(self):
        eps, errs = loader.load_manifest(write(GOOD))
        self.assertEqual(errs, [])
        self.assertEqual(len(eps), 1)

    def test_markets_and_languages_normalized(self):
        eps, _ = loader.load_manifest(write(GOOD))
        self.assertEqual(eps[0].markets, ["US"])
        self.assertEqual(eps[0].languages, ["en"])

    def test_missing_required_field_listed(self):
        bad = dict(GOOD)
        del bad["duration_sec"]
        eps, errs = loader.load_manifest(write(bad))
        self.assertEqual(eps, [])
        self.assertTrue(any("duration_sec" in e for e in errs))

    def test_missing_fields_all_reported_at_once(self):
        bad = {"series_id": "x"}
        _, errs = loader.load_manifest(write(bad))
        # 五个缺失字段一次列全，不是只报第一个
        self.assertGreaterEqual(len(errs), 5)

    def test_duration_must_be_positive(self):
        bad = dict(GOOD, duration_sec=0)
        _, errs = loader.load_manifest(write(bad))
        self.assertTrue(any("大于 0" in e for e in errs))

    def test_empty_markets_rejected(self):
        bad = dict(GOOD, markets=[])
        _, errs = loader.load_manifest(write(bad))
        self.assertTrue(any("markets" in e for e in errs))

    def test_cue_end_before_start(self):
        bad = dict(GOOD, cues={"en": [{"start": 3.0, "end": 1.0, "text": "x"}]})
        _, errs = loader.load_manifest(write(bad))
        self.assertTrue(any("end 必须大于 start" in e for e in errs))

    def test_missing_language_cues_not_schema_error(self):
        bad = dict(GOOD, languages=["en", "ja"])
        eps, errs = loader.load_manifest(write(bad))
        self.assertEqual(errs, [])
        self.assertEqual(eps[0].cue_count("ja"), 0)

    def test_paywall_defaults(self):
        eps, _ = loader.load_manifest(write(GOOD))
        self.assertEqual(eps[0].paywall.free_episodes, 0)

    def test_assets_default_ratio(self):
        eps, _ = loader.load_manifest(write(GOOD))
        self.assertEqual(eps[0].assets.cover_ratio, "9:16")


class TestLoadSeries(unittest.TestCase):
    def test_errors_prefixed_with_filename(self):
        bad = dict(GOOD)
        del bad["cues"]
        p = write(bad, "b.json")
        _, errs = loader.load_series([p])
        self.assertTrue(errs[0].startswith("b.json"))

    def test_multiple_files_merged(self):
        a = write(dict(GOOD, episode=1), "a.json")
        b = write(dict(GOOD, episode=2), "b.json")
        eps, errs = loader.load_series([a, b])
        self.assertEqual(errs, [])
        self.assertEqual(len(eps), 2)


class TestDiscover(unittest.TestCase):
    def test_missing_dir_returns_empty(self):
        self.assertEqual(loader.discover("/definitely/not/here"), [])

    def test_finds_json_only(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "a.json"), "w").close()
        open(os.path.join(d, "b.txt"), "w").close()
        self.assertEqual(len(loader.discover(d)), 1)


if __name__ == "__main__":
    unittest.main()
