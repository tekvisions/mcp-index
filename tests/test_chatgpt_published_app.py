import unittest
from build_data import client_setup

ZSKY_APP = "https://chatgpt.com/plugins/plugin_asdk_app_6af9bcd7248c8191bbdd86f8063273f9"


def remote(name, url):
    return {"name": name, "remotes": [{"type": "streamable-http", "url": url}]}


class ChatGPTPublishedApp(unittest.TestCase):
    """ZSky report, 2026-12-12: ZSky is a published ChatGPT app, so its ChatGPT steps
    are the app page (Install, connect the account, @ZSky), per zsky.ai/mcp-setup#chatgpt."""

    def test_zsky_chatgpt_steps_use_its_published_app(self):
        b = dict(client_setup(remote("ai.zsky/zsky", "https://mcp.zsky.ai/mcp"))["blocks"])
        self.assertIn(ZSKY_APP, b["ChatGPT"])
        self.assertIn("Install", b["ChatGPT"])
        self.assertIn("@ZSky", b["ChatGPT"])
        self.assertNotIn("Settings → MCP servers → Add server", b["ChatGPT"])

    def test_zsky_override_leaves_other_clients_alone(self):
        b = dict(client_setup(remote("ai.zsky/zsky", "https://mcp.zsky.ai/mcp"))["blocks"])
        self.assertEqual(b["Claude Code"], "claude mcp add --transport http zsky https://mcp.zsky.ai/mcp")

    def test_other_servers_keep_the_desktop_app_steps(self):
        # learn.chatgpt.com/docs/extend/mcp, read 2026-12-13: ChatGPT desktop app
        # Settings > MCP servers > Add server > Save > Restart.
        b = dict(client_setup(remote("com.acme/api", "https://mcp.acme.com/mcp"))["blocks"])
        self.assertTrue(b["ChatGPT"].startswith("Settings → MCP servers → Add server\n"))


if __name__ == "__main__":
    unittest.main()
