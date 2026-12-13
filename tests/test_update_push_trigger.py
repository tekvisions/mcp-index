import pathlib, unittest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
BOT_STATE = {"publication-state.json", ".catalog-state.json.gz", "route-history.json"}


def workflow():
    return yaml.safe_load((ROOT / ".github/workflows/update.yml").read_text())


def triggers(wf):
    return wf.get("on", wf.get(True))  # PyYAML reads the bare key "on" as True


class PushDeploysMain(unittest.TestCase):
    def test_push_to_main_triggers_update(self):
        push = triggers(workflow()).get("push")
        self.assertIsInstance(push, dict, "update.yml needs a push trigger so a merge to main deploys")
        self.assertEqual(push.get("branches"), ["main"])

    def test_bot_state_commits_are_ignored_by_path(self):
        push = triggers(workflow()).get("push") or {}
        self.assertTrue(BOT_STATE <= set(push.get("paths-ignore") or []), push.get("paths-ignore"))

    def test_loop_guard_skips_bot_actor_and_bot_or_skip_ci_messages_on_push_only(self):
        jobs = workflow()["jobs"]
        guard = str(jobs["should-refresh"].get("if", ""))
        self.assertIn("github.event_name != 'push'", guard)
        self.assertIn("github.actor != 'github-actions[bot]'", guard)
        self.assertIn("startsWith(github.event.head_commit.message, 'data:')", guard)
        self.assertIn("!contains(github.event.head_commit.message, '[skip ci]')", guard)

    def test_push_runs_promote_after_candidate_checks(self):
        env = workflow()["jobs"]["refresh"]["env"]
        promote = str(env["PROMOTE"])
        self.assertIn("github.event_name == 'push'", promote)
        self.assertIn("github.event_name == 'schedule'", promote)
        self.assertIn("inputs.promote == true", promote)
        publish = next(s for s in workflow()["jobs"]["refresh"]["steps"] if s.get("name") == "Publish verified candidate and optionally promote")
        self.assertIn("--promote", publish["run"])

    def test_concurrency_group_unchanged(self):
        self.assertEqual(workflow()["concurrency"], {"group": "update", "cancel-in-progress": False})


if __name__ == "__main__":
    unittest.main()
