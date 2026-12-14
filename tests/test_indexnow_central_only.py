"""Per-repo IndexNow sending is off: the central sender in tekvisions/indexnow-budget is the only thing that submits for getmcpindex."""
import pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class CentralOnly(unittest.TestCase):
    def test_the_update_workflow_never_runs_the_indexnow_step(self):
        wf = (ROOT / ".github/workflows/update.yml").read_text()
        step = wf.split("- name: Notify IndexNow", 1)[1].split("- name:", 1)[0]
        self.assertRegex(step, r"if: \$\{\{ false &&")

    def test_no_other_workflow_submits_to_indexnow(self):
        for wf in (ROOT / ".github/workflows").glob("*.yml"):
            text = wf.read_text()
            for m in re.finditer(r"run: python (indexnow_release|indexnow_ping)\.py", text):
                self.assertEqual(wf.name, "update.yml", wf.name)
                before = text[:m.start()]
                step = before[before.rfind("- name:"):]
                self.assertIn("if: $" + "{{ false &&", step, wf.name)


if __name__ == "__main__":
    unittest.main()
