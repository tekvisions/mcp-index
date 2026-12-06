import unittest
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
