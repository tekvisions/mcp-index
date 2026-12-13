"""update.yml deploys on every merge to main without letting the bot's state commits loop."""
import pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BOT_STATE = ("publication-state.json", ".catalog-state.json.gz", "route-history.json")


def text():
    return (ROOT / ".github/workflows/update.yml").read_text()


def block(src, key, indent):
    """Lines of the YAML mapping 'key:' at the given indent, up to the next line at that indent or less."""
    lines = src.splitlines()
    start = next((i for i, l in enumerate(lines) if l == " " * indent + key + ":" or l.startswith(" " * indent + key + ":")), None)
    if start is None:
        return None
    out = []
    for l in lines[start + 1:]:
        if l.strip() and len(l) - len(l.lstrip()) <= indent and not l.lstrip().startswith("#"):
            break
        out.append(l)
    return "\n".join(out)


class PushDeploysMain(unittest.TestCase):
    def test_push_to_main_triggers_update(self):
        on = block(text(), "on", 0)
        push = block(on, "push", 2)
        self.assertIsNotNone(push, "update.yml needs a push trigger so a merge to main deploys")
        self.assertRegex(push, r"(?m)^    branches: \[main\]$")

    def test_bot_state_commits_are_ignored_by_path(self):
        push = block(block(text(), "on", 0), "push", 2) or ""
        ignored = block(push, "paths-ignore", 4) or ""
        for p in BOT_STATE:
            self.assertIn("- " + p, ignored, p)

    def test_loop_guard_skips_bot_actor_and_bot_or_skip_ci_messages_on_push_only(self):
        job = block(block(text(), "jobs", 0), "should-refresh", 2)
        guard = block(job, "if", 4)
        self.assertIsNotNone(guard, "should-refresh needs the push loop guard")
        self.assertIn("github.event_name != 'push'", guard)
        self.assertIn("github.actor != 'github-actions[bot]'", guard)
        self.assertIn("!startsWith(github.event.head_commit.message, 'data:')", guard)
        self.assertIn("!contains(github.event.head_commit.message, '[skip ci]')", guard)

    def test_push_runs_promote_after_candidate_checks(self):
        job = block(block(text(), "jobs", 0), "refresh", 2)
        promote = re.search(r"PROMOTE: (.*)", job).group(1)
        self.assertIn("github.event_name == 'push'", promote)
        self.assertIn("github.event_name == 'schedule'", promote)
        self.assertIn("inputs.promote == true", promote)
        self.assertIn("--promote", job)

    def test_concurrency_group_unchanged(self):
        conc = block(text(), "concurrency", 0)
        self.assertIn("group: update", conc)
        self.assertIn("cancel-in-progress: false", conc)


if __name__ == "__main__":
    unittest.main()
