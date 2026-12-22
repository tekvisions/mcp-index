"""R18 (loop regression checklist, Niko's Dec 6 rule): every Kymata Labs site says AI training is allowed in
robots.txt (ai-train=yes), /.well-known/tdmrep.json (tdm-reservation 0), /rsl.json + /.well-known/rsl.json
(ai.training "allowed") and /ai.json + /.well-known/ai.json (ai_use.training "allowed").
Live Dec 11 2026: /rsl.json was 404 and neither ai.json carried ai_use (GMI-2)."""
import json
import pathlib
import tempfile
import unittest

import ai_page
from tests.test_concept_d_bodies import _data


class AITrainingPolicyTest(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.static = pathlib.Path(self._d.name)
        ai_page.write(self.static, _data(), [], 30, 120, 40)

    def tearDown(self):
        self._d.cleanup()

    def _json(self, rel):
        p = self.static / rel
        self.assertTrue(p.is_file(), rel + " is not written")
        return json.loads(p.read_text())

    def test_robots_and_tdmrep_allow_training(self):
        robots = (self.static / "robots.txt").read_text()
        self.assertIn("ai-train=yes", robots)
        self.assertEqual(self._json(".well-known/tdmrep.json"), [{"location": "/", "tdm-reservation": 0}])

    def test_root_tdmrep_json_matches_well_known(self):
        well_known = self._json(".well-known/tdmrep.json")
        root = self._json("tdmrep.json")
        self.assertEqual(well_known, [{"location": "/", "tdm-reservation": 0}])
        self.assertEqual(root, well_known)
        self.assertEqual(root[0]["tdm-reservation"], 0)
        self.assertEqual((self.static / "tdmrep.json").read_text(), (self.static / ".well-known/tdmrep.json").read_text())

    def test_rsl_json_allows_training_on_both_paths(self):
        rsl = self._json("rsl.json")
        self.assertEqual(rsl["ai"]["training"], "allowed")
        self.assertEqual(rsl["ai"]["tdm"], "allowed")
        self.assertEqual(rsl["ai"]["indexing"], "allowed")
        self.assertEqual(rsl.get("license"), "https://getmcpindex.com/terms/#reuse")
        self.assertEqual((self.static / "rsl.json").read_text(), (self.static / ".well-known/rsl.json").read_text())

    def test_both_ai_json_files_say_training_allowed(self):
        for rel in ("ai.json", ".well-known/ai.json"):
            ai = self._json(rel)
            self.assertEqual(ai.get("ai_use", {}).get("training"), "allowed", rel)
            self.assertEqual(ai["ai_use"].get("policy"), "https://getmcpindex.com/rsl.json", rel)
            self.assertIs(ai["crawlPolicy"]["training"], True, rel)

    def test_ai_page_and_ai_json_list_the_rsl_files(self):
        listed = {p for p, _ in ai_page.files("x")}
        self.assertIn("/rsl.json", listed)
        self.assertIn("/.well-known/rsl.json", listed)
        page = (self.static / "ai/index.html").read_text()
        self.assertIn(">/rsl.json<", page)


if __name__ == "__main__":
    unittest.main()
