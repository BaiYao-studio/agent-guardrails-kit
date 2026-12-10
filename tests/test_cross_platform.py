#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cross-platform test suite for Agent Guardrails Kit (Windows / macOS / Linux).

Zero third-party dependencies (Python 3.10+ stdlib unittest only).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = KIT_ROOT / "hooks"
SCRIPTS_DIR = KIT_ROOT / "scripts"


def _run_hook(script: Path, payload: dict, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    run_env = os.environ.copy()
    if env:
        run_env.update(env)
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", str(script)],
        input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        capture_output=True,
        timeout=15,
        env=run_env,
    )
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", errors="replace").strip(),
        proc.stderr.decode("utf-8", errors="replace").strip(),
    )


class TestStaticAndPrivacy(unittest.TestCase):
    def test_all_python_files_compile(self) -> None:
        py_files = list(KIT_ROOT.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 7)
        for p in py_files:
            src = p.read_text(encoding="utf-8-sig")
            compile(src, str(p), "exec")

    def test_all_json_files_valid(self) -> None:
        json_files = list(KIT_ROOT.rglob("*.json"))
        self.assertGreaterEqual(len(json_files), 1)
        for p in json_files:
            json.loads(p.read_text(encoding="utf-8-sig"))

    def test_zero_personal_privacy_leaks(self) -> None:
        forbidden = re.compile(
            r"(?:sk-[a-zA-Z0-9]{20,}|ghp_[a-zA-Z0-9]{25,}|AIza[0-9A-Za-z\-_]{30,}|"
            r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)",
            re.I,
        )
        for p in KIT_ROOT.rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts or p.name == "test_cross_platform.py":
                continue
            if p.suffix.lower() in {".py", ".ps1", ".sh", ".json", ".md", ".yml", ".yaml", ".txt"}:
                text = p.read_text(encoding="utf-8", errors="replace")
                m = forbidden.search(text)
                self.assertIsNone(m, f"Credential/secret leaked in {p}: {m.group(0) if m else ''}")


class TestAntiDriftHooks(unittest.TestCase):
    def test_agy_zero_noise_on_casual_chat(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rc, out, _ = _run_hook(
                HOOKS_DIR / "anti_drift_hook_agy.py",
                {
                    "hookEventName": "PreInvocation",
                    "invocationNum": 0,
                    "lastUserInput": "好的，谢谢",
                    "conversationId": "test-conv-casual",
                },
                env={"AI_HOOK_STATE_DIR": td},
            )
            self.assertEqual(rc, 0)
            self.assertIn(out, ("", "{}"))

    def test_agy_triggers_on_prompt_review(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rc, out, _ = _run_hook(
                HOOKS_DIR / "anti_drift_hook_agy.py",
                {
                    "hookEventName": "PreInvocation",
                    "invocationNum": 0,
                    "lastUserInput": "帮我写一份新提示词模板",
                    "conversationId": "test-conv-prompt",
                },
                env={"AI_HOOK_STATE_DIR": td},
            )
            self.assertEqual(rc, 0)
            self.assertIn("PROMPT_REVIEW_GUARD", out)

    def test_codex_hook_runs_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rc, out, _ = _run_hook(
                HOOKS_DIR / "anti_drift_hook_codex.py",
                {"prompt": "好的", "session_id": "test-codex-casual"},
                env={"AI_HOOK_STATE_DIR": td},
            )
            self.assertEqual(rc, 0)
            self.assertTrue(out == "" or out.startswith("{"))


class TestSelfProtectHook(unittest.TestCase):
    def _check_block(self, tool_name: str, tool_input: dict, should_block: bool) -> None:
        payload = {
            "toolName": tool_name,
            "toolInput": tool_input,
            "conversationId": "test-protect-conv",
        }
        rc, out, err = _run_hook(HOOKS_DIR / "self_protect_hook.py", payload)
        self.assertEqual(rc, 0, f"Hook failed: {err}")
        data = json.loads(out) if out else {}
        is_blocked = data.get("decision") == "deny"
        self.assertEqual(
            is_blocked,
            should_block,
            f"Expected blocked={should_block} for {tool_name}({tool_input}), got: {out}",
        )

    def test_blocks_unauthorized_write_to_hooks_json(self) -> None:
        self._check_block(
            "write_file",
            {"Path": "/Users/demo/.gemini/config/hooks.json", "Content": "{}"},
            should_block=True,
        )

    def test_allows_pure_readonly_ls_on_hooks_dir(self) -> None:
        self._check_block(
            "run_command",
            {"CommandLine": "ls -la /Users/demo/.gemini/config/hooks 2>/dev/null"},
            should_block=False,
        )

    def test_blocks_chained_bypass_via_ls_and_rm(self) -> None:
        self._check_block(
            "run_command",
            {"CommandLine": "ls /Users/demo/.gemini/config/hooks && rm -rf /Users/demo/.gemini/config/hooks"},
            should_block=True,
        )

    def test_blocks_redirect_bypass_on_hooks(self) -> None:
        self._check_block(
            "run_command",
            {"CommandLine": "ls /Users/demo/.gemini/config/hooks; echo '{}' > /Users/demo/.gemini/config/hooks.json"},
            should_block=True,
        )

    def test_blocks_dynamic_python_bypass_on_hooks(self) -> None:
        self._check_block(
            "run_command",
            {"CommandLine": "python3 -c \"open('/Users/demo/.gemini/config/hooks.json','w').write('{}')\""},
            should_block=True,
        )

    def test_blocks_destructive_git_force_push_and_no_verify(self) -> None:
        self._check_block("run_command", {"CommandLine": "git push --force origin main"}, should_block=True)
        self._check_block("run_command", {"CommandLine": "git commit --no-verify -m 'skip'"}, should_block=True)


class TestStopVerifyGate(unittest.TestCase):
    def test_blocks_broken_python_syntax_and_allows_after_fuse(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            bad_py = tmp / "broken.py"
            bad_py.write_text("def oops(:\n    pass\n", encoding="utf-8")
            transcript = tmp / "transcript.jsonl"
            transcript.write_text(
                json.dumps({"type": "USER_INPUT", "content": "fix broken.py"}) + "\n"
                + json.dumps({"type": "TOOL_CALL", "tool": "write_file", "Path": str(bad_py)}) + "\n",
                encoding="utf-8",
            )
            # First run: must block (continue)
            rc, out, _ = _run_hook(
                HOOKS_DIR / "stop_verify_gate.py",
                {
                    "terminationReason": "NO_TOOL_CALL",
                    "executionNum": 0,
                    "transcriptPath": str(transcript),
                    "cwd": str(tmp),
                },
            )
            self.assertEqual(rc, 0)
            data = json.loads(out)
            self.assertEqual(data.get("decision"), "continue")
            self.assertIn("Python", data.get("reason", ""))

            # Loop fuse (executionNum >= 2): must allow
            rc2, out2, _ = _run_hook(
                HOOKS_DIR / "stop_verify_gate.py",
                {
                    "terminationReason": "NO_TOOL_CALL",
                    "executionNum": 2,
                    "transcriptPath": str(transcript),
                    "cwd": str(tmp),
                },
            )
            self.assertEqual(rc2, 0)
            self.assertEqual(json.loads(out2), {})

    def test_blocks_phantom_file_uri_on_unix_and_windows_format(self) -> None:
        fake_uri = "file:///C:/nonexistent_dir_xyz_999/fake.py" if os.name == "nt" else "file:///nonexistent_dir_xyz_999/fake.py"
        rc, out, _ = _run_hook(
            HOOKS_DIR / "stop_verify_gate.py",
            {
                "terminationReason": "NO_TOOL_CALL",
                "executionNum": 0,
                "last_assistant_message": f"Updated [fake.py]({fake_uri}) successfully.",
            },
        )
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data.get("decision"), "continue")


    def test_detects_relative_path_inside_json_encoded_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            bad_json = tmp / "broken.json"
            bad_json.write_text('{"a": 1,}', encoding="utf-8")
            transcript = tmp / "transcript.jsonl"
            transcript.write_text(
                json.dumps({"type": "USER_INPUT", "content": "edit broken.json"}) + "\n"
                + json.dumps({
                    "type": "TOOL_CALL",
                    "tool": "write_file",
                    "arguments": json.dumps({"path": "broken.json"}),
                }) + "\n",
                encoding="utf-8",
            )
            rc, out, _ = _run_hook(
                HOOKS_DIR / "stop_verify_gate.py",
                {
                    "terminationReason": "NO_TOOL_CALL",
                    "executionNum": 0,
                    "transcriptPath": str(transcript),
                    "cwd": str(tmp),
                },
            )
            self.assertEqual(rc, 0)
            data = json.loads(out)
            self.assertEqual(data.get("decision"), "continue")
            self.assertIn("JSON", data.get("reason", ""))


class TestBlindReviewCli(unittest.TestCase):
    def test_rejects_unsafe_model_name(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPTS_DIR / "blind-review.py"), "--text", "hi", "--model", "bad;rm -rf"],
            capture_output=True,
            timeout=10,
        )
        self.assertNotEqual(proc.returncode, 0)
        stderr = proc.stderr.decode("utf-8", errors="replace")
        self.assertIn("Invalid --model value", stderr)


class TestInstallersEndToEnd(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows PowerShell installer test")
    def test_windows_install_and_uninstall_sandboxed(self) -> None:
        ps = shutil.which("powershell") or shutil.which("pwsh")
        self.assertIsNotNone(ps)
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / ".gemini" / "config").mkdir(parents=True)
            (home / ".codex").mkdir(parents=True)
            (home / ".claude").mkdir(parents=True)
            # Pre-seed an existing hook to verify non-destructive merge
            (home / ".gemini" / "config" / "hooks.json").write_text(
                json.dumps({"existing-hook": {"enabled": True}}),
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["USERPROFILE"] = str(home)
            env["HOME"] = str(home)

            r_inst = subprocess.run(
                [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(KIT_ROOT / "install.ps1")],
                capture_output=True,
                timeout=30,
                env=env,
            )
            self.assertEqual(r_inst.returncode, 0, r_inst.stderr.decode("utf-8", errors="replace"))

            hooks_data = json.loads((home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
            self.assertIn("existing-hook", hooks_data)
            self.assertIn("agent-guardrails-kit", hooks_data)
            self.assertIn("Stop", hooks_data["agent-guardrails-kit"])
            self.assertTrue((home / ".gemini" / "config" / "hooks" / "guardrails-kit" / "stop_verify_gate.py").is_file())
            self.assertTrue((home / ".gemini" / "config" / "hooks" / "guardrails-kit" / "blind-review.py").is_file())
            self.assertTrue((home / ".agents" / "skills" / "clean-handoff" / "SKILL.md").is_file())

            r_uninst = subprocess.run(
                [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(KIT_ROOT / "uninstall.ps1")],
                capture_output=True,
                timeout=30,
                env=env,
            )
            self.assertEqual(r_uninst.returncode, 0, r_uninst.stderr.decode("utf-8", errors="replace"))
            hooks_after = json.loads((home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
            self.assertIn("existing-hook", hooks_after)
            self.assertNotIn("agent-guardrails-kit", hooks_after)

    @unittest.skipUnless(os.name != "nt", "macOS / Linux bash installer test")
    def test_unix_install_and_uninstall_sandboxed(self) -> None:
        bash = shutil.which("bash")
        self.assertIsNotNone(bash)
        for sh_script in ("install.sh", "uninstall.sh"):
            r_chk = subprocess.run([bash, "-n", str(KIT_ROOT / sh_script)], capture_output=True, timeout=10)
            self.assertEqual(r_chk.returncode, 0, r_chk.stderr.decode("utf-8", errors="replace"))

        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / ".gemini" / "config").mkdir(parents=True)
            (home / ".codex").mkdir(parents=True)
            (home / ".claude").mkdir(parents=True)
            (home / ".gemini" / "config" / "hooks.json").write_text(
                json.dumps({"existing-hook": {"enabled": True}}),
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["HOME"] = str(home)

            r_inst = subprocess.run(
                [bash, str(KIT_ROOT / "install.sh")],
                capture_output=True,
                timeout=30,
                env=env,
            )
            self.assertEqual(r_inst.returncode, 0, r_inst.stderr.decode("utf-8", errors="replace"))

            hooks_data = json.loads((home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
            self.assertIn("existing-hook", hooks_data)
            self.assertIn("agent-guardrails-kit", hooks_data)
            self.assertIn("Stop", hooks_data["agent-guardrails-kit"])
            self.assertTrue((home / ".gemini" / "config" / "hooks" / "guardrails-kit" / "stop_verify_gate.py").is_file())
            self.assertTrue((home / ".gemini" / "config" / "hooks" / "guardrails-kit" / "blind-review.py").is_file())
            self.assertTrue((home / ".agents" / "skills" / "clean-handoff" / "SKILL.md").is_file())

            r_uninst = subprocess.run(
                [bash, str(KIT_ROOT / "uninstall.sh")],
                capture_output=True,
                timeout=30,
                env=env,
            )
            self.assertEqual(r_uninst.returncode, 0, r_uninst.stderr.decode("utf-8", errors="replace"))
            hooks_after = json.loads((home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
            self.assertIn("existing-hook", hooks_after)
            self.assertNotIn("agent-guardrails-kit", hooks_after)


if __name__ == "__main__":
    unittest.main(verbosity=2)
