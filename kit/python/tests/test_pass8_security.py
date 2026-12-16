"""Pass 8 security regression tests: endpoint/hydrate path SSRF, @authority bypass, fixture_file confinement, and cross-host redirect header stripping."""
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import unittest.mock
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PY_DIR = os.path.abspath(os.path.join(HERE, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PY_DIR, "..", ".."))
ENGINE_PATH = os.path.join(PY_DIR, "bolt_app_engine.py")
RADAR_PATH = os.path.join(REPO_ROOT, "apps", "repo-radar", "scripts", "repo-radar__radar.py")

sys.path.insert(0, PY_DIR)
import bolt_app_kit as kit  # noqa: E402


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EndpointPathAndHydrateSSRF(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eng = _load_module("bolt_app_engine_pass8", ENGINE_PATH)

    def _base_cfg(self):
        return {
            "app": {"id": "sec-test", "chip": "sec-test", "title": "Sec Test"},
            "api": {"base_url": "https://api.example.com", "allowed_hosts": ["cdn.example.org"]},
            "endpoints": {
                "items": {
                    "path": "/v1/items",
                    "hydrate": {"path": "/v1/item/{id}.json", "limit": 5},
                }
            },
            "views": [{"id": "items", "endpoint": "items", "item": {"title": "{title}"}}],
        }

    def test_hydrate_path_validated_like_endpoint_path(self):
        for bad in (
            "https://evil.example.net/item/{id}.json",
            "http://api.example.com/item/{id}.json",
            "http://cdn.example.org/item/{id}.json",
            "https://api.example.com@evil.example.net/item/{id}.json",
            "https://user@api.example.com/item/{id}.json",
            "//evil.example.net/item/{id}.json",
            "@attacker.com/item/{id}.json",
            "item/{id}.json",
            "/\\evil.example.net/item/{id}.json",
        ):
            cfg = self._base_cfg()
            cfg["endpoints"]["items"]["hydrate"]["path"] = bad
            probs = self.eng.validate_config(cfg)
            self.assertTrue(probs, "expected validate_config to reject hydrate.path=%r" % bad)

        for good in (
            "/v1/item/{id}.json",
            "https://api.example.com/v1/item/{id}.json",
            "https://cdn.example.org/v1/item/{id}.json",
        ):
            cfg = self._base_cfg()
            cfg["endpoints"]["items"]["hydrate"]["path"] = good
            self.assertEqual(self.eng.validate_config(cfg), [], good)

    def test_relative_path_rejects_authority_confusion_and_missing_slash(self):
        for bad in (
            "@attacker.com",
            "@attacker.com/v1/items",
            "user@attacker.com/v1/items",
            "//attacker.com/v1/items",
            "//@attacker.com/v1/items",
            "/\\attacker.com/v1/items",
            "v1/items",
            "",
            "https://api.example.com@attacker.com/v1/items",
        ):
            cfg = self._base_cfg()
            cfg["endpoints"]["items"]["path"] = bad
            probs = self.eng.validate_config(cfg)
            self.assertTrue(probs, "expected validate_config to reject path=%r" % bad)

    def test_http_get_revalidates_hostname_and_relative_paths_before_request(self):
        api = {"base_url": "https://api.example.com", "allowed_hosts": ["cdn.example.org"]}
        dispatched = []

        class FakeResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        class FakeOpener:
            def open(self, req, timeout=None):
                dispatched.append((req.full_url, dict(req.headers)))
                return FakeResp(b'{"ok": true}')

        with unittest.mock.patch.object(urllib.request, "build_opener", return_value=FakeOpener()):
            for bad in (
                "@attacker.com/steal",
                "user@attacker.com/steal",
                "//attacker.com/steal",
                "/\\attacker.com/steal",
                "relative/no-slash",
                "https://evil.example.net/steal",
                "http://cdn.example.org/steal",
                "https://api.example.com@attacker.com/steal",
                "https://user@api.example.com/steal",
            ):
                with self.assertRaises(self.eng.ConfigError, msg=bad):
                    self.eng.http_get(api, "secret-token", bad, 3)
            self.assertEqual(dispatched, [], "no HTTP request may be dispatched for disallowed paths/hosts")

            # Allowed host works and does not receive the API key
            res = self.eng.http_get(api, "secret-token", "https://cdn.example.org/data.json", 3)
            self.assertEqual(res, {"ok": True})
            self.assertEqual(dispatched[-1][0], "https://cdn.example.org/data.json")
            self.assertNotIn("X-api-key", dispatched[-1][1])
            self.assertNotIn("X-API-Key", dispatched[-1][1])

            # Valid relative path on base_url works
            res = self.eng.http_get(api, "secret-token", "/v1/items", 3)
            self.assertEqual(res, {"ok": True})
            self.assertEqual(dispatched[-1][0], "https://api.example.com/v1/items")

    def test_hydrate_runtime_blocks_ssrf_without_network_call(self):
        api = {"base_url": "https://api.example.com"}
        ep = {"hydrate": {"path": "https://evil.example.net/item/{id}.json", "limit": 2}}
        dispatched = []

        with unittest.mock.patch.object(urllib.request, "build_opener", side_effect=lambda *a: dispatched.append(a)):
            with self.assertRaises(Exception):
                self.eng.hydrate(api, "secret-token", ep, {"data": [1, 2]}, kit.Deadline(3))
        self.assertEqual(dispatched, [])


class FixtureFileConfinement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eng = _load_module("bolt_app_engine_pass8_fx", ENGINE_PATH)

    def setUp(self):
        self.app_dir = tempfile.mkdtemp()
        self.outside = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.app_dir, ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(self.outside, ignore_errors=True))
        self.outside_json = os.path.join(self.outside, "secret.json")
        with open(self.outside_json, "w", encoding="utf-8") as f:
            json.dump({"items": [{"id": 1, "title": "leaked"}]}, f)

    def _cfg(self, fixture_file="fixtures.json"):
        return {
            "app": {"id": "fx-app", "chip": "fx-app", "title": "FX App"},
            "api": {"fixture_default": True, "fixture_file": fixture_file},
            "endpoints": {"items": {"path": "/items"}},
            "views": [{"id": "items", "endpoint": "items", "item": {"title": "{title}"}}],
        }

    def test_validate_config_and_read_fixtures_reject_traversal_and_symlinks(self):
        cfg_path = os.path.join(self.app_dir, "fx-app__config.json")
        for bad in (
            "../secret.json",
            "sub/../../secret.json",
            "..\\secret.json",
            self.outside_json,
            "/etc/passwd",
            "~/secret.json",
            "",
            ".",
        ):
            cfg = self._cfg(bad)
            probs = self.eng.validate_config(cfg, cfg_path=cfg_path)
            self.assertTrue(any("fixture_file" in e for e in probs), (bad, probs))
            # validate_config without cfg_path still rejects escaping fixture_file
            probs_no_path = self.eng.validate_config(cfg)
            self.assertTrue(any("fixture_file" in e for e in probs_no_path), (bad, probs_no_path))
            with self.assertRaises(self.eng.ConfigError, msg=bad):
                self.eng.read_fixtures(cfg, cfg_path)

        # Plain config.json (no prefix) also rejects traversal
        plain_cfg_path = os.path.join(self.app_dir, "config.json")
        with self.assertRaises(self.eng.ConfigError):
            self.eng.read_fixtures(self._cfg("../secret.json"), plain_cfg_path)

        # Leaf symlink inside app_dir must be rejected
        leaf_link = os.path.join(self.app_dir, "fx-app__link.json")
        os.symlink(self.outside_json, leaf_link)
        cfg_leaf = self._cfg("link.json")
        self.assertTrue(any("symlink" in e for e in self.eng.validate_config(cfg_leaf, cfg_path=cfg_path)))
        with self.assertRaises(self.eng.ConfigError):
            self.eng.read_fixtures(cfg_leaf, cfg_path)

        # Directory symlink escaping app_dir must be rejected
        dir_link = os.path.join(self.app_dir, "fx-app__esc")
        os.symlink(self.outside, dir_link)
        cfg_dir = self._cfg("esc/secret.json")
        self.assertTrue(any("symlink" in e for e in self.eng.validate_config(cfg_dir, cfg_path=cfg_path)))
        with self.assertRaises(self.eng.ConfigError):
            self.eng.read_fixtures(cfg_dir, cfg_path)

    def test_valid_confined_fixture_file_loads_cleanly(self):
        cfg_path = os.path.join(self.app_dir, "fx-app__config.json")
        fx_path = os.path.join(self.app_dir, "fx-app__fixtures.json")
        cfg = self._cfg("fixtures.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        with open(fx_path, "w", encoding="utf-8") as f:
            json.dump({"items": [{"id": 1, "title": "safe"}]}, f)

        loaded_cfg = self.eng.load_config(cfg_path)
        self.assertEqual(loaded_cfg["api"]["fixture_file"], "fixtures.json")
        self.assertEqual(self.eng.read_fixtures(loaded_cfg, cfg_path)["items"][0]["title"], "safe")


class RepoRadarRedirectSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.radar = _load_module("repo_radar_pass8", RADAR_PATH)

    def test_redirect_handler_is_per_request_instance_not_shared_class_state(self):
        self.assertFalse(hasattr(self.radar._Redirects, "hosts"))
        r1 = self.radar._Redirects(["api.github.com"])
        r2 = self.radar._Redirects(["registry.npmjs.org"])
        self.assertEqual(r1.allowed_hosts, ("api.github.com",))
        self.assertEqual(r2.allowed_hosts, ("registry.npmjs.org",))

    def test_cross_host_redirect_strips_authorization_and_cookie(self):
        handler = self.radar._Redirects(["api.github.com", "registry.npmjs.org"])
        req = urllib.request.Request(
            "https://api.github.com/repos/a/b",
            headers={"Authorization": "Bearer gh_secret_tok", "Cookie": "sess=xyz", "Accept": "application/json"},
        )

        # Cross-host redirect to another allowed host strips Authorization and Cookie
        cross = handler.redirect_request(req, None, 302, "Found", {}, "https://registry.npmjs.org/pkg")
        self.assertIsNotNone(cross)
        self.assertIsNone(cross.get_header("Authorization"))
        self.assertIsNone(cross.get_header("Cookie"))
        self.assertFalse(any(k.lower() in ("authorization", "cookie") for k in cross.headers))
        self.assertFalse(any(k.lower() in ("authorization", "cookie") for k in cross.unredirected_hdrs))
        self.assertEqual(cross.get_header("Accept"), "application/json")

        # Same-host redirect keeps Authorization
        same = handler.redirect_request(req, None, 302, "Found", {}, "https://api.github.com/repositories/123")
        self.assertIsNotNone(same)
        self.assertEqual(same.get_header("Authorization"), "Bearer gh_secret_tok")

        # Redirect to disallowed host or downgrade to http fails
        with self.assertRaises(self.radar.Fail):
            handler.redirect_request(req, None, 302, "Found", {}, "https://evil.example.net/steal")
        with self.assertRaises(self.radar.Fail):
            handler.redirect_request(req, None, 302, "Found", {}, "http://api.github.com/repos/a/b")

    def test_http_uses_per_request_redirect_instance(self):
        seen_handlers = []

        class FakeResp(io.BytesIO):
            def __init__(self, data):
                super().__init__(data)
                self.headers = {}

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        class FakeOpener:
            def open(self, req, timeout=None):
                return FakeResp(b'{"ok": true}')

        def fake_build_opener(*handlers):
            seen_handlers.extend(handlers)
            return FakeOpener()

        cfg = {
            "hosts": ["api.github.com", "registry.npmjs.org"],
            "api": {"user_agent": "test-ua", "call_timeout_s": 3, "max_bytes": 10000},
        }
        with unittest.mock.patch.object(urllib.request, "build_opener", side_effect=fake_build_opener):
            data, _ = self.radar.http(cfg, "https://api.github.com/repos/a/b", token="tok123")
        self.assertEqual(data, {"ok": True})
        self.assertEqual(len(seen_handlers), 1)
        self.assertIsInstance(seen_handlers[0], self.radar._Redirects)
        self.assertEqual(seen_handlers[0].allowed_hosts, ("api.github.com", "registry.npmjs.org"))


if __name__ == "__main__":
    unittest.main()
