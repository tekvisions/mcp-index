"""Promotion refuses a dirty checkout, so every file the workflow writes into the repo must be ignored."""
import pathlib, re, subprocess, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class CleanTree(unittest.TestCase):
    def test_workflow_cache_files_are_gitignored(self):
        wf = (ROOT / ".github/workflows/update.yml").read_text()
        paths = set(re.findall(r"--cache (\S+)", wf)) | set(re.findall(r"^\s+path: (\S+)$", wf, re.M))
        self.assertIn(".signals-cache.json.gz", paths)
        for p in paths:
            r = subprocess.run(["git", "check-ignore", "-q", p], cwd=ROOT)
            self.assertEqual(r.returncode, 0, f"{p} is written by the workflow but not gitignored")


if __name__ == "__main__":
    unittest.main()
