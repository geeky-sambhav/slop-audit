#!/usr/bin/env python3
"""Tests for multi-provider plugin manifests, SKILL.md spec compliance, and install.sh."""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "slop-audit"
INSTALL_SH = REPO_ROOT / "install.sh"


class ManifestAndInstallerTest(unittest.TestCase):
    def test_all_plugin_manifests_valid_and_consistent(self) -> None:
        root_plugin = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        agy_plugin = json.loads((REPO_ROOT / ".antigravity-plugin" / "plugin.json").read_text(encoding="utf-8"))
        claude_plugin = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        claude_market = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        cursor_plugin = json.loads((REPO_ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))

        # Consistent naming & versioning across all plugin manifests
        for manifest in (root_plugin, agy_plugin, claude_plugin, cursor_plugin):
            self.assertEqual(manifest["name"], "slop-audit")
            self.assertEqual(manifest["version"], "1.0.0")
            self.assertTrue(manifest["description"])

        # Open Agent Plugins schema
        self.assertEqual(root_plugin["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")

        # Strict Antigravity plugin.json allowed properties check
        agy_allowed = {
            "$schema", "name", "displayName", "description", "version", "disabled",
            "logo", "suggestedPrompts", "skills", "author", "homepage", "repository",
            "license", "keywords", "extensions",
        }
        self.assertEqual(set(agy_plugin.keys()) - agy_allowed, set())
        self.assertEqual(agy_plugin["$schema"], "https://antigravity.google/schemas/v1/plugin.json")
        self.assertLessEqual(len(agy_plugin["suggestedPrompts"]), 3)
        self.assertTrue(agy_plugin["homepage"].startswith("https://"))
        self.assertTrue(agy_plugin["repository"].startswith("https://"))

        # Claude Code marketplace entry matches plugin.json name and points to ./
        self.assertTrue(claude_market["name"])
        self.assertIn("name", claude_market["owner"])
        self.assertEqual(len(claude_market["plugins"]), 1)
        entry = claude_market["plugins"][0]
        self.assertEqual(entry["name"], claude_plugin["name"])
        self.assertEqual(entry["source"], "./")

    def test_skill_md_frontmatter_and_references(self) -> None:
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 500)

        m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
        self.assertIsNotNone(m)
        assert m is not None
        fm_raw, body = m.group(1), m.group(2)

        self.assertIn("name: slop-audit", fm_raw)
        self.assertIn("license: MIT", fm_raw)

        refs = set(re.findall(r"(?:references|scripts)/[a-zA-Z0-9._-]+", body))
        self.assertGreaterEqual(len(refs), 8)
        for ref in refs:
            self.assertTrue((SKILL_DIR / ref).is_file(), f"Missing bundled file: {ref}")

    def test_install_sh_posix_syntax(self) -> None:
        res = subprocess.run(["sh", "-n", str(INSTALL_SH)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)

    def _run_install(self, args: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        run_env = os.environ.copy()
        if env:
            run_env.update(env)
        return subprocess.run(
            ["sh", str(INSTALL_SH), "--source", str(REPO_ROOT), *args],
            cwd=str(cwd),
            env=run_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def _assert_skill_installed(self, dest: Path) -> None:
        self.assertTrue((dest / "SKILL.md").is_file(), f"Missing SKILL.md in {dest}")
        self.assertTrue((dest / "references" / "catalog-taxonomy.md").is_file())
        self.assertTrue((dest / "references" / "schemas.md").is_file())
        self.assertTrue((dest / "references" / "subagent-briefs.md").is_file())
        script = dest / "scripts" / "init_audit.py"
        self.assertTrue(script.is_file())
        self.assertTrue(bool(script.stat().st_mode & stat.S_IXUSR), "Script should be executable")

    def test_install_sh_project_auto_default_and_detected_agents(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            empty_ws = Path(td) / "empty-ws"
            empty_ws.mkdir()
            res = self._run_install(["--project", "--agent", "auto"], cwd=empty_ws)
            self.assertEqual(res.returncode, 0, res.stderr)
            self._assert_skill_installed(empty_ws / ".agents" / "skills" / "slop-audit")

            multi_ws = Path(td) / "multi-ws"
            (multi_ws / ".claude").mkdir(parents=True)
            (multi_ws / ".cursor").mkdir(parents=True)
            res2 = self._run_install(["--project", "--agent", "auto"], cwd=multi_ws)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self._assert_skill_installed(multi_ws / ".claude" / "skills" / "slop-audit")
            self._assert_skill_installed(multi_ws / ".cursor" / "skills" / "slop-audit")
            self.assertFalse((multi_ws / ".agents").exists())

    def test_install_sh_global_auto_and_custom_dest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fake_home = base / "home"
            (fake_home / ".gemini" / "config").mkdir(parents=True)
            (fake_home / ".codex").mkdir(parents=True)

            res = self._run_install(
                ["--global", "--agent", "auto"],
                cwd=base,
                env={"HOME": str(fake_home), "CODEX_HOME": str(fake_home / ".codex")},
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self._assert_skill_installed(fake_home / ".gemini" / "config" / "skills" / "slop-audit")
            self._assert_skill_installed(fake_home / ".codex" / "skills" / "slop-audit")

            # Custom dest with trailing slash ending in skill name + idempotent reinstall
            custom = base / "custom-skills" / "slop-audit"
            res2 = self._run_install(["--dest", str(custom) + "/"], cwd=base)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self._assert_skill_installed(custom)
            self.assertFalse((custom / "slop-audit").exists())

            # Reinstall should cleanly overwrite without error
            res3 = self._run_install(["--dest", str(base / "custom-skills")], cwd=base)
            self.assertEqual(res3.returncode, 0, res3.stderr)
            self._assert_skill_installed(custom)


if __name__ == "__main__":
    unittest.main()
