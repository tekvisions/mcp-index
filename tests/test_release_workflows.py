"""update.yml scratch files must not dirty the checkout before publication_state.persist."""
import pathlib, re, subprocess, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRATCH = (
    "mirror.sqlite",
    "mirror.sqlite.gz",
    "checkpoint.json",
    "download.out",
    "download.err",
    "signals-cache.json.gz",
)
RELEASE_ASSETS = ("mirror.sqlite.gz", "checkpoint.json", "signals-cache.json.gz")


def workflow():
    return (ROOT / ".github/workflows/update.yml").read_text()


def local_scratch_paths(text):
    """Local paths for the named scratch files. Skip --pattern asset names."""
    names = "|".join(re.escape(name) for name in sorted(SCRATCH, key=len, reverse=True))
    found = []
    for match in re.finditer(r"(--pattern\s+)?((?:[\w.-]+/)*)(" + names + r")", text):
        if match.group(1):
            continue
        start = match.start(2)
        if start and text[start - 1] in "._":
            continue
        found.append(match.group(2) + match.group(3))
    return found


def release_asset_paths(text):
    paths = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("gh release create mirror-state ") and not stripped.startswith(
            "gh release upload mirror-state "
        ):
            continue
        tokens = stripped.split()
        for token in tokens[4:]:
            if token.startswith("-"):
                break
            paths.append(token)
    return paths


class UpdateScratchPaths(unittest.TestCase):
    def test_scratch_download_and_upload_paths_stay_under_release(self):
        text = workflow()
        paths = local_scratch_paths(text)
        for name in SCRATCH:
            self.assertTrue(
                any(path.endswith("/" + name) or path == name for path in paths),
                f"{name} is not referenced as a local path in update.yml",
            )
        for path in paths:
            ignored = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0
            under_release = path.startswith(".release/")
            self.assertTrue(
                under_release or ignored,
                f"{path} is written by update.yml but is neither under .release/ nor gitignored",
            )
            self.assertTrue(
                under_release,
                f"{path} must live under .release/ so publication_state.persist sees a clean tree",
            )

    def test_mirror_scratch_files_live_under_release_mirror(self):
        text = workflow()
        self.assertIn("mkdir -p .release/mirror", text)
        for name in SCRATCH:
            self.assertIn(".release/mirror/" + name, text)

    def test_mirror_state_uploads_keep_release_asset_basenames(self):
        assets = release_asset_paths(workflow())
        self.assertTrue(assets, "update.yml must upload mirror-state assets")
        names = {pathlib.PurePosixPath(path).name for path in assets}
        for name in RELEASE_ASSETS:
            self.assertIn(name, names)
        for path in assets:
            self.assertTrue(
                path.startswith(".release/mirror/"),
                f"{path} is uploaded from outside .release/mirror/",
            )
            self.assertIn(pathlib.PurePosixPath(path).name, RELEASE_ASSETS)


if __name__ == "__main__":
    unittest.main()
