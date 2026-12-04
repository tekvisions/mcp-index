"""DOM and token contracts for server-detail accessibility fixes."""
import re
import unittest

ROOT_CSS = None


def css():
    global ROOT_CSS
    if ROOT_CSS is None:
        import pathlib
        ROOT_CSS = pathlib.Path(__file__).resolve().parents[1].joinpath("style.css").read_text()
    return ROOT_CSS


def _channel(value):
    value = value / 255
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def contrast(fg, bg):
    def lum(hex_color):
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)
    hi, lo = sorted((lum(fg), lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def dark_tokens():
    block = re.search(r":root,\[data-theme=dark\]\{([^}]+)\}", css()).group(1)
    return dict(re.findall(r"--([a-z0-9-]+):(#[0-9A-Fa-f]{6})", block))


class ServerDetailA11y(unittest.TestCase):
    def test_code_blocks_cannot_exceed_their_panel(self):
        text = css()
        self.assertIn("pre,pre.code,pre.blk{max-width:100%;overflow-x:auto;box-sizing:border-box}", text)

    def test_new_badge_is_a_compact_pill_even_inside_a_heading(self):
        text = css()
        self.assertIn(".new-flag{margin:12px 0 0}", text)
        self.assertRegex(
            text,
            r"\.new-flag \.new,h1 \.new:not\(\.d-move\)\{[^}]*font:650 12\.5px/1 var\(--sans\)",
        )
        self.assertRegex(text, r"\.new-flag \.new,h1 \.new:not\(\.d-move\)\{[^}]*border-radius:999px")
        self.assertIn("h1 .new:not(.d-move){margin-left:12px}", text)

    def test_mobile_stats_padding_is_equal_on_every_side(self):
        text = css()
        self.assertRegex(text, r"@media\(max-width:720px\)\{[^}]*\.d-stats\{padding-inline:16px\}")
        self.assertRegex(text, r"@media\(max-width:720px\)\{[^}]*\.d-stats\{padding-block:16px\}")

    def test_metadata_foreground_clears_aa_on_dark_surfaces(self):
        text = css()
        self.assertIn(".decl{color:var(--ink2)}", text)
        tokens = dark_tokens()
        for surface in ("bg", "card"):
            ratio = contrast(tokens["ink2"], tokens[surface])
            self.assertGreaterEqual(ratio, 4.5, f"ink2 on {surface} is {ratio:.2f}")


if __name__ == "__main__":
    unittest.main()
