#!/usr/bin/env python3
"""
Install the FIELD Enforcement Gate for OpenCode, GitHub Copilot CLI or Antigravity CLI, for the current user.

    python3 harnesses/install.py opencode copilot antigravity     # any of the three
    python3 harnesses/install.py --dry-run copilot                # say what would be written

Copies field_harness.py and field-gate.py to ~/.force-field/ and writes one hook file per agent. An existing Antigravity
hooks.json is kept and gets one more entry. Run it again after updating Force-Field: the copies do not update themselves.
"""
import argparse
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys

SRC = pathlib.Path(__file__).resolve().parent
GATE = SRC.parent / "plugins" / "force-field" / "hooks" / "field-gate.py"
HOOK_TIMEOUT_S = 30  # field_harness.py answers within 20 s
NO_START = {"decision": "deny", "reason": "Force-Field [E0]: the gate could not run; denied, fail-closed"}


# Each returns (hook file, its text, the paths the gate must keep the agents from changing).
def opencode(home, python, adapter):
    text = (SRC / "opencode-plugin.js").read_text(encoding="utf-8")
    text = text.replace('"@PYTHON@"', json.dumps(python)).replace('"@ADAPTER@"', json.dumps(adapter))
    base = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    return base / "opencode" / "plugins" / "force-field.js", text, [base / "opencode"]


def copilot(home, python, adapter):
    # The event name is camelCase on purpose: under PreToolUse Copilot reports PowerShell as Bash.
    hook = {"type": "command", "timeoutSec": HOOK_TIMEOUT_S,
            "bash": shlex.join([python, adapter, "copilot"]),
            "powershell": "& '{}' '{}' copilot".format(python.replace("'", "''"), adapter.replace("'", "''"))}
    base = pathlib.Path(os.environ.get("COPILOT_HOME") or home / ".copilot")
    text = json.dumps({"version": 1, "hooks": {"preToolUse": [hook]}}, indent=2) + "\n"
    return base / "hooks" / "force-field.json", text, [base / "hooks", base / "settings.json", base / "config.json"]


def antigravity(home, python, adapter):
    if os.name == "nt":
        sys.exit("antigravity: not supported on Windows yet. Antigravity lets a call through when its hook fails, and the "
                 "command that covers a gate that cannot start is written for a POSIX shell.")
    path = home / ".gemini" / "config" / "hooks.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(data, dict):
        sys.exit(f"{path} is not a JSON object; fix it first")
    # Antigravity lets the call through unless the hook exits 0 with a valid decision, hence the `||`.
    command = f"{shlex.join([python, adapter, 'antigravity'])} || printf %s {shlex.quote(json.dumps(NO_START))}"
    data["force-field"] = {"PreToolUse": [{"matcher": "*", "hooks": [
        {"type": "command", "command": command, "timeout": HOOK_TIMEOUT_S}]}]}
    return path, json.dumps(data, indent=2) + "\n", [path.parent, home / ".gemini" / "antigravity-cli" / "settings.json"]


def main():
    agents = {"opencode": opencode, "copilot": copilot, "antigravity": antigravity}
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("agents", nargs="+", choices=sorted(agents))
    ap.add_argument("--dry-run", action="store_true")
    opt = ap.parse_args()
    # The hooks will run this same interpreter, outside this shell: check PyYAML there, not here.
    if subprocess.run([sys.executable, "-c", "import yaml"], stderr=subprocess.DEVNULL).returncode:
        sys.exit(f"PyYAML is missing for {sys.executable}: without it the gate denies every call. "
                 f"Run: {sys.executable} -m pip install pyyaml")
    home = pathlib.Path.home()
    dest = home / ".force-field"
    writes = [agents[a](home, sys.executable, str(dest / "field_harness.py")) for a in dict.fromkeys(opt.agents)]
    for src in (SRC / "field_harness.py", GATE):
        print("copy ", dest / src.name)
        if not opt.dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest / src.name)
    record = dest / "installed.json"  # read by field_harness.py; an earlier run's agents stay in it
    known = json.loads(record.read_text(encoding="utf-8")) if record.exists() else []
    known = sorted({*known, *(str(p) for hook, _, guard in writes for p in (hook, *guard))})
    writes.append((record, json.dumps(known, indent=2) + "\n", []))
    for path, text, _ in writes:
        print("write", path)
        if not opt.dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    print("Start a new session in each agent, then test a deny case (harnesses/README.md).")


if __name__ == "__main__":
    main()
