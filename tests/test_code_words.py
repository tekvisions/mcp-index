import unittest
from pathlib import Path
import shell


class CodeWords(unittest.TestCase):
    def test_flags_stay_nowrap_and_urls_are_allowed_to_break(self):
        html = shell.code_words("claude mcp add --transport http github-mcp-server https://api.githubcopilot.com/mcp/")
        self.assertIn('<span class="w">--transport</span>', html)
        self.assertIn('<span class="w">http</span>', html)
        self.assertIn('<span class="w br">https://api.githubcopilot.com/mcp/</span>', html)
        self.assertNotIn('<span class="w">https://api.githubcopilot.com/mcp/</span>', html)
        html = shell.code_words("claude mcp add --transport stdio chrome-devtools-mcp -- npx -y chrome-devtools-mcp")
        self.assertIn('<span class="w">--transport</span>', html)
        self.assertIn('<span class="w br">chrome-devtools-mcp</span>', html)

    def test_config_and_multiline_blocks_are_left_as_plain_text(self):
        self.assertEqual(shell.code_words('{ "mcpServers": {} }'), '{ &quot;mcpServers&quot;: {} }')
        self.assertEqual(shell.code_words("a\nb"), "a\nb")


class WrapCss(unittest.TestCase):
    def test_break_class_overrides_nowrap_inside_quick_install(self):
        """quick-install words are nowrap so flags stay whole; .w.br must still wrap on a phone."""
        css = Path(__file__).resolve().parents[1].joinpath("style.css").read_text()
        self.assertIn(".quick-install .code .w.br", css)
        # same media query that sets pre-wrap must include that more-specific selector
        chunk = css.split("@media(max-width:640px)")[-1]
        self.assertIn("white-space:pre-wrap", chunk)
        self.assertIn(".quick-install .code .w.br", chunk)
