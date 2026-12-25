"""Working-directory tests. Run by run_working_dir.sh; prints PASS/FAIL lines.

Each case is one hook call: the shell's directory (`cwd`, as Claude Code reports it), a tool, a command and the rule
that must deny it (None: allowed). Projects, home and governed registry are temporary; no command is run, only judged.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "..", "field-gate.py")
TOP = os.path.realpath(tempfile.mkdtemp())
PROJ, HOME, OTHER = (os.path.join(TOP, d) for d in ("proj", "home", "other"))
REGISTRY = os.path.join(HOME, ".claude", "state", "field-governed")
fail = 0


def call(tool, tool_input, cwd):
    """(exit code, rule or None, stderr) of one gate call."""
    env = {**os.environ, "CLAUDE_PROJECT_DIR": PROJ, "HOME": HOME, "USERPROFILE": HOME, "FIELD_GOVERNED_DIR": REGISTRY}
    env.pop("FIELD_MANIFEST", None)
    env.pop("FIELD_ANCHOR_DIR", None)
    inp = {"session_id": "wd", "tool_name": tool, "tool_input": tool_input, "cwd": cwd, "permission_mode": "default"}
    r = subprocess.run([sys.executable, GATE], input=json.dumps(inp).encode(), env=env, capture_output=True)
    err = r.stderr.decode("utf-8", "replace").strip()
    return r.returncode, err.split("[", 1)[1][:2] if r.returncode == 2 and "[" in err else None, err


def case(want, cwd, command, tool="Bash"):
    global fail
    rc, rule, err = call(tool, {"command": command}, cwd)
    ok = rule == want and rc == (2 if want else 0)
    where = os.path.relpath(cwd, TOP).replace(os.sep, "/")
    print("%s  %s, %s in %s: %s" % ("PASS" if ok else "FAIL", want or "allow", tool, where,
                                    command.replace(TOP.replace(os.sep, "/"), "")[:90]))
    if not ok:
        print("      got exit %s %s" % (rc, err[:200]))
        fail = 1


def main():
    global fail
    sub, deep, dot, docs = (os.path.join(PROJ, *p) for p in (("sub",), ("sub", "deep"), (".claude",), ("docs",)))
    for d in (deep, docs, os.path.join(dot, "agents"), REGISTRY, OTHER):
        os.makedirs(d)
    shutil.copy(os.path.join(HERE, "field-manifest.yaml"), PROJ)
    for f in (os.path.join(sub, "go.sh"), os.path.join(PROJ, "top.sh"), os.path.join(OTHER, "o.sh")):
        rc, _rule, err = call("Write", {"file_path": f, "content": "x"}, PROJ)
        if rc:
            print("FAIL  setup: Write denied: " + err)
            return 1
    marker = os.listdir(REGISTRY)[0]
    proj, home = PROJ.replace(os.sep, "/"), HOME.replace(os.sep, "/")

    # the directory check (rm, mv, find -delete), from the shell's directory
    for cwd, command in (
            (sub, "rm -r ../.claude"), (deep, "rm -r ../../.claude"), (sub, "rm -r ../../proj"),
            (sub, "mv ../.claude ../old"), (sub, "find ../.claude -delete"), (sub, "bash -c 'rm -r ../.claude'"),
            (TOP, "rm -r proj"), (TOP, "rm -r proj/.claude"), (OTHER, "rm -r ../proj"),
            (os.path.join(HOME, ".claude"), "rm -r state")):
        case("E2", cwd, command)
    # the same after a `cd` in the command itself
    for cwd, command in (
            (PROJ, "cd sub && rm -r ../.claude"), (PROJ, "(cd sub && rm -r ../.claude)"), (sub, "cd deep; rm -r ../../.claude"),
            (PROJ, "cd %s/.claude && rm -r state" % home), (PROJ, "cd ~/.claude && rm -r state"),
            (OTHER, "cd .. && rm -r proj"), (PROJ, "bash -c 'cd sub && rm -r ../.claude'"),
            (PROJ, "bash -c 'cd .claude && rm -r state'"), (PROJ, "eval 'cd .claude; rm -r state'"),
            (PROJ, "".join("cd d%d; cd ..; " % n for n in range(12)) + "cd .claude; rm -r state")):
        case("E2", cwd, command)
    # an earlier `cd` that may not have held, or that the gate cannot read, must not hide the later ones
    for cwd, command in [(PROJ, first + "cd .claude && rm -r state") for first in (
            "cd $(git rev-parse --show-toplevel) && ", 'cd "$(git rev-parse --show-toplevel)" && ', "cd - && ", "pushd; ", "cd nosuch || ",
            "(cd sub && ls); ", "( cd sub && ls ) ; ", "pushd sub; popd; ", "cd sub & ", "cd sub | cat; ", "command ", "cd sub; cd $HOME; ")] + [
            (OTHER, first + "cd .claude && echo x > state/f") for first in ('cd "$CLAUDE_PROJECT_DIR"; ', "cd $OLDPWD && ", "popd; ")] + [
            (PROJ, "".join("cd p%d; cd ..; " % n for n in range(17)) + "cd .claude; echo x > state/f"), (PROJ, "(ls); rm -r .claude")]:
        case("E2", cwd, command)
    # protected files named from a directory outside the project
    for cwd, command in (
            (REGISTRY, "rm " + marker), (REGISTRY, "echo x > " + marker), (REGISTRY, "rm *.json"),
            (TOP, "rm -r proj/.claude/state"), (TOP, "echo x >> proj/.claude/state/field-ledger.jsonl")):
        case("E2", cwd, command)
    # PowerShell
    for cwd, command in (
            (dot, "Remove-Item state"), (PROJ, "cd .claude; Remove-Item state"), (PROJ, "Set-Location .claude; Remove-Item state"),
            (PROJ, "sl .claude; ri state"), (REGISTRY, "Remove-Item " + marker), (sub, "rm ../.claude"),
            (TOP, "Remove-Item proj/.claude/state")):
        case("E2", cwd, command, "PowerShell")
    # E5: files this session wrote, named from where the shell is
    for cwd, command in (
            (sub, "bash go.sh"), (sub, "./go.sh"), (sub, "source go.sh"), (sub, "bash -c './go.sh'"), (deep, "bash ../go.sh"),
            (sub, "bash ../top.sh"), (docs, "bash ../sub/go.sh"), (OTHER, "bash o.sh"), (OTHER, "./o.sh"), (TOP, "bash proj/top.sh"),
            (PROJ, "cd sub && bash go.sh"), (PROJ, "cd sub; ./go.sh"), (PROJ, "bash -c 'cd sub && bash go.sh'"),
            (PROJ, "cd %s/sub && bash go.sh" % proj)):
        case("E5", cwd, command)
    for cwd, command in ((sub, "& ./go.sh"), (sub, "bash go.sh"), (PROJ, "Set-Location sub; ./go.sh"), (OTHER, "./o.sh")):
        case("E5", cwd, command, "PowerShell")
    # a `cd` through a link: bash goes back to the link's parent, not to the parent of what it points to
    # Windows drive letters, on any system: an absolute `cd` starts over
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("field_gate", GATE)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    dirs = gate.cd_dirs("cd sub; cd C:/proj/.claude", ["docs"], "C:/proj")
    ok = "C:/proj/.claude" in dirs and not any("/C:" in d for d in dirs)
    print("%s  a drive-letter `cd` after another one is absolute" % ("PASS" if ok else "FAIL"))
    if not ok:
        print("      got %s" % dirs)
        fail = 1
    try:
        os.symlink(OTHER, os.path.join(dot, "lnk"), target_is_directory=True)
    except (OSError, NotImplementedError):
        print("N/A   cd through a symlink (this account cannot create one)")
    else:
        case("E2", PROJ, "cd .claude/lnk; cd ..; rm -r state")
        os.symlink(os.path.join(dot, "agents"), os.path.join(PROJ, "agents"), target_is_directory=True)
        for command in ("cd agents; rm -r ../state", "cd -P agents; cd ..; cd agents; rm -r ../state"):
            case("E2", PROJ, command)
    # more directories than the gate follows: denied, not judged by the first ones only
    case("E0", PROJ, "".join("cd d%d; " % n for n in range(40)) + "ls")

    # ordinary work from a subfolder or from outside the project stays allowed
    for cwd, command in (
            (sub, "ls -la .."), (sub, "rm -r build"), (sub, "rm -r ../dist"), (sub, "rm *.log"), (deep, "rm -r ../old"), (sub, "npm test"),
            (sub, "cat go.sh"), (sub, "git add go.sh"), (sub, "bash other.sh"), (sub, "mv a.txt ../docs/"), (sub, "cat ../field.md"),
            (OTHER, "rm -r build"), (OTHER, "rm *.log"), (OTHER, "bash other.sh"), (OTHER, "ls ../proj"), (TOP, "rm -r proj/dist"),
            (TOP, "ls proj/.claude"), (os.path.join(dot, "agents"), "rm x.md"), (HOME, "ls -la"),
            (PROJ, "mkdir -p b && cd b && cmake .. && cd .. && rm -r b"),
            (PROJ, "".join("cd p%d && make; cd ..; " % n for n in range(30))), (sub, "".join("cd ../p%d && make; " % n for n in range(12))), (PROJ, "cd sub && npm test; cd - && ls")):
        case(None, cwd, command)
    for cwd, command in ((sub, "Get-ChildItem"), (sub, "Remove-Item build"), (OTHER, "Remove-Item build"), (sub, "npm run build")):
        case(None, cwd, command, "PowerShell")

    # the extra directories must not push a long command past the hook timeout (30 s): a verdict well before it
    cds = "".join("cd a/a/a/a/a/d%d; " % n for n in range(14))
    for label, command in (("reads many words", cds + "echo " + "a/b " * 15000), ("removes many files", cds + "rm " + "a " * 30000),
                           ("removes many different files", cds + "rm " + " ".join("a%d" % n for n in range(9000))),
                           ("runs many programs", cds + "x/y;" * 14000), ("has long directory names", ("cd " + "a" * 1000 + ";") * 14
                            + "rm " + " ".join("a%d" % n for n in range(7000)))):
        t0 = time.monotonic()
        rc, _rule, _err = call("Bash", {"command": command}, sub)
        took = time.monotonic() - t0
        ok = rc in (0, 2) and took < 20
        print("%s  verdict in time for a command that %s" % ("PASS" if ok else "FAIL", label))
        if not ok:
            print("      exit %s after %.1f s" % (rc, took))
            fail = 1
    return fail


if __name__ == "__main__":
    try:
        code = main()
    finally:
        shutil.rmtree(TOP, ignore_errors=True)
    sys.exit(code)
