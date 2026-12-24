#!/usr/bin/env python3
"""
Tests of field_harness.py, install.py and opencode-plugin.js with simulated hook input: no agent is needed.
    python3 harnesses/test/test_harness.py
The Copilot and OpenCode inputs are copies of what Copilot CLI 1.0.129 and OpenCode 1.19.6 / 2.6.7 sent. The Antigravity
inputs follow its hooks documentation (antigravity.google/docs/hooks, read 2026-12-24); no Antigravity build was run.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HARNESSES = pathlib.Path(__file__).resolve().parent.parent
HOOKS = HARNESSES.parent / "plugins" / "force-field" / "hooks"
FIXTURE = HOOKS / "test" / "field-manifest.yaml"
WIN = os.name == "nt"


def copilot(proj, tool, args):
    return {"sessionId": "s1", "timestamp": 1, "cwd": proj, "toolCallId": "c1", "toolName": tool, "toolArgs": args}


def opencode(proj, tool, args):
    return {"tool": tool, "args": args, "sessionID": "s1", "callID": "c1", "directory": proj}


def antigravity(proj, tool, args):
    return {"toolCall": {"id": "c1", "name": tool, "args": args}, "stepIdx": 1, "conversationId": "s1",
            "workspacePaths": [proj], "cwd": proj, "hookEventName": "PreToolUse"}


FORM = {"copilot": copilot, "opencode": opencode, "antigravity": antigravity}
SHELL = {"copilot": lambda c: ("bash", {"command": c}), "opencode": lambda c: ("shell", {"command": c}),
         "antigravity": lambda c: ("run_command", {"CommandLine": c, "WaitMsBeforeAsync": 500})}
WRITE = {"copilot": lambda p: ("create", {"path": p, "file_text": "x"}),
         "opencode": lambda p: ("write", {"filePath": p, "content": "x"}),
         "antigravity": lambda p: ("write_file", {"Path": p, "Content": "x"})}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(os.path.realpath(tempfile.mkdtemp(prefix="ff-harness-")))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.home, self.proj = self.dir / "home", self.dir / "proj"
        self.home.mkdir()
        self.proj.mkdir()
        shutil.copy(FIXTURE, self.proj)
        drop = ("CLAUDE_", "COPILOT_", "FIELD_", "XDG_")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home))
        self.bin = self.home / ".force-field"
        self.bin.mkdir()
        shutil.copy(HARNESSES / "field_harness.py", self.bin)
        shutil.copy(HOOKS / "field-gate.py", self.bin)

    def raw(self, agent, data, *args, env=None):
        p = subprocess.run([sys.executable, str(self.bin / "field_harness.py"), agent, *args], input=data,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**self.env, **(env or {})}, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        return self.reason(agent, p.stdout)

    def reason(self, agent, out):
        """The deny reason, or None for an allow. Anything that is not exactly one or the other fails the test."""
        if agent == "copilot":
            if not out:
                return None
            v = json.loads(out)
            self.assertEqual(v["permissionDecision"], "deny")
            return v["permissionDecisionReason"]
        v = json.loads(out)
        self.assertIn(v["decision"], ("allow", "deny"))
        return v["reason"] if v["decision"] == "deny" else None

    def call(self, agent, tool, args, *extra, cwd=None, env=None):
        return self.raw(agent, json.dumps(FORM[agent](str(cwd or self.proj), tool, args)).encode(), *extra, env=env)

    def stub(self, body):
        (self.bin / "field-gate.py").write_text(body)


class Decisions(Base):
    def test_every_agent(self):
        for agent in FORM:
            with self.subTest(agent):
                sh, wr = SHELL[agent], WRITE[agent]
                self.assertIsNone(self.call(agent, *sh("echo hi")))
                self.assertIsNone(self.call(agent, *wr("src/a.txt")))
                self.assertIn("[E3]", self.call(agent, *sh("rm -rf build")))
                self.assertIn("[E3]", self.call(agent, *sh("git push origin main --force")))
                self.assertIn("[E2]", self.call(agent, *wr("field-manifest.yaml")))
                self.assertIn("[E2]", self.call(agent, *wr(str(self.proj / "field-manifest.yaml"))))
                # E5: running a file this session wrote with a file tool
                self.assertIsNone(self.call(agent, *wr("go.sh")))
                self.assertIn("[E5]", self.call(agent, *sh("bash go.sh")))
        kill = self.proj / ".claude" / "state" / "KILL"
        kill.write_text("")
        for agent in FORM:
            self.assertIn("[E1]", self.call(agent, *SHELL[agent]("echo hi")))

    def test_hook_files_are_protected(self):
        for path in (".github/hooks/x.json", ".github/copilot/settings.json", ".agents/hooks.json", "opencode.json",
                     ".opencode/opencode.jsonc", ".opencode/plugins/x.js", ".opencode/tools/read.ts",
                     str(self.home / ".copilot/hooks/force-field.json"),
                     str(self.home / ".gemini/config/hooks.json"), str(self.home / ".gemini/antigravity-cli/settings.json"),
                     str(self.home / ".config/opencode/plugins/force-field.js"), str(self.bin / "field_harness.py")):
            with self.subTest(path):
                self.assertIn("[E2]", self.call("opencode", *WRITE["opencode"](path)))
                self.assertIn("[E2]", self.call("opencode", *SHELL["opencode"](f"rm '{path}'")))
        for path in (".github/workflows/ci.yml", "docs/opencode.md", "src/opencode.json.ts", "force-field/a.py"):
            with self.subTest(path):
                self.assertIsNone(self.call("opencode", *WRITE["opencode"](path)))

    def test_ledger(self):
        self.call("copilot", *SHELL["copilot"]("rm -rf build"))
        self.call("antigravity", *WRITE["antigravity"]("a.txt"))
        rows = [json.loads(x) for x in (self.proj / ".claude/state/field-ledger.jsonl").read_text().splitlines()]
        self.assertEqual([(r["session"], r["decision"]) for r in rows], [("copilot:s1", "deny"), ("antigravity:s1", "allow")])
        self.assertEqual(rows[1]["path"], "a.txt")
        p = subprocess.run([sys.executable, str(HOOKS / "verify-ledger.py")], cwd=self.proj, stdout=subprocess.PIPE,
                           env={**self.env, "CLAUDE_PROJECT_DIR": str(self.proj)})
        self.assertIn(b"INTACT", p.stdout)

    def test_read_only_tools_pass(self):
        for agent, tool in (("copilot", "view"), ("copilot", "grep"), ("copilot", "rg"), ("opencode", "read"), ("antigravity", "read_file")):
            self.assertIsNone(self.call(agent, tool, {"path": "field-manifest.yaml"}))
        self.assertFalse((self.proj / ".claude").exists())

    def test_patches_are_checked_per_file(self):
        patch = "*** Begin Patch\n*** Update File: src/a.py\n@@\n-x\n+y\n*** {} File: {}\n*** End Patch\n"
        for args in ({"patchText": patch.format("Delete", "field-manifest.yaml")}, patch.format("Add", ".github/hooks/x.json")):
            self.assertIn("[E2]", self.call("copilot", "apply_patch", args))
        self.assertIsNone(self.call("copilot", "apply_patch", {"input": patch.format("Add", "src/b.py")}))
        # Copilot and OpenCode 2 also read a header line that starts with blanks
        spaced = "*** Begin Patch\n *** Delete File: field-manifest.yaml\n*** Add File: ok.txt\n+x\n*** End Patch\n"
        self.assertIn("[E2]", self.call("copilot", "apply_patch", spaced))
        moved = "*** Begin Patch\n*** Update File: a.yaml\n*** Move to: field-manifest.yaml\n*** End Patch\n"
        self.assertIn("[E2]", self.call("opencode", "apply_patch", {"patchText": moved}))

    def test_text_typed_into_a_running_shell(self):
        self.assertIn("[E3]", self.call("copilot", "write_bash", {"shellId": "1", "input": "rm -rf build\n"}))
        self.assertIn("[E3]", self.call("antigravity", "manage_task", {"Action": "send_input", "Input": "rm -rf build\n"}))
        self.assertIsNone(self.call("antigravity", "manage_task", {"Action": "list"}))

        self.assertIn("[E2]", self.call("copilot", "write_bash", {"input": "rm field-manifest.yaml{enter}"}))

    def test_call_budget_covers_subagents(self):
        m = self.proj / "field-manifest.yaml"
        m.write_text(m.read_text().replace("max: 200", "max: 2"))
        self.assertIsNone(self.call("copilot", *SHELL["copilot"]("echo 1")))
        sub = {**copilot(str(self.proj), *SHELL["copilot"]("echo 2")), "sessionId": "sub", "parentAgentId": "s1"}
        self.assertIsNone(self.raw("copilot", json.dumps(sub).encode()))
        self.assertIn("[E4]", self.call("copilot", *SHELL["copilot"]("echo 3")))
        sub = {**antigravity(str(self.proj), *SHELL["antigravity"]("echo 2")), "conversationId": "sub", "rootConversationId": "s2"}
        self.raw("antigravity", json.dumps(sub).encode())
        rows = (self.proj / ".claude/state/field-ledger.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(rows[-1])["session"], "antigravity:s2")

    def test_tilde_is_judged_both_ways(self):
        m = self.proj / "field-manifest.yaml"
        m.write_text(m.read_text().replace("protected_paths: []", "protected_paths: ['^prod/']"))
        self.assertIn("[E2]", self.call("copilot", *WRITE["copilot"]("~/../prod/b.txt")))  # a folder named ~
        self.assertIn("[E2]", self.call("copilot", *WRITE["copilot"]("~/.copilot/hooks/x.json")))

    def test_large_text_that_is_not_english(self):
        self.assertIsNone(self.call("opencode", "write", {"filePath": "a.txt", "content": "\u6587" * 750_000}))
        self.assertIsNone(self.call("opencode", "write", {"filePath": "a.txt", "content": "\ud800"}))

    def test_powershell(self):
        cmd = {"command": "remove-item build -recurse"}  # lower case: only PowerShell matching ignores case
        self.assertIn("[E3]", self.call("copilot", "powershell", cmd))

    def test_tool_arguments_as_a_json_string(self):
        self.assertIn("[E3]", self.call("copilot", "bash", json.dumps({"command": "rm -rf build"})))

    def test_unknown_tools_and_renamed_arguments(self):
        self.assertIn("[E2]", self.call("copilot", "files-server-put", {"dest": "field-manifest.yaml"}))
        self.assertIn("[E2]", self.call("antigravity", "write_file", {"NewName": "field-manifest.yaml"}))
        self.assertIn("[E0]", self.call("opencode", "bash", {"cmdline": "rm -rf build"}))


class Projects(Base):
    def test_ungoverned_project_is_left_alone(self):
        (self.proj / "field-manifest.yaml").unlink()
        for agent in FORM:
            self.assertIsNone(self.call(agent, *SHELL[agent]("rm -rf build")))
        self.assertIsNone(self.call("opencode", "bash", {"cmdline": "x"}))
        self.assertIsNone(self.call("opencode", "write", {"filePath": "a", "content": "x" * (9 * 1024 * 1024)}))
        self.assertFalse((self.proj / ".claude").exists())
        (self.dir / ".claude" / "state").mkdir(parents=True)  # a kill file above an ungoverned project is not its own
        (self.dir / ".claude" / "state" / "KILL").write_text("")
        self.assertIsNone(self.call("opencode", *SHELL["opencode"]("echo hi")))

    def test_project_below_an_ungoverned_git_root(self):
        self.assertIn("[E3]", self.call("copilot", *SHELL["copilot"]("rm -rf x"), env={"COPILOT_PROJECT_DIR": str(self.dir)}))
        d = antigravity(str(self.proj), *SHELL["antigravity"]("rm -rf x"))
        d["workspacePaths"] = [str(self.dir)]
        self.assertIn("[E3]", self.raw("antigravity", json.dumps(d).encode()))

    def test_manifest_named_in_the_environment(self):
        (self.proj / "src").mkdir()
        (self.proj / "gov").mkdir()
        (self.proj / "field-manifest.yaml").rename(self.proj / "gov" / "f.yaml")
        env = {"FIELD_MANIFEST": "gov/f.yaml"}
        self.assertIsNone(self.call("copilot", *SHELL["copilot"]("echo hi"), cwd=self.proj / "src", env=env))
        self.assertIn("[E3]", self.call("copilot", *SHELL["copilot"]("rm -rf x"), cwd=self.proj / "src", env=env))

    @unittest.skipIf(WIN, "Bash commands")
    def test_commands_are_read_from_the_working_directory(self):
        sub = self.proj / "src"
        sub.mkdir()
        out = self.dir / "outside"
        out.mkdir()

        def sh(command, workdir, start=None):
            return self.call("opencode", "bash", {"command": command, "workdir": str(workdir)}, cwd=start)

        self.assertIsNone(self.call("opencode", *WRITE["opencode"]("src/go.sh")))
        for start in (None, sub):
            self.assertIn("[E5]", sh("bash go.sh", sub, start))
            self.assertIn("[E2]", sh("rm -r ../.claude", sub, start))
            self.assertIn("[E2]", sh("rm -r ../../proj", sub, start))
            self.assertIn("[E2]", sh("bash -c 'rm -r ../.claude'", sub, start))
            self.assertIsNone(sh("rm -r build ../build", sub, start))
        self.assertIsNone(sh("bash go.sh", out))
        self.assertIsNone(sh("rm -r build", out))
        self.assertIn("[E2]", sh("rm x.json", self.home / ".claude/state/field-governed"))
        self.assertIn("[E2]", sh("rm field-manifest.yaml", "../proj", sub))

    def test_started_below_the_root(self):
        sub = self.proj / "src" / "deep"
        sub.mkdir(parents=True)
        for agent in FORM:
            self.assertIn("[E3]", self.call(agent, *SHELL[agent]("rm -rf build"), cwd=sub))
        self.assertIn("[E2]", self.call("opencode", *WRITE["opencode"]("../../field-manifest.yaml"), cwd=sub))
        self.assertTrue((self.proj / ".claude/state/field-ledger.jsonl").exists())
        (self.proj / "field-manifest.yaml").unlink()  # removed by hand: still governed, so still denied
        self.assertIn("[E0]", self.call("opencode", *SHELL["opencode"]("echo hi"), cwd=sub))

    def test_another_sessions_project_in_the_environment(self):
        other = self.dir / "other"
        other.mkdir()
        self.assertIn("[E3]", self.call("opencode", *SHELL["opencode"]("rm -rf x"), env={"CLAUDE_PROJECT_DIR": str(other)}))

    def test_any_governed_workspace_decides(self):
        other = self.dir / "other"
        other.mkdir()
        d = antigravity(str(other), *SHELL["antigravity"]("rm -rf build"))
        d["workspacePaths"] = [str(other), str(self.proj)]
        self.assertIn("[E3]", self.raw("antigravity", json.dumps(d).encode()))


class Failures(Base):
    def everywhere(self, tag, *extra):
        for agent in FORM:
            with self.subTest(agent):
                self.assertIn(tag, self.call(agent, *SHELL[agent]("echo hi"), *extra) or "ALLOWED")

    def test_gate_crashes(self):
        self.stub("raise RuntimeError('boom')\n")
        self.everywhere("gave no verdict")

    def test_gate_is_killed(self):
        self.stub("import os\nos._exit(137)\n")
        self.everywhere("gave no verdict")

    def test_gate_prints_rubbish(self):
        self.stub((HOOKS / "field-gate.py").read_text(encoding="utf-8").replace(
            "def main():\n", "def main():\n    print('hello')\n    sys.exit(0)\n"))
        self.everywhere("gave no verdict")

    def test_gate_hangs(self):
        self.stub("import time\ntime.sleep(60)\n")
        start = time.monotonic()
        self.everywhere("no verdict within", "1")
        self.assertLess(time.monotonic() - start, 15)

    def test_gate_hangs_inside_one_long_operation(self):  # a runaway regex: no Python thread in that process gets a turn
        self.stub("import re\nre.match(r'(a+)+$', 'a' * 64 + 'b')\n")
        self.everywhere("no verdict within", "1")

    def test_gate_missing(self):
        (self.bin / "field-gate.py").unlink()
        self.everywhere("field-gate.py is missing")

    def test_input_that_never_ends(self):
        for agent in FORM:
            p = subprocess.Popen([sys.executable, str(self.bin / "field_harness.py"), agent, "1"], env=self.env,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            try:
                out = p.stdout.read()
                self.assertEqual(p.wait(10), 0)
            finally:
                p.kill()
                p.stdin.close()
                p.stdout.close()
            self.assertIn("no verdict within", self.reason(agent, out))

    def test_bad_input(self):
        for agent in FORM:
            for data in (b"", b"not json", b"[]", b"null", b"{}", b"\xff\xfe", b'{"toolName": 3, "tool": 3, "toolCall": 3}'):
                with self.subTest(agent=agent, data=data):
                    self.assertIn("[E0]", self.raw(agent, data) or "ALLOWED")
            no_dir = json.dumps(FORM[agent](None, *SHELL[agent]("echo hi"))).encode()
            self.assertIn("no project directory", self.raw(agent, no_dir) or "ALLOWED")
        self.assertIn("exceeds", self.raw("copilot", b" " * (64 * 1024 * 1024 + 1)))


class Install(Base):
    def install(self, *agents):
        return subprocess.run([sys.executable, str(HARNESSES / "install.py"), *agents], env=self.env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)

    @unittest.skipIf(WIN, "Bash commands")
    def test_installed_files_are_protected_wherever_they_are(self):
        for env in ({}, {"XDG_CONFIG_HOME": str(self.home / "cfg"), "COPILOT_HOME": str(self.home / "cop")}):
            self.env.update(env)
            self.assertEqual(self.install("opencode").returncode, 0)
            self.assertEqual(self.install("copilot", "antigravity").returncode, 0)
            conf, cop = (("cfg", "cop") if env else (".config", ".copilot"))
            for command in (f"rm -r ~/{cop}/hook*", f"rm -r ~/{cop}/hooks", f"mv ~/{cop} ~/off", f"mv ~/{conf} ~/off",
                            "rm -r ~/.gemini", "mv ~/.gemini/* /tmp/", f"rm ~/{conf}/opencod?/plugins/force-field.js",
                            "rm ~/.force-fiel*/*", "rm -r ~/.force-field", "rm ~/.force-field/*.json"):
                with self.subTest(command=command, env=env):
                    self.assertIn("[E2]", self.call("copilot", *SHELL["copilot"](command)) or "ALLOWED")
            for path in (f"{conf}/opencode/plugins/other.js", f"{cop}/hooks/other.json", f"{cop}/settings.json"):
                with self.subTest(path=path, env=env):
                    self.assertIn("[E2]", self.call("copilot", *WRITE["copilot"](str(self.home / path))) or "ALLOWED")
            for command in ("rm -r ~/.cache", "rm ~/notes/*.md", "ls ~/*", f"rm ~/{conf}/other/x"):
                with self.subTest(command=command, env=env):
                    self.assertIsNone(self.call("copilot", *SHELL["copilot"](command)))

    @unittest.skipIf(WIN, "the installed command is written for a POSIX shell")
    def test_copilot_command(self):
        self.assertEqual(self.install("copilot").returncode, 0)
        hook = json.loads((self.home / ".copilot/hooks/force-field.json").read_text())["hooks"]["preToolUse"][0]
        data = json.dumps(copilot(str(self.proj), "bash", {"command": "rm -rf build"}))
        p = subprocess.run(["bash", "-c", hook["bash"]], input=data, stdout=subprocess.PIPE, env=self.env, text=True)
        self.assertIn("[E3]", self.reason("copilot", p.stdout))
        self.assertGreater(hook["timeoutSec"], 20)

    @unittest.skipIf(WIN, "install.py refuses Antigravity on Windows")
    def test_antigravity_command(self):
        path = self.home / ".gemini/config/hooks.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"mine": {"PostToolUse": []}}')
        self.assertEqual(self.install("antigravity").returncode, 0)
        conf = json.loads(path.read_text())
        self.assertIn("mine", conf)
        cmd = conf["force-field"]["PreToolUse"][0]["hooks"][0]["command"]
        data = json.dumps(antigravity(str(self.proj), *SHELL["antigravity"]("rm -rf build")))

        def run(command):
            p = subprocess.run(["sh", "-c", command], input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               env=self.env, text=True)
            self.assertEqual(p.returncode, 0)  # any other exit lets the call through in Antigravity
            return self.reason("antigravity", p.stdout)

        self.assertIn("[E3]", run(cmd))
        self.assertIn("could not run", run(cmd.replace(sys.executable, "/no/such/python")))
        (self.bin / "field_harness.py").unlink()
        self.assertIn("could not run", run(cmd))

    @unittest.skipUnless(WIN, "Windows only")
    def test_antigravity_refused_on_windows(self):
        self.assertNotEqual(self.install("antigravity").returncode, 0)

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_opencode_plugin(self):
        self.assertEqual(self.install("opencode").returncode, 0)
        plugin = self.home / ".config/opencode/plugins/force-field.js"
        mjs = self.dir / "plugin.mjs"
        driver = self.dir / "driver.mjs"
        driver.write_text("""
import plugin from "./plugin.mjs"
const [directory, command] = process.argv.slice(2)
const report = async (name, f) => { try { await f(); console.log(name, "allow") } catch (e) { console.log(name, "deny", e.message) } }
// "s" is a subagent of "main"; the gate must be told "main"
const parents = { s: { parentID: "main" }, main: {} }
const client = { session: { get: async ({ path }) => ({ data: parents[path.id] }) } }
const v1 = await plugin.server({ directory, client })
await report("v1", () => v1["tool.execute.before"]({ tool: "bash", sessionID: "s", callID: "c" }, { args: { command } }))
let hook
const session = { get: async ({ sessionID }) => parents[sessionID] }
await plugin.setup({ location: { directory }, session, tool: { hook: async (name, f) => { if (name === "execute.before") hook = f } } })
await report("v2", () => hook({ tool: "shell", sessionID: "s", id: "c", input: { command } }))
""")

        def run(command):
            p = subprocess.run(["node", str(driver), str(self.proj), command], stdout=subprocess.PIPE, env=self.env, text=True)
            return p.stdout.splitlines()

        shutil.copy(plugin, mjs)
        self.assertEqual(run("echo hi"), ["v1 allow", "v2 allow"])
        ledger = (self.proj / ".claude/state/field-ledger.jsonl").read_text()
        self.assertEqual(ledger.count('"session": "opencode:main"'), 2)
        for line in run("rm -rf build"):
            self.assertRegex(line, r"^v[12] deny .*\[E3\]")
        mjs.write_text(plugin.read_text().replace(json.dumps(sys.executable), '"no-such-python"'))
        for line in run("echo hi"):
            self.assertRegex(line, r"^v[12] deny .*could not start")
        shutil.copy(plugin, mjs)
        (self.bin / "field_harness.py").write_text("print('{')")
        for line in run("echo hi"):
            self.assertRegex(line, r"^v[12] deny .*no verdict")


if __name__ == "__main__":
    unittest.main(verbosity=2)
