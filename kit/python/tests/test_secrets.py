import os, stat, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import bolt_app_kit as k


def stub(d, name, body):
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(p, 0o755)


class SecretTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.old = dict(os.environ)
        os.environ["HOME"] = self.home
        os.environ["USERPROFILE"] = self.home
        os.environ.pop("MY_KEY", None)
        self.tools = tempfile.mkdtemp()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old)

    def env_file(self, mode=0o600, body="MY_KEY=file-secret-1\n"):
        p = k.env_file_path("demo")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
        os.chmod(p, mode)

    def get(self, **kw):
        return k.get_secret("demo", "MY_KEY", tool_dirs=[self.tools], **kw)

    def test_nothing_found(self):
        s = self.get()
        self.assertFalse(s)
        self.assertEqual(s.problem, "")

    @unittest.skipIf(os.name == "nt", "POSIX stubs")
    def test_env_beats_keychain_beats_file(self):
        self.env_file()
        stub(self.tools, "security", 'echo keychain-secret-2')
        stub(self.tools, "secret-tool", 'echo keychain-secret-2')
        self.assertEqual(self.get(os_="macos").value, "keychain-secret-2")
        os.environ["MY_KEY"] = "env-secret-3"
        s = self.get(os_="macos")
        self.assertEqual((s.value, s.source), ("env-secret-3", "env"))

    def test_file_is_used_when_there_is_no_keychain(self):
        self.env_file()
        s = self.get(os_="macos")
        self.assertEqual((s.value, s.source), ("file-secret-1", "file"))

    @unittest.skipIf(os.name == "nt", "mode bits")
    def test_loose_file_permissions_are_refused_and_explained(self):
        self.env_file(0o644)
        s = self.get(os_="macos")
        self.assertFalse(s)
        self.assertIn("other users", s.problem)

    @unittest.skipUnless(os.name == "nt", "Windows NTFS ACLs")
    def test_windows_world_readable_env_file_is_refused(self):
        import subprocess
        self.env_file()
        p = k.env_file_path("demo")
        subprocess.run(["icacls", p, "/grant", "Everyone:R"], check=True, capture_output=True)
        try:
            s = self.get(os_="windows")
            self.assertFalse(s)
            self.assertIn("other users", s.problem)
        finally:
            subprocess.run(["icacls", p, "/remove", "Everyone"], check=False, capture_output=True)

    def test_icacls_world_readable_parser(self):
        fn = k.secrets._icacls_world_readable
        self.assertFalse(fn("C:\\Users\\alice\\.env BUILTIN\\Administrators:(I)(F)\n                 NT AUTHORITY\\SYSTEM:(I)(F)\n                 DESKTOP\\alice:(I)(F)\n"))
        self.assertTrue(fn("C:\\Users\\alice\\.env Everyone:(R)\n                 DESKTOP\\alice:(F)\n"))
        self.assertTrue(fn("C:\\Users\\alice\\.env BUILTIN\\Users:(I)(RX)\n"))
        self.assertTrue(fn("C:\\Users\\alice\\.env NT AUTHORITY\\Authenticated Users:(R)\n"))
        self.assertFalse(fn("C:\\Users\\alice\\.env Everyone:(DENY)(R)\n                 DESKTOP\\alice:(F)\n"))
        self.assertFalse(fn("C:\\Users\\alice\\.env Everyone:(N)\n                 DESKTOP\\alice:(F)\n"))
        self.assertTrue(fn("C:\\Users\\alice\\dir(n)\\.env Everyone:(R)\n"))
        self.assertTrue(fn(""))

    @unittest.skipIf(os.name == "nt", "POSIX stubs")
    def test_windows_world_readable_with_stub_icacls(self):
        self.env_file()
        p = k.env_file_path("demo")
        stub(self.tools, "icacls", 'printf "C:\\\\path Everyone:(R)\\n"')
        self.assertTrue(k.secrets._windows_world_readable(p, dirs=[self.tools]))
        stub(self.tools, "icacls", 'printf "C:\\\\path DESKTOP\\\\alice:(F)\\n"')
        self.assertFalse(k.secrets._windows_world_readable(p, dirs=[self.tools]))
        stub(self.tools, "icacls", 'exit 5')
        self.assertTrue(k.secrets._windows_world_readable(p, dirs=[self.tools]))
        empty_dir = tempfile.mkdtemp()
        self.assertTrue(k.secrets._windows_world_readable(p, dirs=[empty_dir]))

    def test_from_file_uses_windows_acl_check_when_no_getuid(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        self.env_file()
        p = k.env_file_path("demo")
        fake_os = SimpleNamespace(
            name="nt",
            lstat=os.lstat,
            open=os.open,
            fdopen=os.fdopen,
            O_RDONLY=os.O_RDONLY,
            path=os.path,
        )
        with patch.object(k.secrets, "os", fake_os):
            with patch.object(k.secrets, "_windows_world_readable", return_value=True) as chk:
                s = k.secrets._from_file("demo", "MY_KEY", path=p)
                self.assertFalse(s)
                self.assertIn("other users", s.problem)
                chk.assert_called_once_with(p)
            with patch.object(k.secrets, "_windows_world_readable", return_value=False) as chk:
                s = k.secrets._from_file("demo", "MY_KEY", path=p)
                self.assertEqual((s.value, s.source), ("file-secret-1", "file"))
                chk.assert_called_once_with(p)

    @unittest.skipIf(os.name == "nt", "POSIX stubs")
    def test_failing_keychain_tool_is_not_a_hit(self):
        stub(self.tools, "security", 'exit 44')
        self.assertFalse(self.get(os_="macos"))

    def test_repr_never_shows_the_value(self):
        self.env_file()
        self.assertNotIn("file-secret-1", repr(self.get(os_="macos")))

    def test_bad_names_are_refused(self):
        with self.assertRaises(ValueError):
            k.get_secret("../x", "MY_KEY")
        with self.assertRaises(ValueError):
            k.get_secret("demo", "A B")

    def test_setup_hint_has_no_key_and_names_the_service(self):
        for o in ("macos", "linux", "windows"):
            h = k.setup_hint("demo", "MY_KEY", o)
            self.assertIn("MY_KEY", h)
        self.assertIn("bolt-app-demo", k.setup_hint("demo", "MY_KEY", "macos"))

    def test_hostile_key_in_an_error_message_and_in_a_url_is_redacted(self):
        key = "sk_live_abcDEF123456"
        msg = "HTTPError 401 for https://user:%s@api.example.com/v1/x?api_key=%s&other=1 body: Bearer %s rejected" % (key, key, key)
        out = k.redact(msg, [key])
        self.assertNotIn(key, out)
        self.assertIn("api.example.com", out)
        self.assertIn("other=1", out)
        # even when the key is unknown to the caller, the URL shapes are cleaned
        out2 = k.redact("GET https://bob:hunter2pw@h.example.com/?token=abc123xyz", [])
        self.assertNotIn("hunter2pw", out2)
        self.assertNotIn("abc123xyz", out2)

    def test_short_secrets_are_not_replaced_everywhere(self):
        self.assertEqual(k.redact("a b c", ["a"]), "a b c")


if __name__ == "__main__":
    unittest.main()
