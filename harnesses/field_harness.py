#!/usr/bin/env python3
"""
FIELD Enforcement Gate for coding agents other than Claude Code: OpenCode, GitHub Copilot CLI, Antigravity CLI.

    field_harness.py <opencode|copilot|antigravity> [deadline seconds]

An agent's pre-tool hook runs this with the tool call as JSON on stdin. The call is rewritten into the Claude Code
form, plugins/force-field/hooks/field-gate.py (unchanged, the one place decisions are made) judges it in a child
process, and the verdict is printed in the form the agent reads. Projects without a field-manifest.yaml are left alone.

Why it always answers: Claude Code can be told to block when a hook fails (onFailure: "block"). These agents cannot.
Copilot lets a call through when a hook times out; Antigravity does so on any hook failure. So every failure this file
can see (a crashed, killed or hung gate, unreadable input, input that never ends) becomes a printed deny and exit 0,
within DEADLINE_S, which is shorter than the hook timeout install.py sets. What it cannot answer for is a process that
never starts; harnesses/README.md says what each agent does then.
"""
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import threading

DEADLINE_S = 20.0  # the hook timeout install.py writes is 30 s
MAX_INPUT_BYTES = 64 * 1024 * 1024  # the gate has its own, lower limit; this one only bounds the reading
HERE = pathlib.Path(__file__).resolve().parent
AGENTS = ("opencode", "copilot", "antigravity")

# Tool names -> the names field-gate.py knows. A tool that is not listed is passed under its own name, and the gate then
# checks every string in its input (E1, E2, E4 and the ledger, as for an MCP tool in Claude Code).
READ_ONLY = {"read": "Read", "view": "Read", "read_file": "Read", "view_file": "Read", "glob": "Glob", "grep": "Grep",
             "rg": "Grep", "list": "LS", "todowrite": "TodoWrite"}
FILE_WRITE = {"write": "Write", "create": "Write", "write_file": "Write", "write_to_file": "Write",
              "edit": "Edit", "edit_file": "Edit", "str_replace_editor": "Edit", "replace_file_content": "Edit",
              "multi_replace_file_content": "Edit", "multiedit": "MultiEdit"}
PATCH = {"apply_patch", "patch"}
# Unknown shell on Windows: the gate's PowerShell reading is the stricter one, and it reads cmd and sh lines too.
NATIVE_SHELL = "PowerShell" if os.name == "nt" else "Bash"
SHELL = {"bash": "Bash" if os.name != "nt" else NATIVE_SHELL, "powershell": "PowerShell", "shell": NATIVE_SHELL,
         "run_command": NATIVE_SHELL,
         "write_bash": "Bash", "write_powershell": "PowerShell"}  # text typed into a shell that is already running
COMMAND_KEYS = ("command", "CommandLine", "input", "Input")
CWD_KEYS = ("workdir", "Cwd", "cwd")
PATH_KEYS = ("filePath", "file_path", "path", "Path", "TargetFile", "AbsolutePath", "notebook_path")
# Leading blanks: Copilot and OpenCode 2 trim a header line before they read it.
PATCH_FILE = re.compile(r"^\s*\*\*\*\s*(?:(?:Add|Update|Delete) File|Move to):[ \t]*(.+?)[ \t\r]*$", re.M)

# The files that switch these hooks on or off, protected like .claude/settings.json is (rule E2). Matched anywhere in a
# shell command, so reading them through the shell is denied too; the agents' own read and search tools still can.
HOOK_CONFIG = [r"\.github/hooks(?:/|$)", r"\.github/copilot/settings", r"\.copilot/(?:hooks|settings|config|permissions)",
               r"\.agents/hooks", r"\.gemini/(?:config|antigravity-cli|settings)",
               r"\.opencode/(?:plugins?|tools?)(?:/|$)", r"(?:^|[/\s'\"=>])opencode\.jsonc?(?![\w-]|\.[\w-])",
               r"\.config/opencode(?:/|$)", r"\.force-field(?:/|$)"]

_child = None
_answered = threading.Lock()


class Refuse(Exception):
    """The call cannot be judged, so it is denied (in a governed project, when the project is known)."""


def answer(agent, reason=None):
    """Print the verdict (deny when `reason` is given) and end the process with exit 0, once."""
    if not _answered.acquire(blocking=False):
        threading.Event().wait()  # the other thread is printing; it ends the process
    if agent == "copilot":  # nothing on stdout = no opinion: Copilot's own permission prompts still apply
        out = {"permissionDecision": "deny", "permissionDecisionReason": reason} if reason else None
    else:
        out = {"decision": "deny", "reason": reason} if reason else {"decision": "allow"}
    try:
        if out is not None:
            sys.stdout.write(json.dumps(out))
            sys.stdout.flush()
    except Exception:
        os._exit(2)  # nothing delivered: a failed hook is a deny in Copilot and in the OpenCode plugin
    os._exit(0)


def on_deadline(agent, seconds):
    child = _child
    if child is not None:
        try:
            child.kill()
        except OSError:
            pass
    answer(agent, f"Force-Field [E0]: no verdict within {seconds:g} s; denied, fail-closed")


def obj(value):
    """Tool arguments as a dict. Copilot types them as unknown: an object, a JSON string, or plain text."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {"input": value}
    if value is None:
        return {}
    return value if isinstance(value, dict) else {"input": value}


def read_event(agent, raw):
    """(tool, args, session, call id, project directories, working directory) from one agent's hook input. A subagent has
    a session of its own; the main session is used where the agent names it, so that E4 and E5 cover both together."""
    d = json.loads(raw)
    if not isinstance(d, dict):
        raise Refuse("the hook input is not a JSON object")
    if agent == "antigravity":
        call = d.get("toolCall")
        if not isinstance(call, dict):
            raise Refuse("the hook input has no toolCall")
        tool, args, cid, cwd = call.get("name"), call.get("args"), call.get("id"), d.get("cwd")
        sid = d.get("rootConversationId") or d.get("conversationId")
        spaces = d.get("workspacePaths")
        starts = [*(spaces if isinstance(spaces, list) else []), cwd]
    elif agent == "copilot":
        tool, args, cid, cwd = d.get("toolName"), d.get("toolArgs"), d.get("toolCallId"), d.get("cwd")
        sid = d.get("parentAgentId") or d.get("sessionId")
        starts = [cwd]  # not COPILOT_PROJECT_DIR: that is the git root, and the project may lie below it
    else:
        tool, args, sid, cid = d.get("tool"), d.get("args"), d.get("sessionID"), d.get("callID")
        cwd = d.get("directory")
        starts = [cwd]
    if not isinstance(tool, str) or not tool:
        raise Refuse("the hook input names no tool")
    starts = [s for s in starts if isinstance(s, str) and os.path.isabs(s)]
    if not starts:
        raise Refuse("the hook input names no project directory")
    cwd = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else starts[0]
    return tool, obj(args), sid, cid, list(dict.fromkeys(starts)), cwd


def under(base, path):
    return path if os.path.isabs(path) else os.path.join(base, path)


def claude_calls(tool, args, cwd):
    """The call as [(tool_name, tool_input, cwd)] for field-gate.py: one entry, or one per file for a patch."""
    name = tool.lower()
    if name in READ_ONLY:
        return []
    if name in SHELL or (name == "manage_task" and isinstance(args.get("Input"), str)):
        text = [args[k] for k in COMMAND_KEYS if isinstance(args.get(k), str)]
        if not text:  # a renamed argument must not turn the shell rules off
            raise Refuse(f"no command text found in the arguments of '{tool}'")
        command = "\n".join(text)
        if name.startswith("write_"):
            command = re.sub(r"\{[a-z]+\}", "\n", command)  # {enter} and other key names
        where = next((under(cwd, os.path.expanduser(args[k])) for k in CWD_KEYS if isinstance(args.get(k), str)), cwd)
        return [(SHELL.get(name, NATIVE_SHELL), {"command": command}, where)]
    paths, kind = [], FILE_WRITE.get(name)
    if kind:
        paths = [args[k] for k in PATH_KEYS if isinstance(args.get(k), str) and args[k]]
    elif name in PATCH:
        kind = "Edit"
        paths = [p for v in args.values() if isinstance(v, str) for p in PATCH_FILE.findall(v)]
    if paths:
        full = [under(cwd, p) for p in paths]
        full += [p for p in paths if p.startswith("~")]  # some agents expand ~, others make a folder of that name
        return [(kind, {**args, "file_path": p}, cwd) for p in dict.fromkeys(full)]
    return [(tool, args, cwd)]  # not in the gate's own lists, so every string in it is checked


def gate_file():
    for p in (HERE / "field-gate.py", HERE.parent / "plugins" / "force-field" / "hooks" / "field-gate.py"):
        if p.is_file():
            return p
    raise Refuse("field-gate.py is missing beside field_harness.py; run harnesses/install.py again")


def ask_gate(request):
    """Deny reason, or None to allow. The gate runs in a child so that a hang in it can be ended from outside."""
    global _child
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}  # may be another session's project
    _child = subprocess.Popen([sys.executable, str(HERE / "field_harness.py"), "--gate", str(gate_file())],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    out, _err = _child.communicate(to_json(request))
    if _child.returncode == 0 and not out.strip():
        return None
    try:
        verdict = json.loads(out)["hookSpecificOutput"]
        return f"Force-Field {verdict['permissionDecisionReason']}"
    except (ValueError, KeyError, TypeError):
        return f"Force-Field [E0]: the gate gave no verdict (exit {_child.returncode}); denied, fail-closed"


def to_json(value):
    """UTF-8, not \\u escapes: those would push non-English text over the gate's size limit early."""
    return json.dumps(value, ensure_ascii=False).encode("utf-8", "surrogatepass")


def find_root(gate, start):
    """The agent may have been started below the project's root: the nearest directory upwards that has a manifest, or
    had one when the gate last ran, is the project."""
    start = pathlib.Path(os.path.realpath(start))
    return next((d for d in (start, *start.parents)
                 if gate.manifest_path(d).exists() or gate.present(gate._governed_marker(d))), start)


def protect_hooks(gate):
    """Add the files that switch these hooks on or off to what E2 protects: by name (HOOK_CONFIG), and where install.py
    put them, against rm / mv of a folder above them and shell globs too."""
    gate.BUILTIN_PROTECTED = gate.BUILTIN_PROTECTED + HOOK_CONFIG
    record = HERE / "installed.json"
    if not record.exists():
        return
    paths = [str(HERE), *json.loads(record.read_text(encoding="utf-8"))]
    top = {pathlib.Path.home(), *pathlib.Path.home().parents}
    wipe, glob_hit = gate.dir_wipe_target, gate.glob_hit

    def absolute(root, items):
        return [(gate._abs_norm(p, root)[0], "an agent's hook files") for p in items]

    every = {str(d) for p in paths for d in (pathlib.Path(p), *pathlib.Path(p).parents) if d not in top}
    every |= {str(f) for p in paths if os.path.isdir(p) for f in pathlib.Path(p).iterdir()}
    root = pathlib.Path(paths[0]).anchor
    gate.BUILTIN_PROTECTED = gate.BUILTIN_PROTECTED + [re.escape(a) + r"(?:/|$)" for a, _ in absolute(root, paths)]
    gate.dir_wipe_target = lambda cmd, root, guard=(), depth=0: wipe(cmd, root, [*guard, *absolute(root, paths)], depth)
    gate.glob_hit = lambda tok, names, root: glob_hit(tok, [*names, *absolute(root, every)], root)


def apply_cwd(gate, cwd, root):
    """field-gate.py reads a command's relative words against the project root, and against the working directory only for
    part of E2 and only inside the project. An agent started below the root, or a `workdir` argument, makes the working
    directory matter everywhere: E2 outside the project, the rm / mv check and E5 (Bash) are asked again from there."""
    abs_norm = gate._abs_norm
    here, rootn = abs_norm(cwd, root)
    if here == rootn:
        return
    cwd_rel, wipe, exec_tokens = gate.cwd_rel, gate.dir_wipe_target, gate.exec_suspect_tokens

    def joined(word):
        w = gate._norm(word)
        return w if w.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", w) else f"{here}/{w}"

    def from_here(check, *args):
        gate._abs_norm = lambda raw, r: abs_norm(joined(str(raw or "")), r)
        try:
            return check(*args)
        finally:
            gate._abs_norm = abs_norm

    gate.cwd_rel = lambda c, r: cwd_rel(c, r) or here
    # Both functions call themselves by name: `is abs_norm` keeps the round from here from starting another one.
    gate.dir_wipe_target = lambda cmd, r, guard=(), depth=0: (
        wipe(cmd, r, guard, depth) or (from_here(wipe, cmd, r, guard, depth) if gate._abs_norm is abs_norm else None))
    gate.exec_suspect_tokens = lambda cmd, depth=0, root=None, written=None: (
        exec_tokens(cmd, depth, root, written)
        + ([joined(t) for t in from_here(exec_tokens, cmd, depth, root, written)] if gate._abs_norm is abs_norm else []))


def run_gate(path):
    """Child process: field-gate.py on one call, for one of the projects the call belongs to."""
    request = json.loads(sys.stdin.buffer.read())
    spec = importlib.util.spec_from_file_location("field_gate", path)
    gate = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(gate)
    roots = list(dict.fromkeys(find_root(gate, s) for s in request["starts"]))
    if request["index"] >= len(roots):
        raise SystemExit(0)  # two of the directories belong to one project, already asked
    root = roots[request["index"]]
    call = request["call"]
    os.environ["CLAUDE_PROJECT_DIR"] = str(root)
    if request["refuse"]:
        manifest = gate.load_manifest(gate.manifest_path(root))
        if manifest is None and gate.governed_by(root) is None:
            raise SystemExit(0)
        gate.early_deny(call, root, manifest, "E0", request["refuse"] + "; denied, fail-closed")
    protect_hooks(gate)
    apply_cwd(gate, call["cwd"], root)
    sys.stdin = io.TextIOWrapper(io.BytesIO(to_json(call)))
    gate.main()


def main(argv):
    if len(argv) == 2 and argv[0] == "--gate":
        try:
            run_gate(argv[1])
        except SystemExit as exc:
            sys.stdout.flush()
            os._exit(exc.code if exc.code in (0, 2) else 2)
        except BaseException:
            os._exit(3)
        os._exit(3)  # gate.main() always exits by itself
    agent = argv[0] if argv else ""
    if agent not in AGENTS:
        sys.stderr.write(f"usage: field_harness.py <{'|'.join(AGENTS)}> [deadline seconds]\n")
        os._exit(2)
    try:
        deadline = float(argv[1]) if len(argv) > 1 else DEADLINE_S
        timer = threading.Timer(deadline, on_deadline, (agent, deadline))
        timer.daemon = True
        timer.start()
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise Refuse(f"the hook input exceeds {MAX_INPUT_BYTES} bytes")
        tool, args, sid, cid, starts, cwd = read_event(agent, raw)
        refuse = None
        try:
            calls = claude_calls(tool, args, cwd)
        except Refuse as exc:
            calls, refuse = [(tool, args, cwd)], str(exc)
        for name, tool_input, where in calls:
            for index in range(len(starts)):
                reason = ask_gate({"starts": starts, "index": index, "refuse": refuse, "call": {
                    "session_id": f"{agent}:{sid or 'unknown'}", "tool_name": name, "tool_input": tool_input,
                    "tool_use_id": cid, "cwd": where}})
                if reason:
                    answer(agent, reason)
        answer(agent)
    except Refuse as exc:
        answer(agent, f"Force-Field [E0]: {exc}; denied, fail-closed")
    except BaseException as exc:
        answer(agent, f"Force-Field [E0]: adapter error ({exc.__class__.__name__}); denied, fail-closed")


if __name__ == "__main__":
    main(sys.argv[1:])
