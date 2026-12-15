"""Offline tests for the release and bootstrap boundaries."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ConfigTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name)
        (self.path / "deploy").mkdir()
        (self.path / "nginx").symlink_to(ROOT / "nginx", target_is_directory=True)

    def render(self, **changes):
        config = dict(DEPLOY_ENV="dev", RELEASE_ID="1", SECRET_REVISION="1",
                      DOMAIN="dev.duckdns.org", AUTH0_ISSUER_URI="https://login.example.org/",
                      AUTH0_CLIENT_ID="app", AUTH0_AUDIENCE="aud", AUTH0_CLAIMS_NAMESPACE="ns")
        for key, name in dict(AUTH="auth-service", UI="printscript-ui",
                              SNIPPET="snippetservice", PRINTSCRIPT="printscript-service").items():
            config[key + "_IMAGE"] = f"ghcr.io/ingsis26-g14/{name}@sha256:" + "a" * 64
        return subprocess.run([sys.executable, ROOT / "deploy/prepare.py"], cwd=self.path,
                              env={**config, **changes}, umask=0o077, capture_output=True)

    def test_readable_public_settings_under_private_umask(self):
        self.assertEqual(self.render().returncode, 0)
        settings = self.path / "deploy/generated/auth-settings.json"
        self.assertEqual(settings.stat().st_mode & 0o777, 0o644)
        self.assertEqual(json.loads(settings.read_text()),
                         dict(domain="login.example.org", clientId="app", audience="aud"))

    def test_invalid_release(self):
        for key, value in dict(DOMAIN="bad;input", AUTH0_ISSUER_URI="http://login.example.org/",
                               DEPLOY_ENV="shared", UI_IMAGE="latest").items():
            with self.subTest(key=key):
                self.assertNotEqual(self.render(**{key: value}).returncode, 0)

    def test_offline_plan(self):
        key = self.path / "test.pub"
        key.write_text("ssh-ed25519 ZHVtbXk=")
        for env in ["dev", "prod"]:
            output = subprocess.check_output([
                sys.executable, ROOT / "deploy/azure/provision.py", env, "--public-key", key,
                "--subscription", "00000000-0000-0000-0000-000000000000", "--location", "eastus",
                "--ssh-ip", "8.8.8.8",
            ], cwd=self.path, env={"PATH": ""}, text=True)
            self.assertIn("rg-snippet-" + env, output)
            self.assertIn("Plan only", output)


if __name__ == "__main__":
    unittest.main()
