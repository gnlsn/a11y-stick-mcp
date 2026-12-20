import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from a11y_stick_mcp import __version__
from a11y_stick_mcp.auditor import audit_html, audit_path
from a11y_stick_mcp.cli import main as cli_main
from a11y_stick_mcp.rules import list_rules
from a11y_stick_mcp.server import handle_request, serve_stdio

CLEAN_HTML = """<!DOCTYPE html>
<html lang="en">
<head><title>Accessible Demo</title></head>
<body>
  <a href="#main">Skip to main content</a>
  <main id="main">
    <img src="logo.png" alt="StickMan logo">
    <label for="email">Email</label>
    <input id="email" type="email">
    <button type="button" style="width: 44px; height: 44px;">Submit</button>
    <video muted controls autoplay src="clip.mp4"></video>
  </main>
</body>
</html>
"""


class TestAuditorRules(unittest.TestCase):
    def test_clean_html_scores_100_grade_a(self):
        report = audit_html(CLEAN_HTML, "clean.html")
        self.assertEqual(report["score"], 100)
        self.assertEqual(report["grade"], "A")
        self.assertEqual(report["total_issues"], 0)

    def test_detects_non_keyboard_clickable_div(self):
        html = '<div onclick="save()">Save</div>'
        report = audit_html(html)
        ids = [f["rule_id"] for f in report["findings"]]
        self.assertIn("NO_KEYBOARD_CLICKABLE", ids)

    def test_allows_proper_aria_clickable_div(self):
        html = '<div role="button" tabindex="0" onclick="save()" onkeydown="onKey(event)">Save</div>'
        report = audit_html(html)
        ids = [f["rule_id"] for f in report["findings"]]
        self.assertNotIn("NO_KEYBOARD_CLICKABLE", ids)

    def test_detects_positive_tabindex(self):
        html = '<button tabindex="3">Next</button>'
        report = audit_html(html)
        self.assertIn("POSITIVE_TABINDEX", [f["rule_id"] for f in report["findings"]])

    def test_detects_missing_button_name(self):
        html = '<button><span class="icon"></span></button>'
        report = audit_html(html)
        self.assertIn("MISSING_BUTTON_NAME", [f["rule_id"] for f in report["findings"]])

    def test_button_with_aria_label_or_img_alt_passes(self):
        html = '<button aria-label="Close"><span></span></button><button><img src="x.png" alt="Delete"></button>'
        report = audit_html(html)
        self.assertNotIn("MISSING_BUTTON_NAME", [f["rule_id"] for f in report["findings"]])

    def test_detects_missing_img_alt_and_form_label(self):
        html = '<img src="a.png"><input type="text" id="name">'
        report = audit_html(html)
        ids = [f["rule_id"] for f in report["findings"]]
        self.assertIn("MISSING_IMG_ALT", ids)
        self.assertIn("MISSING_FORM_LABEL", ids)

    def test_detects_document_level_rules(self):
        html = "<html><head></head><body><p>Hello</p></body></html>"
        report = audit_html(html)
        ids = [f["rule_id"] for f in report["findings"]]
        self.assertIn("MISSING_HTML_LANG", ids)
        self.assertIn("MISSING_DOC_TITLE", ids)
        self.assertIn("MISSING_SKIP_LINK", ids)

    def test_detects_small_target_autoplay_and_accesskey(self):
        html = (
            '<button style="width: 16px; height: 16px;" accesskey="s">Go</button>'
            '<video autoplay src="loud.mp4"></video>'
        )
        report = audit_html(html)
        ids = [f["rule_id"] for f in report["findings"]]
        self.assertIn("SMALL_INLINE_TARGET", ids)
        self.assertIn("CHORDED_ACCESSKEY", ids)
        self.assertIn("AUTOPLAY_MEDIA", ids)

    def test_rule_registry_has_11_rules(self):
        rules = list_rules()
        self.assertEqual(len(rules), 11)
        self.assertTrue(all("wcag" in r and "fix" in r for r in rules))

    def test_recursive_directory_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "good.html").write_text(CLEAN_HTML, encoding="utf-8")
            sub = root / "sub"
            sub.mkdir()
            (sub / "bad.html").write_text('<div onclick="go()">Go</div>', encoding="utf-8")
            # node_modules should be ignored
            nm = root / "node_modules"
            nm.mkdir()
            (nm / "ignore.html").write_text('<img src="x.png">', encoding="utf-8")

            summary = audit_path(str(root))
            self.assertEqual(summary["files_scanned"], 2)
            self.assertEqual(summary["total_issues"], 1)
            self.assertLess(summary["average_score"], 100)


class TestMCPServer(unittest.TestCase):
    def test_initialize_ping_and_notification(self):
        init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "a11y-stick-mcp")
        self.assertEqual(init_resp["result"]["serverInfo"]["version"], __version__)

        self.assertIsNone(handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        ping_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        self.assertEqual(ping_resp["result"], {})

    def test_tools_list_and_call_audit_html(self):
        tl = handle_request({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        names = [t["name"] for t in tl["result"]["tools"]]
        self.assertEqual(names, ["audit_html", "audit_path", "list_rules"])

        call = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "audit_html", "arguments": {"html": '<div onclick="x()">Tap</div>'}},
            }
        )
        self.assertFalse(call["result"]["isError"])
        payload = json.loads(call["result"]["content"][0]["text"])
        self.assertEqual(payload["findings"][0]["rule_id"], "NO_KEYBOARD_CLICKABLE")

    def test_stdio_content_length_and_newline_framing(self):
        req1 = json.dumps({"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "list_rules", "arguments": {}}})
        framed_in = f"Content-Length: {len(req1.encode('utf-8'))}\r\n\r\n{req1}\n".encode("utf-8")
        out_framed = io.BytesIO()
        serve_stdio(io.BytesIO(framed_in), out_framed)
        raw_out = out_framed.getvalue().decode("utf-8")
        self.assertTrue(raw_out.startswith("Content-Length:"))
        body = raw_out.split("\r\n\r\n", 1)[1]
        data = json.loads(body)
        self.assertEqual(data["id"], 10)
        self.assertEqual(len(json.loads(data["result"]["content"][0]["text"])["rules"]), 11)

        # Newline-delimited check
        req2 = (json.dumps({"jsonrpc": "2.0", "id": 11, "method": "ping"}) + "\n").encode("utf-8")
        out_nl = io.BytesIO()
        serve_stdio(io.BytesIO(req2), out_nl)
        self.assertEqual(json.loads(out_nl.getvalue().decode("utf-8"))["id"], 11)


class TestCLI(unittest.TestCase):
    def _run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(argv)
        return rc, buf.getvalue()

    def test_version_and_rules(self):
        buf = io.StringIO()
        with self.assertRaises(SystemExit) as ctx:
            with redirect_stdout(buf):
                cli_main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn(__version__, buf.getvalue())

        rc, out = self._run_cli(["rules"])
        self.assertEqual(rc, 0)
        self.assertIn("NO_KEYBOARD_CLICKABLE", out)

    def test_audit_json_and_fail_below(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "page.html"
            bad.write_text('<div onclick="go()">Go</div><img src="x.png">', encoding="utf-8")
            rc, out = self._run_cli(["audit", str(bad), "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(out)
            self.assertEqual(data["total_issues"], 2)

            rc_fail, _ = self._run_cli(["audit", str(bad), "--fail-below", "90"])
            self.assertEqual(rc_fail, 1)


if __name__ == "__main__":
    unittest.main()
