import io
import json
import socket
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import install as w


def plan(*answers):
    with (
        patch("builtins.input", side_effect=answers),
        patch.object(w, "available", return_value=True),
    ):
        return w.configure()


class Installer(unittest.TestCase):
    def setUp(self):
        out = redirect_stdout(io.StringIO())
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def test_default(self):
        p = plan("", "", "", "")
        files = w.render(p, "dir")
        self.assertEqual(list(files), [".env"])
        self.assertIn("ALLOW_REGISTRATION=0\n", files[".env"])
        self.assertEqual(p["api"], "http://127.0.0.1:8080")

    def test_existing(self):
        p = plan(
            "2",
            "2",
            "4",
            "https://user@bad.example",
            "https://app.example.org",
            "https://api.example.org/../",
            "https://api.example.org/gw/",
        )
        f = w.render(p, "dir")
        self.assertNotIn("edge.yml", f)
        self.assertIn("location /gw/", f["nginx.locations"])
        self.assertIn("UI_API_URL=https://api.example.org/gw\n", f[".env"])
        self.assertIn("LIVE_WRITES=0\n", f[".env"])
        self.assertIn("ALLOW_REGISTRATION=1\n", f[".env"])

    def test_multiple_interfaces(self):
        with patch.object(w, "addresses", return_value=["10.0.0.1", "10.0.0.2"]):
            p = plan("1", "1", "2", "10.0.0.2", "9090")
        self.assertEqual(p["bind"], "10.0.0.2")
        self.assertEqual(w.category("100.64.1.1"), "运营商 NAT")
        self.assertIn("10.0.0.2:9090:80", w.render(p, "dir")["edge.yml"])

    def test_no_live_lan(self):
        with (
            patch.object(w, "addresses", return_value=[]),
            self.assertRaises(SystemExit),
        ):
            plan("2", "1", "2")

    def test_public_manual(self):
        with (
            patch.object(w, "addresses", return_value=[]),
            patch.object(w.urllib.request, "urlopen", side_effect=OSError),
        ):
            p = plan(
                "1", "1", "3", "y", "8.8.8.8", "app.example.org", "api.example.org"
            )
        f = w.render(p, "dir")
        self.assertIn("reverse_proxy gateway:8000", f["Caddyfile"])
        self.assertNotIn("internal", f["Caddyfile"])
        self.assertEqual(
            json.loads(f["edge.yml"])["services"]["edge"]["ports"],
            ["0.0.0.0:80:80", "0.0.0.0:443:443"],
        )

    def test_dns(self):
        with (
            patch.object(
                socket,
                "getaddrinfo",
                side_effect=[
                    OSError(),
                    [(None, None, None, None, ("::1", 0))],
                    [(None, None, None, None, ("8.8.8.8", 0))],
                ],
            ),
            patch("builtins.input", side_effect=["r", "r"]),
        ):
            w.check_dns({"hosts": ["example.org"], "ip": "8.8.8.8", "kind": "3"})

    def test_invalid(self):
        for s in (
            "localhost",
            "host.test",
            "*.example.org",
            "x.com:3000",
            "x.com\n{",
            "a.example.net/gw",
        ):
            self.assertFalse(w.domain(s))

    def test_port(self):
        with socket.socket() as sock:
            sock.bind((w.LOCAL, 0))
            busy = sock.getsockname()[1]
            spare = w.free([busy])
            with patch("builtins.input", side_effect=[str(busy), str(spare)]):
                self.assertEqual(w.port(w.LOCAL, busy, []), spare)

    def test_rehearsal(self):
        p = plan("1", "1", "5", "")
        f = w.render(p, "dir")
        self.assertEqual(f["Caddyfile"].count("tls internal"), 2)
        self.assertIn("127.0.0.1:8443:443", f["edge.yml"])

    def test_preserve(self):
        p = plan("1", "1", "5", "")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "example"
            w.save(folder, p)
            self.assertEqual(w.load(folder), p)
            with self.assertRaises(SystemExit):
                w.save(folder, p)
            (folder / "Caddyfile").write_text("custom")
            with self.assertRaises(SystemExit):
                w.load(folder)
            self.assertEqual((folder / "Caddyfile").read_text(), "custom")

    def test_tls_error_recovery(self):
        with patch.object(w, "addresses", return_value=[]):
            p = plan("1", "1", "3", "n", "8.8.8.8", "app.example.org", "")
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(w, "run") as runner,
            patch.object(w.time, "sleep"),
            patch.object(w, "probe", side_effect=[False] * 15 + [True]),
        ):
            runner.return_value.returncode = 0
            folder = Path(tmp) / "test"
            w.save(folder, p)
            with (
                patch.object(w, "language", "zh"),
                self.assertRaisesRegex(SystemExit, "证书"),
            ):
                w.launch(folder, p)
            w.launch(folder, w.load(folder))

    def test_system_locale(self):
        for env, result in [
            ({"LANG": "zh_CN.UTF-8"}, "zh"),
            ({"LANG": "en_US", "LC_MESSAGES": "zh-Hant"}, "zh"),
            ({"LANG": "zh_CN", "LC_ALL": "C.UTF-8"}, "en"),
            ({"LANG": "fr_FR"}, "en"),
        ]:
            with patch.dict(w.os.environ, env, clear=True):
                self.assertEqual(w.system_language(), result)

    def test_switch_while_confirming(self):
        with (
            patch.object(w, "language", "auto"),
            patch.object(w, "system_language", return_value="zh"),
            patch("builtins.input", side_effect=["/en", "/zh", "/auto", ""]) as prompt,
        ):
            self.assertEqual(w.ask(("Confirm", "确认"), "n"), "n")
            self.assertEqual(
                [call.args[0].split()[0] for call in prompt.call_args_list],
                ["确认", "Confirm", "确认", "确认"],
            )
            self.assertEqual(w.language, "auto")

    def test_language_independent_config(self):
        with (
            patch.object(w, "language", "en"),
            patch.object(w, "free", return_value=28001),
        ):
            english = plan("", "", "", "")
            self.assertEqual(english, plan("/zh", "", "", "/en", "", ""))
            with (
                self.assertRaisesRegex(SystemExit, "LAN HTTP"),
                patch.object(w, "addresses", return_value=[]),
            ):
                plan("2", "1", "2")
