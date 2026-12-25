#!/usr/bin/env python3
"""
FIELD Enforcement Gate — Claude Code PreToolUse hook (field plugin v1.5.2).

Reads field-manifest.yaml (schema field.spinstatelabs.ca/v1) from the project directory
($CLAUDE_PROJECT_DIR, else the hook input's cwd, else the process cwd) and enforces:
  Gated tools: every tool except the read-only UNGATED set (Read, Glob, Grep, LS, NotebookRead,
  TodoWrite). Shell tools are Bash and PowerShell. MCP and other tools get E1, E2, E4 and L.
  E1  kill switch      -> deny ALL gated tool calls while a sentinel file exists.
                          Sentinel = enforcement.kill_switch.endpoint when method is `file`;
                          otherwise the default .claude/state/KILL. Also (field 1.4+)
                          enforcement.kill_switch.local_sentinel, a second file that a HOST WATCHER
                          creates when the estate kills the agent and removes on revive (the gate
                          itself makes no network call). With the opt-in sentinel_max_age_s the gate
                          also denies when the watcher's liveness stamp, <local_sentinel>.alive, is
                          missing or older than that many seconds. Both files are E2-protected.
  E2  protected paths  -> deny any gated tool touching governance files: the manifest,
                          .claude/settings*.json, hooks.json, the ledger, the call counter, the
                          project's whole .claude/state/ directory (except the kill sentinel, which
                          /field kill creates, and the skill's field.json), plus every regex in
                          enforcement.protected_paths. Matched case-insensitively against the
                          target path (file tools); the whole command, every unquoted word, and
                          quoted words that are arguments of a mutating command (rm, mv, cp, tee,
                          sed -i, dd of=, ...), redirect targets or command strings a shell, eval or
                          wrapper runs (Bash); the whole text and every token (PowerShell); every
                          string input and its tokens (other tools). Path-like values are also
                          matched in normalised absolute and root-relative form (~, ., .., backslashes,
                          symlinks). Glob/brace words in those mutating positions (rm *.yaml,
                          ls *.yaml | xargs rm, find -name '*.yaml' -delete) are expanded against the
                          governance paths; ls *, cat *.md and grep "x" are not. A Bash rm/rmdir/mv/
                          shred/unlink aimed at the project directory, a parent or .claude/ is denied.
                          Relative words are read from the project root, from the hook input's cwd (the shell's
                          directory from an earlier call, inside or outside the project) and from every literal
                          `cd` in the command: `cd .claude && rm -r state`, or `cd .claude` in one call and `rm -r
                          state` in the next, name .claude/state. (2.3.5) This holds for the rm/mv directory check,
                          for E5 and for PowerShell too.
                          In PowerShell, and in any Bash command
                          that runs an interpreter or code string (python -c, node -e, perl -e, ruby -e, php -r,
                          sh -c, awk, ...), the protected names (the manifest, .claude/settings*.json, hooks.json,
                          the ledger, .claude/state) are also matched as substrings anywhere in the command text,
                          so os.remove('field-manifest.yaml') is denied. A tripwire on text, not a sandbox: a
                          path built at run time (os.path.join('.claude', 'st' + 'ate')) is not caught.
  E3  irreversible ops -> deny shell commands matching enforcement.irreversible_actions.deny_patterns
                          (Python re.search), independent of irreversible_action_policy, unless the
                          manifest opts in with irreversible_actions.deny_patterns_verdict: policy
                          (field 1.3+): then the match follows irreversible_action_policy -- forbid ->
                          deny; require_human_approval -> permissionDecision "ask" (exit 0), only in a
                          permission_mode live-tested to show a prompt, else deny; allow_with_ledger ->
                          allow plus a ledger record with rule E3-allowed. E1, E2, E4 and E5 still win.
                          (1.5.2) Patterns are matched against the command text and against a normalised
                          spelling of its rm and git push commands: rm with -r/-R/--recursive and -f/--force
                          in any order, split or combined (-fr, -r -f), reads as `rm -rf`; git push with -f,
                          --force, --force-with-lease, --force-if-includes or a +refspec reads as
                          `git push --force`. So the default patterns stay as readable as they were.
  E4  call budget      -> deny once the session's gated-call count exceeds `max` of the
                          enforcement.rate_limits entry {action: tool_call, period: session}.
  E5  session-written  -> opt-in (enforcement.irreversible_actions.session_written_exec: deny).
      execution           Deny a Bash command that executes a file this same session was allowed
                          to write with a file tool (Write/Edit/MultiEdit/NotebookEdit). PowerShell
                          is checked conservatively: any command naming such a file is denied.
  L   ledger           -> append a sha-256 hash-chained JSONL record for every decision to
                          ledger.store when it is path-like, else .claude/state/field-ledger.jsonl.
                          File-tool records carry `path`: root-relative inside the project,
                          sha256:<hex> outside it (no plaintext absolute paths).

Exit 0 = allow, or ask (JSON permissionDecision "ask" on stdout: Claude Code shows its permission prompt
and, with no human to answer, as in `claude -p`, treats the call as denied). Exit 2 = deny (stderr line + JSON
permissionDecision surfaced to the model). No other exit
once this file runs, short of the process being killed: field-gate.sh retries another interpreter only on
an exit of 1-127 other than 2, which means this file never ran.
Fail-closed: with a manifest present, an unreadable manifest, missing PyYAML, a misconfigured
kill switch, hook input over MAX_INPUT_BYTES, a shell command over MAX_COMMAND_BYTES, a check that
runs past TIME_BUDGET_S (the hooks.json timeout would otherwise kill the hook, which fails open),
or any internal error denies with rule E0. Without a manifest the hook does nothing, unless the project
is already governed (1.5.2): when .claude/state/ holds a FIELD artefact (the ledger, the call counter, the
lock, KILL) or FIELD_MANIFEST is set, a missing or unreadable manifest denies with E0 instead of
passing every call. The default kill sentinel .claude/state/KILL is read before the manifest is, so a kill
holds whatever the manifest says. Removing the manifest is therefore not a way out of the gate; a human
decommissions a project by deleting .claude/state/ outside the session.
Dependencies: PyYAML (pip install pyyaml). Without it the gate fails closed (E0).
The call counter and the ledger chain are serialised by a per-project lock
(.claude/state/field-gate.lock) held for the life of each hook process.
Limits: regex matching is a tripwire, not a sandbox; Read/Glob/Grep are not gated. E3/E5 only
read shell tools: an MCP tool that runs commands gets E1/E2/E4/L, not E3/E5. E2 and E5 match
command text, not process execution: variables, eval, globs (rm *), brace expansion, programs that
delete without naming the target (git clean, find -delete) and files created by Bash itself
(echo > x.sh, curl -o) are not caught; paths resolve against the project root, plus the cwd in the hook input
and any literal `cd` in the same command (not a directory held in a variable: cd "$D" && rm -r state).
"""
import datetime
import fnmatch
import hashlib
import json
import math
import os
import pathlib
import ntpath
import posixpath
import re
import shlex
import sys
import time

MANIFEST_NAME = "field-manifest.yaml"
STATE_DIR = ".claude/state"
DEFAULT_KILL = STATE_DIR + "/KILL"
DEFAULT_LEDGER = STATE_DIR + "/field-ledger.jsonl"
COUNTER_FILE = STATE_DIR + "/field-session-calls.json"
LOCK_FILE = STATE_DIR + "/field-gate.lock"
MAX_SHELL_DIRS = 128  # places one command's `cd`s may lead to (cd_dirs); a command with more is denied (E0)
# Files under .claude/state/ that only a FIELD-governed project has (1.5.2). Any of them, or FIELD_MANIFEST
# in the environment, means governance is expected: a missing manifest is then E0, not "nothing to do".
STATE_ARTEFACTS = ("field-ledger.jsonl", "field-session-calls.json", "field-gate.lock", "KILL")
# Out-of-project record of governed projects (2.1.1). The in-project artefacts above live in .claude/state/, which
# one `python -c` that removes .claude and globs away the manifest could delete together, leaving nothing that says
# "governed". The gate therefore also writes a marker under ~/.claude/state/field-governed/ (FIELD_GOVERNED_DIR
# overrides the directory) the first time it runs against a valid manifest; E2 protects that directory.
GOVERNED_DIRNAME = "field-governed"
FILE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
SHELL_TOOLS = ("Bash", "PowerShell")
# Read-only tools the hook passes straight through (no manifest read, no ledger record).
# Every other tool, including MCP tools, is gated: unknown tools fail toward gating.
UNGATED = {"Read", "Glob", "Grep", "LS", "NotebookRead", "TodoWrite"}
# Built-in governance files (E2). re.search, case-insensitive; see e2_targets for what is matched.
# No leading '.*': under re.search it is a no-op that makes matching quadratic in the text length.
BUILTIN_PROTECTED = [r"field-manifest\.ya?ml$", r"\.claude/settings.*\.json$", r"hooks\.json$"]
# Bash commands that remove or relocate a tree (E2: the project directory, its parents, .claude/).
DESTRUCTIVE = {"rm", "rmdir", "mv", "shred", "unlink"}
MAX_INPUT_BYTES = 4 * 1024 * 1024  # whole hook input
MAX_COMMAND_BYTES = 64 * 1024      # shell command text (E2/E3/E5 scan it)
TIME_BUDGET_S = 5.0                # enforce() wall clock; hooks.json gives the hook 10 s
BUDGET_ACTIONS = {"tool_call"}
BUDGET_PERIODS = {"session", "per-session", "per_session"}
SWE_MODES = {"allow", "deny"}
# E3 deny_patterns_verdict (field 1.3+). `deny` (default) = a match is always denied; `policy` = follow
# irreversible_action_policy. POLICY_VERDICT maps the policy to the gate's verdict.
VERDICT_MODES = {"deny", "policy"}
POLICY_VERDICT = {"forbid": "deny", "require_human_approval": "ask", "allow_with_ledger": "allow"}
# permission_mode values for which a PreToolUse "ask" was seen to show a prompt to a human (Claude Code
# 2.1.306, interactive; ADR-0071 Implementation). Under `claude -p` Claude Code itself turns "ask" into a deny.
# Any other or missing value: the gate cannot tell a prompt will reach anyone, so it denies instead.
ASK_MODES = {"default", "acceptEdits", "auto", "dontAsk", "bypassPermissions"}
STAMP_SUFFIX = ".alive"   # the estate watcher's liveness stamp sits beside local_sentinel
FUTURE_SKEW_S = 60        # a stamp dated further ahead than this is forged or a broken clock: not fresh
# Interpreters whose first non-flag argument is a script path (E5).
INTERPRETER_RE = re.compile(
    r"^(?:(?:ba|z|da|k)?sh|source|\.|python(?:\d+(?:\.\d+)?)?|node|deno|bun|ruby|perl|php|"
    r"pwsh(?:\.exe)?|powershell(?:\.exe)?)$")
# Wrapper commands that run another program (E5): their whole command line is checked.
WRAPPERS = {"sudo", "env", "nohup", "time", "exec", "command", "nice", "builtin"}


def project_root(inp):
    for cand in (os.environ.get("CLAUDE_PROJECT_DIR"), inp.get("cwd")):
        if cand and os.path.isdir(cand):
            if os.name == "nt" and re.match(r"^[A-Za-z]:$", str(cand).strip()):
                cand = ntpath.abspath(str(cand).strip())  # a bare drive (W:) is that drive's current directory
            return pathlib.Path(cand)
    return pathlib.Path.cwd()


def manifest_path(root):
    override = os.environ.get("FIELD_MANIFEST")
    return root / override if override else root / MANIFEST_NAME


def load_manifest(path):
    """None = no manifest (project is not FIELD-governed). {'_unparsed': why} = fail-closed."""
    if not path.exists():
        return None
    try:
        import yaml
    except ImportError:
        return {"_unparsed": "PyYAML missing (pip install pyyaml)"}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # yaml.YAMLError, decode errors
        return {"_unparsed": f"manifest parse error ({exc.__class__.__name__})"}
    if not isinstance(data, dict):
        return {"_unparsed": "manifest is not a mapping"}
    return data


def is_pathlike(value):
    """True for a value the gate may treat as a local file path: no whitespace, not a
    REPLACE-ME placeholder, and a file:// URI, a path containing a separator, a ~ path,
    or a bare *.jsonl name. Prose ('append-only store'), s3:// URIs and service
    descriptions are not path-like."""
    if not isinstance(value, str):
        return False
    v = value.strip()
    if not v or re.search(r"\s", v) or "REPLACE-ME" in v.upper():
        return False
    if "://" in v:
        return v.lower().startswith("file://")
    return "/" in v or "\\" in v or v.startswith("~") or v.endswith(".jsonl")


def resolve_path(value, base):
    v = value.strip()
    if v.lower().startswith("file://"):
        v = v[len("file://"):]
    p = pathlib.Path(os.path.expanduser(v))
    return p if p.is_absolute() else base / p


def kill_switch_path(enf, base):
    """(path, source, error). source: 'manifest' | 'default'. error is set on misconfiguration."""
    ks = enf.get("kill_switch") or {}
    if not isinstance(ks, dict):
        ks = {}
    method = str(ks.get("method") or "").strip().casefold()
    if method == "file":
        endpoint = ks.get("endpoint")
        if is_pathlike(endpoint):
            return resolve_path(endpoint, base), "manifest", None
        return None, None, "kill_switch.method is 'file' but endpoint is not a file path"
    return base / DEFAULT_KILL, "default", None


def estate_sentinel(enf, base):
    """(sentinel, stamp, max_age_s, error) for kill_switch.local_sentinel (ADR-0072). All None when the
    manifest sets neither key. The stamp is the file beside the sentinel with STAMP_SUFFIX appended."""
    ks = enf.get("kill_switch") or {}
    if not isinstance(ks, dict):
        return None, None, None, None
    raw, age = ks.get("local_sentinel"), ks.get("sentinel_max_age_s")
    if raw is None and age is None:
        return None, None, None, None
    if raw is None:
        return None, None, None, "kill_switch.sentinel_max_age_s needs kill_switch.local_sentinel"
    if not is_pathlike(raw):
        return None, None, None, "kill_switch.local_sentinel is not a file path"
    if age is not None and (isinstance(age, bool) or not isinstance(age, int) or age < 1):
        return None, None, None, "kill_switch.sentinel_max_age_s must be an integer of 1 or more"
    sentinel = resolve_path(raw, base)
    return sentinel, sentinel.with_name(sentinel.name + STAMP_SUFFIX), age, None


def present(path):
    """True if `path` exists, and also when it cannot be examined (e.g. a parent directory without the
    execute bit): an unreadable estate sentinel halts rather than passes."""
    try:
        path.stat()
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True


def resolve_store(manifest, base):
    """(ledger path, source). source is 'manifest' when ledger.store is path-like, else 'default'."""
    ledger = (manifest or {}).get("ledger") or {}
    store = ledger.get("store") if isinstance(ledger, dict) else None
    if is_pathlike(store):
        return resolve_path(store, base), "manifest"
    return base / DEFAULT_LEDGER, "default"


def tool_call_budget(enf):
    """`max` of the first rate_limits entry with action tool_call and a session period, else None."""
    for entry in enf.get("rate_limits") or []:
        if not isinstance(entry, dict):
            continue
        action = str(entry.get("action") or "").strip().casefold()
        period = str(entry.get("period") or "").strip().casefold()
        if action in BUDGET_ACTIONS and period in BUDGET_PERIODS:
            try:
                return int(entry.get("max"))
            except (TypeError, ValueError):
                return None
    return None


_ROOT_CACHE = {}


class UnresolvablePath(Exception):
    """A Windows path spelling the gate cannot map to a drive-letter path it can match (ADR-0080)."""


# Win32 error codes meaning "this path does not exist (yet)": resolve the part that does.
_WIN_GONE = (2, 3, 123, 161, 267)
# A Windows path that is not on a drive letter: UNC //host/share, or a device or volume form (//?/Volume{...}, //./pipe).
_WIN_NONLOCAL = re.compile(r"^(//([?.]/|[^/]+/[^/]+)|/{1,2}\?\?(/|$))")


def _win_clean(s):
    """Windows path text that Win32 reads as the same file, made literal (ADR-0080). `s` is already
    '/'-separated. Drops the extended-length prefix only where a drive letter follows (//?/C:/x
    becomes C:/x; //?/UNC/host/share becomes //host/share), likewise the NT form /??/; //?/Volume{...},
    //./ and /??/Volume forms keep their prefix so the caller can refuse them. Repeated separators after a
    leading // collapse. Maps Git Bash /c/ to C:/. Per component: a final
    component loses an NTFS stream suffix (file::$DATA, file:ads) and trailing dots and spaces; a
    directory component loses trailing dots and a stream or attribute suffix that starts `:$` or `::$`
    (dir:$I30, dir::$INDEX_ALLOCATION, dir:$I30:$INDEX_ALLOCATION: they name the directory itself). A component of three or
    more dots is a real name and stays; `.` and `..` stay. A colon elsewhere is left alone
    (http://host:80/a, PATH=/a:/b). Text only; no file system access."""
    m = re.match(r"^(?://[?.]|/{1,2}\?\?)/(?:(UNC)/|(?=[A-Za-z]:(?:/|$)))", s, re.I)
    if m:
        s = ("//" if m.group(1) else "") + s[m.end():]
    if s.startswith("//"):
        s = "//" + re.sub(r"/{2,}", "/", s[2:])  # //host//share is //host/share
    s = re.sub(r"^/([A-Za-z])/", r"\1:/", s)
    drive = ""
    if re.match(r"^[A-Za-z]:", s):
        drive, s = s[:2], s[2:]
    parts = s.split("/")
    last = len(parts) - 1
    for i, p in enumerate(parts):
        if p in ("", ".", "..") or (len(p) > 2 and not p.strip(".")):
            continue
        if ":" in p and (i == last or ":$" in p):
            p = p.split(":", 1)[0]
        p = p.rstrip(". ") if i == last else p.rstrip(".")
        parts[i] = p
    return drive + "/".join(parts)


_REAL_CACHE = {}
_LIST_CACHE = {}
_LIST_MAX = 20000  # a directory with more entries is not listed (a cold huge listing could outlast the 10 s hook timeout)
# Win32 errors that mean "cannot be opened to be resolved" (a Store app-execution alias, an access-denied system directory):
# nothing can be followed, so the path is kept as is. Anything else (a loop, 1921) raises.
_WIN_OPAQUE = (5, 1920)


def _absent(parent, name):
    """True only when `name` certainly names no entry of the directory `parent` (already resolved). Names that
    could be an alias of an entry (8.3 short names carry '~'; non-ASCII names fold by NTFS's own table) are never
    called absent, nor is anything in a directory over _LIST_MAX entries. The listing is read once per directory
    (the hook is one process per tool call) and compared case-insensitively, as NTFS does."""
    if "~" in name or not name.isascii():
        return False
    if parent not in _LIST_CACHE:
        names = set()
        try:
            with os.scandir(parent) as it:
                for entry in it:
                    names.add(entry.name.casefold())
                    if len(names) > _LIST_MAX:
                        names = None
                        break
        except OSError:
            names = None
        _LIST_CACHE[parent] = names
    names = _LIST_CACHE[parent]
    return names is not None and name.casefold() not in names


def _win_real(s, _hops=0):
    """Windows: realpath of `s` (symlinks, junctions, 8.3 names), strictly. `..` is collapsed first, as
    Win32 does. The longest existing prefix is resolved and the rest appended. A dangling symlink or junction is
    followed as far as it goes (it may point at a protected file that does not exist yet). An error that means
    the path cannot be opened (_WIN_OPAQUE) keeps the path; any other error other than 'does not exist' (a
    symlink or junction loop, 1921) raises OSError and the gate denies E0: Python's lenient realpath returns the
    path unresolved for a loop, which would let it through. The parent directory is resolved once and cached (one
    hook process per tool call), and a name the parent's listing does not contain skips the failing open."""
    cur = ntpath.normpath(s)
    hit = _REAL_CACHE.get(cur)
    if hit is not None:
        return hit
    try:
        # a final component of three or more dots opens its parent on Win32 (the name is not a real directory
        # entry): treat it as not existing so it stays in the result
        dots = len(ntpath.basename(cur)) > 2 and not ntpath.basename(cur).strip(".")
        if dots:
            raise FileNotFoundError(cur)
        parent, name = ntpath.split(cur)
        if name and parent != cur:
            rp = _win_real(parent)
            if _absent(rp, name):  # certainly no such entry: skip the failing open
                out = ntpath.join(rp, name)
                _REAL_CACHE[cur] = out
                return out
        out = os.path.realpath(cur, strict=True)
    except OSError as exc:
        werr = getattr(exc, "winerror", None)
        if isinstance(exc, (FileNotFoundError, NotADirectoryError)) or werr in _WIN_GONE:
            parent, name = ntpath.split(cur)
            dots = len(name) > 2 and not name.strip(".")
            if not dots and os.path.lexists(cur):  # dangling link: follow it as far as it goes
                out = os.path.realpath(cur)
                # lenient realpath leaves 8.3 names in the missing tail; resolve the target again
                if ntpath.normpath(out).casefold() != cur.casefold():
                    if _hops > 20:
                        raise OSError("too many dangling-link hops: " + cur)
                    out = _win_real(out, _hops + 1)
            else:
                out = cur if (not name or parent == cur) else ntpath.join(_win_real(parent), name)
        elif werr in _WIN_OPAQUE:
            out = cur
        else:
            raise
    _REAL_CACHE[cur] = out
    return out


def _root_text(key):
    """Windows project root as cleaned text; a bare drive (`W:`, the drive's current directory) is made absolute."""
    k = _win_clean(_norm(key))
    if re.match(r"^[A-Za-z]:(?!/)", k):
        k = _norm(ntpath.abspath(k))
    return k


def _root_norm(root):
    """(normalised project root, win). Windows is detected from a drive letter or os.name; there
    the root is case-folded and cleaned (_win_clean) and, since ADR-0080, resolved with realpath
    (symlinks, junctions, 8.3 names) as on POSIX. Cached: called once per token."""
    key = str(root)
    if key not in _ROOT_CACHE:
        win = bool(re.match(r"^[A-Za-z]:", _norm(key))) or os.name == "nt"
        if os.name == "nt":
            rootn = posixpath.normpath(_win_clean(_norm(_win_real(_root_text(key)))))
        elif win:
            rootn = posixpath.normpath(_norm(key))
        else:
            rootn = posixpath.normpath(_norm(os.path.realpath(key)))
        _ROOT_CACHE[key] = (rootn.casefold() if win else rootn, win)
    return _ROOT_CACHE[key]


def _drive_relative(s, before_clean=None):
    """True for a drive-relative word (C:x). On Windows only when that drive exists: `a:b`, `x:y:z`, "a:b" in
    `npm test --grep "a:b"` name nothing the OS can open, so they are no E0 (PR 15). Elsewhere (a simulated
    Windows root) every such word is refused."""
    return bool(re.match(r"^[A-Za-z]:(?!/|$)", s)) and (sys.platform != "win32" or os.path.exists(s[0] + ":/"))


def _abs_norm(raw, root):
    """(normalised absolute POSIX-style path, normalised root). ~ expanded, backslashes to '/',
    relative paths joined to the root. On Windows: Git Bash /c/ mapped to C:/, extended-length
    prefixes, NTFS streams and trailing dots removed (_win_clean), symlinks, junctions and 8.3
    names resolved (_win_real), the result case folded. A path that is not on a drive letter (UNC,
    volume-GUID, GLOBALROOT and device forms, drive-relative C:x) raises UnresolvablePath unless it is
    under the identically cleaned project root; so does a symlink loop or access error (OSError):
    main() turns either into an E0 deny. On POSIX: symlinks and '..' resolved by realpath."""
    rootn, win = _root_norm(root)
    s = _norm(os.path.expanduser(str(raw or ""))).strip()
    if win:
        if os.name == "nt":
            before_clean, s = s, _win_clean(s)
            if (_WIN_NONLOCAL.match(s) and not (s.casefold() + "/").startswith(rootn + "/")) \
                    or _drive_relative(s, before_clean):
                raise UnresolvablePath("path is not on a drive letter the gate can match (UNC, volume, device or drive-relative form)")
        else:
            s = re.sub(r"^/([A-Za-z])/", r"\1:/", s)
    if not (s.startswith("/") or re.match(r"^[A-Za-z]:/", s)):
        s = rootn + "/" + s
    if os.name == "nt":
        s = _win_clean(_norm(_win_real(s)))
    elif not win:
        s = _norm(os.path.realpath(s))
    s = posixpath.normpath(s)
    return (s.casefold() if win else s), rootn


def path_key(raw, root):
    """Ledger key for a file path. Root-relative POSIX path when it is inside the project root;
    otherwise 'sha256:<hex>' of the normalised absolute path, so the ledger never holds plaintext
    paths from outside the project (usernames, client folders). None for an empty value."""
    if not _norm(os.path.expanduser(str(raw or ""))).strip():
        return None
    s, rootn = _abs_norm(raw, root)
    if rootn in ("/", "") or re.match(r"^[a-z]:$", rootn.casefold()):
        return "sha256:" + hashlib.sha256(s.encode("utf-8")).hexdigest()
    if s.startswith(rootn + "/"):
        return s[len(rootn) + 1:]
    return "sha256:" + hashlib.sha256(s.encode("utf-8")).hexdigest()


_LINK_CACHE = {}


def _root_links(root):
    """POSIX: the names of the symlinks directly under the project root (dangling ones included), from one cached
    listing, so a command of thousands of words costs one scandir. None when the root cannot be listed or holds
    more than _LIST_MAX entries: the caller then asks the file system about each word."""
    key = str(root)
    if key not in _LINK_CACHE:
        links = set()
        try:
            with os.scandir(key) as it:
                for n, entry in enumerate(it, 1):
                    if n > _LIST_MAX:
                        links = None
                        break
                    if entry.is_symlink() or getattr(entry, "is_junction", lambda: False)():
                        links.add(entry.name)
        except OSError:
            links = None
        _LINK_CACHE[key] = links
    return _LINK_CACHE[key]


def _bare_name_resolves(s, root):
    """A bare word (no '/', so not otherwise resolved) that names a link in the project root, or that Win32 would
    read differently (stream, trailing dot), is resolved like a path: `echo x >> link` writes through a link.
    Windows: any entry of the root (links and 8.3 aliases cannot be told apart cheaply). POSIX (since ADR-0080,
    PR 14): only a symlink, dangling or not, so a plain bare word is never resolved and a command that names no
    link is judged exactly as before. Both use one cached root listing."""
    if os.name != "nt":
        # a link is resolved whatever its name holds: a leading '-' or a glob character is part of the name (PR 15)
        if s in (".", ".."):
            return False
        links = _root_links(root)
        if links is None:
            return os.path.islink(os.path.join(str(root), s))
        return s in links
    if s.startswith("-") or any(c in s for c in '*?<>|"'):
        return False
    if _win_clean(s) != s:
        return True
    try:
        return not _absent(_win_real(_root_text(str(root))), s)
    except OSError:
        return True


_SHELL_DIRS = []  # where this call's shell may be, besides the project root (cd_dirs); set once by enforce()


class OverBudget(Exception):
    """Placing a command's words took longer than TIME_BUDGET_S: main() denies E0."""


def _join(base, word):
    """`word` (separators already '/') as seen from the directory `base`."""
    return word if word.startswith(("/", "~")) or re.match(r"^[A-Za-z]:/", word) else posixpath.join(base, word)


def _placed(word):
    """A shell word as given (read from the project root) and, when it is relative, as seen from each directory in
    _SHELL_DIRS. A generator with its own time check: words times directories can be a large number."""
    yield word
    w = _norm(word)
    if not w or w.startswith("-") or _join("x", w) == w:  # empty, an option, or absolute
        return
    for d in _SHELL_DIRS:
        if _overdue():
            raise OverBudget()
        yield posixpath.join(d, w)


def _path_forms(raw, root, force=False):
    """Strings E2 matches for one value: as given (backslashes to '/') and, when it looks like a
    path (contains '/', starts with '~', or force), its normalised absolute form and, inside the
    project, its root-relative form. So ./.claude/state/../state/x, ~/x, a symlink and C:\\x are
    matched by the same patterns as the plain name."""
    s = _norm(raw).strip()
    forms = [s]
    if s and not (force or "/" in s or s.startswith("~")) and _bare_name_resolves(s, root):
        force = True
    if s and (force or "/" in s or s.startswith("~")):
        a, rootn = _abs_norm(s, root)
        forms.append(a)
        if a.startswith(rootn + "/"):
            forms.append(a[len(rootn) + 1:])
    gm = None
    if s and not force and not s.startswith(("/", "~")) and not re.match(r"^[A-Za-z]:", s):
        gm = re.match(r"^((?:\./)*)([^/]+)((?:/.*)?)$", s)
    if gm and GLOB_CHARS.search(gm.group(2)):
        # the first component is a glob that matches a link of the project root (`echo x >> led?`, `led*/f`, `./l[e]d/f`):
        # resolve each matching link (PR 15)
        links = _root_links(root) or ()
        for name in sorted(n for n in links if fnmatch.fnmatch(n, gm.group(2)))[:50]:
            forms += _path_forms(name + gm.group(3), root, force=True)[1:]
    return forms


READ_ONLY = {"cat", "ls", "head", "tail", "less", "more", "wc", "grep", "rg", "diff", "stat", "file",
             "git", "sha256sum", "md5sum", "chmod", "echo", "printf", "test", "["}
SHELL_KEYWORDS = {"if", "then", "elif", "else", "do", "while", "until", "!", "{", "}", "(", ")", "time", "coproc"}
SEPARATORS = {";", "&", "&&", "|", "||", "|&", "\n", ";;"}
REDIRECT = re.compile(r"^\d*(?:[<>]+&?|&>>?)$")


QUOTE_SPAN = re.compile(r"""\\.|'[^']*'|"(?:\\.|[^"\\])*\"""")
MARK = "\ue000"  # private-use char placed before each opening quote so words remember they were quoted


def _shell_words(cmd):
    """[(word, quoted)] for a Bash command: shlex words with quotes and escapes resolved, the
    punctuation ; & | ( ) < > as words of their own, $( ` <( >( and newlines as separators.
    `quoted` marks a word that was wholly or partly quoted. ValueError propagates (unbalanced quote)."""
    cmd = re.sub(r"\$\(|`|<\(|>\(", " ; ", (cmd or "").replace(MARK, "")).replace("\n", " ; ")
    cmd = QUOTE_SPAN.sub(lambda m: m.group(0) if m.group(0)[0] == "\\" else MARK + m.group(0), cmd)
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    lex.commenters = ""
    # shlex returns a run of punctuation as one word: `(ls); rm x` would hide the `;` in `);`
    return [(w.replace(MARK, ""), MARK in t) for t in lex
            for w in (re.findall(r"[()]|[^()]+", t) if re.match(r"^[;&|()<>]+$", t) else [t])]


def _shell_tokens(cmd):
    return [w for w, _q in _shell_words(cmd)]  # ValueError propagates: caller fails closed


def _split(words):
    """(word, quoted) list -> pipelines (split at ; & && || ;; newline) of stages (split at | |&)."""
    pipelines, pipe, stage = [], [], []
    for w, q in words + [(";", False)]:
        if w not in SEPARATORS:
            stage.append((w, q))
            continue
        if stage:
            pipe.append(stage)
        stage = []
        if w not in ("|", "|&"):
            if pipe:
                pipelines.append(pipe)
            pipe = []
    return pipelines


def _segments(cmd):
    """Shell words grouped into simple commands (split at ; & && | || and newlines)."""
    return [[w for w, _q in st] for pipe in _split(_shell_words(cmd)) for st in pipe]


def _command_index(seg):
    """Index of the command word in a simple command, skipping shell keywords, redirections and
    VAR=value assignments; None when nothing is left."""
    i = 0
    while i < len(seg) and (seg[i] in SHELL_KEYWORDS or REDIRECT.match(seg[i])
                            or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[i])):
        i += 2 if REDIRECT.match(seg[i]) else 1
    return i if i < len(seg) else None


ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=(.*)$", re.S)
# Options that hand a program or a config value to the tool they belong to.
EXEC_VALUE_FLAGS = {"-c", "--pre", "--hostname-bin", "--config-env", "--exec-path", "--upload-pack", "--receive-pack"}


def _value_forms(value):
    """The value, and the pieces of it a path can hide in (KEY=!path, a:b lists)."""
    value = value.lstrip("!")
    if re.match(r"(?i)^(?!file:)[a-z][a-z0-9+.-]*://", value):  # a URL is no path list: https://h/p must not split into //h/p (UNC)
        return [value]
    return [value] + [p for p in re.split(r"[=!:;,|\s]+", value) if p]


def indirect_exec_tokens(seg):
    """Words in one simple command that a tool can be told to run: the value of a VAR=value
    assignment, an attached option value (--opt=value, -cKEY=value), the argument of an option in
    EXEC_VALUE_FLAGS, and a !-prefixed word. A read-only tool's own arguments are not checked, but
    what it is configured to execute is."""
    out, prev = [], ""
    for t in seg:
        m = ASSIGN_RE.match(t)
        if m:
            out.extend(_value_forms(m.group(1)))
        elif t.startswith("--") and "=" in t:
            out.extend(_value_forms(t.split("=", 1)[1]))
        elif t.startswith("-c") and len(t) > 2:
            out.extend(_value_forms(t[2:]))
        elif prev in EXEC_VALUE_FLAGS:
            out.extend(_value_forms(t))
        if t.startswith("!"):
            out.extend(_value_forms(t))
        prev = t
    return out


def exec_suspect_tokens(cmd, depth=0, root=None, written=None):
    """Tokens that may be executed. Fail-closed: every token of a segment whose command word is
    not a known read-only tool, plus every token of a command that pipes/redirects into an interpreter.
    A path-qualified command word (./git, tools/cat) that names a file this session wrote is not a
    read-only tool, whatever its basename: READ_ONLY describes the tool, not a path that borrows its name."""
    segs = _segments(cmd)
    out = []
    interp_anywhere = False
    for seg in segs:
        out.extend(indirect_exec_tokens(seg))
        i = _command_index(seg)
        if i is None:
            continue
        word = posixpath.basename(_norm(seg[i]))
        if INTERPRETER_RE.match(re.sub(r"(?i)\.exe$", "", word).lower()) or word in WRAPPERS:
            interp_anywhere = True
        # A command word containing a separator is a path, not a PATH lookup: if it resolves to a
        # file this session wrote, the read-only exemption does not apply to it.
        runs_written = (written is not None and "/" in _norm(seg[i])
                        and any(path_key(p, root) in written for p in _placed(seg[i])))
        if runs_written or word not in READ_ONLY:
            out.extend(seg)
            if depth < 3:
                for j, t in enumerate(seg[:-1]):
                    if t in ("-c", "-Command"):
                        out.extend(exec_suspect_tokens(seg[j + 1], depth + 1, root, written))
    if interp_anywhere:
        out.extend(t for s in segs for t in s)
    return out


def _anchor_file(ledger_path):
    """Opt-in anchor (1.5.2): when FIELD_ANCHOR_DIR is set, the gate keeps the hash of the ledger's last record (and
    the one before it) in a file there, outside the project's .claude/state/. Point it at a directory the agent's
    tools cannot reach."""
    d = os.environ.get("FIELD_ANCHOR_DIR")
    if not d:
        return None
    key = hashlib.sha256(str(pathlib.Path(ledger_path).resolve()).casefold().encode()).hexdigest()[:16]
    return pathlib.Path(d) / (key + ".json")


def anchor_problem(ledger_path, last_hash):
    """Why the ledger, whose last record hashes to `last_hash` ("0"*64 when empty or missing), contradicts the
    anchor, else None. The anchor follows every append, so a deleted, emptied or truncated ledger no longer ends
    where the anchor says. One record of lag is tolerated (a crash between the append and the anchor write)."""
    af = _anchor_file(ledger_path)
    if af is None or not af.exists():
        return None
    a = json.loads(af.read_text(encoding="utf-8"))
    if last_hash in (a["hash"], a.get("prev")):
        return None
    return "the ledger no longer ends at the record the anchor holds (deleted, emptied or truncated)"


# ---- incremental ledger index (fix/gate-incremental-ledger) -------------------------------------------------
# The gate used to read the WHOLE ledger on every call: ledger_append for the last record's hash, and E5
# (session_written_exec) for every record. ~13 us per ledger line, so ~4 s of CPU at 300 000 lines, against a
# 10 s hook timeout that fails OPEN. Now the work is proportional to what was appended since the last call.
#
# What the old code checked, and what this keeps (nothing is relaxed):
#   - the whole ledger decodes as strict UTF-8                          -> UnicodeDecodeError, denies E0
#   - the last record is a JSON object with a "hash"                    -> exception, denies E0
#   - E5 only: every non-blank line is valid JSON                        -> ValueError, denies E0
#   - E5 only: the set of paths this session was allowed to write
# The old code did NOT verify the hash chain per call (verify-ledger.py does, offline); neither does this.
#
# A sidecar in the protected state directory remembers how far the ledger was verified. It is only a cache:
#   - missing, unparseable, wrong checksum/version/ledger, other file identity, file shorter than the offset,
#     or tail bytes before the offset changed: ignored, the whole ledger is verified from byte 0;
#   - each call re-hashes k random completed segments (k grows with the ledger, bounded: see _idx_sample) and
#     re-derives the E5/ask entries of the first of them, and compares with the sidecar; a mismatch discards
#     the sidecar and verifies from byte 0.
# A full verification that cannot finish inside the time budget persists its progress and denies E0
# ("being rebuilt"; the next call continues), instead of running into the hook timeout, which allows the call.
IDX_VERSION = 1
IDX_SEG_LINES = 512           # physical lines per checkpoint segment (re-derive one: ~10 ms; re-hash one: ~1.2 ms)
IDX_CHECK_MIN = 4             # completed segments re-hashed per call: at least this many (all of them if fewer) ...
IDX_CHECK_MAX = 32            # ... and at most this many, so the extra work per call is bounded (see _idx_sample)
IDX_TAIL = 4096               # bytes before the offset whose digest binds the sidecar to the ledger
IDX_PERSIST_BYTES = 128 * 1024  # persist the sidecar once this much new ledger was scanned (or after a rebuild)
IDX_MAX_SIDECAR = 256 * 1024 * 1024
EXEC_RULE = "E3-policy-executed"  # field-post.py's record; kept equal there by a test
ASK_RULE = "E3-policy"


class LedgerIndexBusy(RuntimeError):
    """Full verification of the ledger did not finish inside the time budget (progress was saved)."""


def _idx_pick(n):
    """Which completed segment to re-check on this call (0 <= result < n). A test patches this."""
    return int.from_bytes(os.urandom(4), "big") % n


def _idx_sample(n):
    """The completed segments (of n) to re-check on this call: k distinct indices, the first one drawn by _idx_pick.

        k = min(n, max(IDX_CHECK_MIN, ceil(sqrt(n))), IDX_CHECK_MAX)

    Every one of the k is re-hashed (its digest and line count against the sidecar); the first is also re-derived
    (its E5 / ask entries), as the single random segment was before. A changed byte inside a completed segment
    (an edit, a deleted line, invalid UTF-8, a line that is no longer JSON) changes that segment's digest, so it is
    noticed on the first call that draws it, and then the whole ledger is verified from byte 0.
    Detection: the k are distinct and uniform (rejection sampling over _idx_pick), drawn afresh on every call, so a
    call misses one damaged segment with probability 1 - k/n, and c calls in a row miss it with probability
    (1 - k/n)^c; the expected number of calls to notice it is n/k. With 512-line segments: 300 000 lines,
    n = 585, k = 25: n/k = 23.4 calls, 99 % within 106 (one segment per call, as before: 585 and 2 692);
    1 000 000 lines, n = 1 953, k = 32: n/k = 61, 99 % within 279 (one: 1 953 and 8 992). n <= IDX_CHECK_MIN:
    every segment, every call. Cost: one re-derivation (~10 ms) plus at most IDX_CHECK_MAX - 1 re-hashes (~1.2 ms
    each, ~37 ms) per call, measured on 400-byte records; a constant, so a call stays O(new events + k * segment).
    A test that patches _idx_pick to a constant gets that one segment (the draws repeat, so no second distinct
    index is found within the attempt bound); the other tests rely on that."""
    picks = [_idx_pick(n)]
    k = min(n, max(IDX_CHECK_MIN, math.isqrt(n - 1) + 1), IDX_CHECK_MAX)
    if k == n:
        return picks + [i for i in range(n) if i != picks[0]]
    for _ in range(8 * k):  # k < n here: expected draws are at most 1.61 k (computed for n < 5000); the bound
        # only stops a patched, non-random _idx_pick
        if len(picks) == k:
            break
        i = _idx_pick(n)
        if i not in picks:
            picks.append(i)
    return picks


def _idx_sidecar(ledger_path, root):
    base = pathlib.Path(root) / STATE_DIR if root is not None else pathlib.Path(ledger_path).parent
    tag = hashlib.sha256(os.path.abspath(str(ledger_path)).encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return base / f"field-ledger-{tag}.idx"


def _idx_new(ident):
    return {"id": ident, "off": 0, "n": 0, "cl": 0, "head": "", "tail": "", "bad": 0,
            "segs": [], "posts": {}, "asks": {}}


def _idx_pieces(tgt, chunk, line_off, seg_i):
    """Fold one physical ledger line (bytes without its \\n) into tgt, exactly as the old whole-file scans saw
    it: text.splitlines() pieces, blank pieces skipped (but counted), a piece that is not JSON recorded in
    tgt['bad'] (first one wins). UnicodeDecodeError propagates (the old read_text raised it)."""
    text = chunk.decode("utf-8")
    for piece in (text.splitlines() or [""]):
        tgt["n"] += 1
        if not piece.strip():
            continue
        try:
            rec = json.loads(piece)
        except (ValueError, RecursionError):
            if not tgt["bad"]:
                tgt["bad"] = tgt["n"]
            continue
        if not isinstance(rec, dict):
            continue
        if isinstance(rec.get("hash"), str):
            tgt["head"] = rec["hash"]
        sess = rec.get("session")
        if not isinstance(sess, str):
            continue
        if rec.get("decision") == "allow" and rec.get("tool") in FILE_TOOLS and isinstance(rec.get("path"), str):
            tgt["posts"].setdefault(sess, {}).setdefault(rec["path"], seg_i)
        tuid = rec.get("tool_use_id")
        if isinstance(tuid, str):
            kind = "x" if rec.get("rule") == EXEC_RULE else (
                "a" if rec.get("decision") == "ask" and rec.get("rule") == ASK_RULE else None)
            if kind and json.dumps(tuid)[1:-1] in piece:  # field-post.py's needle test, applied to the id itself
                tgt["asks"][json.dumps([sess, tuid])] = [kind, line_off]


def _idx_scan(fh, state, deadline, open_data=b""):
    """Verify and index the complete lines from state['off'] to EOF, advancing state line by line.
    open_data: the bytes of the open segment before state['off'] (its digest covers them too).
    Returns (rest_bytes, rest_offset): the unterminated tail, not part of state. Raises LedgerIndexBusy
    (state is consistent at the last complete line) when the deadline passes."""
    segh = hashlib.sha256()
    segh.update(open_data)
    fh.seek(state["off"])
    buf, base = b"", state["off"]
    while True:
        block = fh.read(1 << 20)
        if not block:
            break
        buf += block
        pos = 0
        while True:
            j = buf.find(b"\n", pos)
            if j < 0:
                break
            _idx_pieces(state, buf[pos:j], base + pos, len(state["segs"]))
            segh.update(buf[pos:j + 1])
            pos = j + 1
            state["cl"] += 1
            state["off"] = base + pos
            if state["cl"] % IDX_SEG_LINES == 0:
                state["segs"].append([state["off"], segh.hexdigest(), state["n"]])
                segh = hashlib.sha256()
        buf, base = buf[pos:], base + pos
        if deadline is not None and time.monotonic() > deadline:
            raise LedgerIndexBusy("ledger index is being rebuilt (%d bytes verified); the next call continues"
                                  % state["off"])
    return buf, base


def _idx_tail_digest(fh, off):
    start = max(0, off - IDX_TAIL)
    fh.seek(start)
    return hashlib.sha256(fh.read(off - start)).hexdigest()


def _idx_encode(state, ledger_path):
    meta = {"v": IDX_VERSION, "ledger": os.path.abspath(str(ledger_path)), "id": state["id"], "off": state["off"],
            "n": state["n"], "cl": state["cl"], "head": state["head"], "tail": state["tail"], "bad": state["bad"],
            "segs": state["segs"]}
    body = json.dumps({"posts": state["posts"], "asks": state["asks"]}, sort_keys=True).encode("utf-8")
    meta["psum"] = hashlib.sha256(body).hexdigest()
    meta["sum"] = hashlib.sha256(json.dumps(meta, sort_keys=True).encode("utf-8")).hexdigest()
    return json.dumps(meta, sort_keys=True).encode("utf-8") + b"\n" + body + b"\n"


def _idx_decode(raw, ledger_path):
    """The state a sidecar claims, or None if it is not a well-formed sidecar of this ledger."""
    try:
        head, _, body = raw.partition(b"\n")
        meta = json.loads(head)
        sums = meta.pop("sum")
        if sums != hashlib.sha256(json.dumps(meta, sort_keys=True).encode("utf-8")).hexdigest():
            return None
        body = body[:-1] if body.endswith(b"\n") else body
        if meta.get("psum") != hashlib.sha256(body).hexdigest() or meta.get("v") != IDX_VERSION:
            return None
        if meta.get("ledger") != os.path.abspath(str(ledger_path)):
            return None
        data = json.loads(body)
        st = {"id": meta["id"], "off": meta["off"], "n": meta["n"], "cl": meta["cl"], "head": meta["head"],
              "tail": meta["tail"], "bad": meta["bad"], "segs": meta["segs"],
              "posts": data["posts"], "asks": data["asks"]}
        ok = (isinstance(st["id"], list) and len(st["id"]) == 2 and all(type(x) is int for x in st["id"])
              and all(type(st[k]) is int and st[k] >= 0 for k in ("off", "n", "cl", "bad"))
              and isinstance(st["head"], str) and isinstance(st["tail"], str) and isinstance(st["segs"], list)
              and isinstance(st["posts"], dict) and isinstance(st["asks"], dict))
        if not ok or not 0 <= st["cl"] - len(st["segs"]) * IDX_SEG_LINES < IDX_SEG_LINES:
            return None  # the segments tile the first len(segs)*IDX_SEG_LINES lines; fewer than one more is open
        prev = 0
        for s in st["segs"]:
            if not (isinstance(s, list) and len(s) == 3 and type(s[0]) is int and type(s[2]) is int
                    and isinstance(s[1], str) and prev < s[0] <= st["off"]):
                return None
            prev = s[0]
        for d in st["posts"].values():
            if not isinstance(d, dict) or not all(type(v) is int and 0 <= v <= len(st["segs"]) for v in d.values()):
                return None
        for v in st["asks"].values():
            if not (isinstance(v, list) and len(v) == 2 and v[0] in ("a", "x") and type(v[1]) is int
                    and 0 <= v[1] < st["off"]):
                return None
        return st
    except Exception:
        return None


def _idx_load(side, ledger_path):
    try:
        if side.stat().st_size > IDX_MAX_SIDECAR:
            return None
        return _idx_decode(side.read_bytes(), ledger_path)
    except OSError:
        return None


def _idx_store(side, state, ledger_path):
    """Atomic: temp file in the same directory, then rename. A failure leaves the old sidecar (or none)."""
    tmp = side.with_name(side.name + f".{os.getpid()}.tmp")
    try:
        side.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(_idx_encode(state, ledger_path))
        for attempt in range(5):  # Windows: the rename fails while a reader (field-post.py) has the file open
            try:
                os.replace(tmp, side)
                return
            except PermissionError:
                time.sleep(0.01)
    except OSError:
        pass
    try:
        os.unlink(tmp)
    except OSError:
        pass


def _idx_matches(state, fh, st):
    """The sidecar describes this file: same identity, not shorter than the offset, same bytes just before it."""
    if state["id"] != [st.st_dev, st.st_ino] or st.st_size < state["off"]:
        return False
    return _idx_tail_digest(fh, state["off"]) == state["tail"]


def _idx_region_ok(state, data, start, seg_i, n_start, n_end, lines, digest=None):
    """The ledger bytes data = ledger[start:start+len(data)] (whole lines) agree with the sidecar: `lines` physical
    lines, the segment digest (completed segments), and the E5 / ask entries and the first bad piece the sidecar
    holds for them. Re-derives all of it from the bytes, so a sidecar edited to hide or invent an entry fails."""
    end = start + len(data)
    if data.count(b"\n") != lines or (data and not data.endswith(b"\n")):
        return False
    if digest is not None and hashlib.sha256(data).hexdigest() != digest:
        return False
    der = {"n": n_start, "bad": 0, "head": "", "posts": {}, "asks": {}}
    pos = 0
    while pos < len(data):
        j = data.index(b"\n", pos)
        _idx_pieces(der, data[pos:j], start + pos, seg_i)
        pos = j + 1
    if der["n"] != n_end:
        return False
    if der["head"] and der["head"] != state["head"] and end == state["off"]:
        return False
    if der["bad"]:
        if not state["bad"] or state["bad"] > der["bad"]:
            return False
    elif n_start < state["bad"] <= n_end:
        return False
    for sess, d in der["posts"].items():
        for path in d:
            seen = state["posts"].get(sess, {}).get(path)
            if seen is None or seen > seg_i:
                return False
    for sess, d in state["posts"].items():
        for path, seen in d.items():
            if seen == seg_i and path not in der["posts"].get(sess, {}):
                return False
    for key, (kind, off) in der["asks"].items():
        got = state["asks"].get(key)
        if got is None or got[1] < off or (got[1] < end and got != [kind, off]):
            return False
    for key, got in state["asks"].items():
        if start <= got[1] < end and der["asks"].get(key) != got:
            return False
    return True


def _idx_trusted(state, fh):
    """Check the sidecar's claims against the ledger: the open segment (every call: it holds the newest, and
    in practice the only, session writes E5 matters for) and k completed segments chosen at random (_idx_sample):
    all k re-hashed, the first also re-derived. Returns the open segment's bytes (the scan hashes on from them)
    or None if a claim is false."""
    segs = state["segs"]
    start, n_start = (segs[-1][0], segs[-1][2]) if segs else (0, 0)
    fh.seek(start)
    data = fh.read(state["off"] - start)
    if len(data) != state["off"] - start:
        return None
    if not _idx_region_ok(state, data, start, len(segs), n_start, state["n"], state["cl"] - len(segs) * IDX_SEG_LINES):
        return None
    for j, i in enumerate(_idx_sample(len(segs)) if segs else ()):
        s0, n0 = (segs[i - 1][0], segs[i - 1][2]) if i else (0, 0)
        fh.seek(s0)
        seg = fh.read(segs[i][0] - s0)
        if j == 0:
            if not _idx_region_ok(state, seg, s0, i, n0, segs[i][2], IDX_SEG_LINES, segs[i][1]):
                return None
        elif seg.count(b"\n") != IDX_SEG_LINES or hashlib.sha256(seg).hexdigest() != segs[i][1]:
            return None  # the bytes the sidecar indexed changed: everything it derived from them is in doubt
    return data


_VIEW = {}


def ledger_view(ledger_path, root=None, deadline=None):
    """Verified state of the ledger: dict(state, rest) with the complete lines in state and the
    unterminated tail (if any) folded into `rest`. Reads only what was appended since the last verification
    unless the sidecar is unusable. Raises what the old whole-file read raised (OSError, UnicodeDecodeError)
    and LedgerIndexBusy when a full verification cannot finish before `deadline` (a time.monotonic() value)."""
    ledger_path = pathlib.Path(ledger_path)
    try:
        st = ledger_path.stat()
    except FileNotFoundError:
        return {"state": _idx_new([0, 0]), "rest": None}
    ckey = (str(ledger_path), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    if _VIEW.get("key") == ckey:
        return _VIEW["view"]
    side = _idx_sidecar(ledger_path, root)
    ident = [st.st_dev, st.st_ino]
    with ledger_path.open("rb") as fh:
        state = _idx_load(side, ledger_path)
        open_data = b""
        if state is not None:
            try:
                open_data = _idx_trusted(state, fh) if _idx_matches(state, fh, st) else None
            except ValueError:  # bytes the sidecar vouched for do not decode: do not trust it; the rebuild decides
                open_data = None
            if open_data is None:
                state = None
        fresh = state is None
        if fresh:
            state, open_data = _idx_new(ident), b""
        start = state["off"]
        try:
            rest, rest_off = _idx_scan(fh, state, deadline, open_data)
        except LedgerIndexBusy:
            state["tail"] = _idx_tail_digest(fh, state["off"])
            _idx_store(side, state, ledger_path)
            raise
        except BaseException:
            # The ledger does not verify (invalid UTF-8, ...). Drop the sidecar so that the next call fails the same way
            # instead of trusting a stale prefix on the calls where the random re-check misses the damage.
            try:
                os.unlink(side)
            except OSError:
                pass
            raise
        state["tail"] = _idx_tail_digest(fh, state["off"])
        if fresh or state["off"] - start >= IDX_PERSIST_BYTES:
            _idx_store(side, state, ledger_path)
    ov = None
    if rest:
        ov = {"n": state["n"], "bad": 0, "head": "", "posts": {}, "asks": {}}
        _idx_pieces(ov, rest, rest_off, len(state["segs"]))
    view = {"state": state, "rest": ov}
    _VIEW.clear()
    _VIEW.update(key=ckey, view=view)
    return view


def session_written_paths(ledger_path, session, root=None, deadline=None):
    """Path keys this session was allowed to write via a file tool. Raises ValueError on an
    unreadable record, so the caller fails closed. Same result as the old whole-file scan."""
    if not isinstance(session, str):  # a non-string session id compares equal to non-string record values
        return _session_written_paths_full(ledger_path, session)
    if not pathlib.Path(ledger_path).exists():
        return set()
    view = ledger_view(ledger_path, root, deadline)
    state, ov = view["state"], view["rest"]
    bad = state["bad"] or (ov["bad"] if ov else 0)
    if bad:
        raise ValueError(f"ledger line {bad} is not valid JSON")
    out = set(state["posts"].get(session, ()))
    if ov:
        out.update(ov["posts"].get(session, ()))
    return out


def _session_written_paths_full(ledger_path, session):
    written = set()
    if not ledger_path.exists():
        return written
    for n, line in enumerate(ledger_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            raise ValueError(f"ledger line {n} is not valid JSON")
        if (isinstance(rec, dict) and rec.get("session") == session and rec.get("decision") == "allow"
                and rec.get("tool") in FILE_TOOLS and isinstance(rec.get("path"), str)):
            written.add(rec["path"])
    return written


def ledger_find_ask(ledger_path, root, session, tool_use_id):
    """field-post.py's lookup: 'duplicate', the newest matching ask record, or None, as a newest-first scan of
    the whole ledger would answer. Uses the sidecar for the verified prefix (read-only; no lock) and scans
    the bytes after its offset directly; any doubt about the sidecar scans the whole ledger. The sidecar is
    used only when the gate itself would use it: it matches the file (_idx_matches) AND its claims re-derive from
    the ledger (_idx_trusted: the open segment and k sampled segments). A hit is confirmed by reading the one
    line it names, for an executed record ('duplicate') as for an ask; a hit that does not confirm scans the
    whole ledger."""
    ledger_path = pathlib.Path(ledger_path)
    needle = json.dumps(tool_use_id)[1:-1]

    def judge(piece):
        if needle not in piece:
            return None
        try:
            rec = json.loads(piece)
        except ValueError:
            return None
        if not isinstance(rec, dict) or rec.get("tool_use_id") != tool_use_id or rec.get("session") != session:
            return None
        if rec.get("rule") == EXEC_RULE:
            return "duplicate"
        if rec.get("decision") == "ask" and rec.get("rule") == ASK_RULE:
            return rec
        return None

    def scan(text):
        for piece in reversed(text.splitlines()):
            r = judge(piece)
            if r is not None:
                return r
        return None

    off = 0
    state = None
    if isinstance(session, str):
        state = _idx_load(_idx_sidecar(ledger_path, root), ledger_path)
        try:
            with ledger_path.open("rb") as fh:
                if (state is not None and _idx_matches(state, fh, ledger_path.stat())
                        and _idx_trusted(state, fh) is not None):
                    off = state["off"]
                    fh.seek(off)
                    r = scan(fh.read().decode("utf-8"))
                    if r is not None:
                        return r
                    hit = state["asks"].get(json.dumps([session, tool_use_id]))
                    if hit is None:
                        return None
                    fh.seek(hit[1])
                    r = scan(fh.readline().decode("utf-8"))
                    if (hit[0] == "x" and r == "duplicate") or (hit[0] == "a" and isinstance(r, dict)):
                        return r
        except (OSError, ValueError):
            pass
    return scan(ledger_path.read_text(encoding="utf-8"))  # no usable sidecar, or it lied: the old full scan


def _ledger_last_hash(ledger_path):
    """The "hash" of the last record ("0"*64 for an empty ledger), reading only the end of the file. Raises what
    the old whole-file read raised for a last record that is not a JSON object with a hash."""
    size = ledger_path.stat().st_size
    if size == 0:
        return "0" * 64
    chunk = 8192
    with ledger_path.open("rb") as fh:
        while True:
            start = max(0, size - chunk)
            fh.seek(start)
            data = fh.read(size - start)
            if start > 0:
                j = data.find(b"\n")
                data = data[j + 1:] if j >= 0 else b""  # begin on a line boundary
            s = data.decode("utf-8").strip()
            if s or start == 0:
                lines = s.splitlines()
                return json.loads(lines[-1])["hash"] if lines else "0" * 64
            chunk *= 2


def ledger_append(ledger_path, record):
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    if not ledger_path.exists():
        # New ledgers are owner-only on POSIX (no-op on Windows). Existing files are left as they are.
        os.close(os.open(str(ledger_path), os.O_CREAT | os.O_WRONLY, 0o600))
    prev = _ledger_last_hash(ledger_path)
    problem = anchor_problem(ledger_path, prev)
    if problem:  # fail closed: main() turns this into an E0 deny. A human removes the anchor file to start over.
        raise RuntimeError(f"ledger rolled back ({problem}); fail-closed")
    record["prev_hash"] = prev
    body = json.dumps(record, sort_keys=True)
    record["hash"] = hashlib.sha256((prev + body).encode()).hexdigest()
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    af = _anchor_file(ledger_path)
    if af is not None:
        af.parent.mkdir(parents=True, exist_ok=True)
        tmp = af.with_name(af.name + ".tmp")
        tmp.write_text(json.dumps({"hash": record["hash"], "prev": prev}), encoding="utf-8")
        os.replace(tmp, af)


def gate_lock(root):
    """Exclusive lock held for the rest of this hook process, so parallel tool calls do not race
    on the call counter or the ledger chain. Released by the OS when the process exits."""
    path = root / LOCK_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+")
    if os.name == "nt":
        import msvcrt
        fh.seek(0)
        for _ in range(100):  # LK_LOCK itself retries ~10 times at 1 s; keep trying within the hook timeout
            try:
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                import time
                time.sleep(0.05)
        else:
            raise OSError("gate lock busy")
    else:
        import fcntl
        fcntl.flock(fh, fcntl.LOCK_EX)
    return fh


def emit_deny(rule, reason):
    # Exit 2 must survive a closed stdout or stderr (Claude Code gone, the hook timed out): any other exit is
    # non-blocking, and field-gate.sh would read it as "this Python never ran the gate" and retry.
    try:
        sys.stderr.write(f"FIELD DENY [{rule}]: {reason}\n")
        sys.stderr.flush()
    except Exception:
        pass
    try:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
              "permissionDecision": "deny", "permissionDecisionReason": f"[{rule}] {reason}"}}), flush=True)
    except Exception:
        try:  # point fd 1 at devnull so the exit-time flush of the unsent buffer cannot fail (exit 120)
            os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
        except OSError:
            pass
    sys.exit(2)


def emit_ask(ledger_path, event, rule, reason):
    """Record the verdict, then hand the call to the user's permission prompt (exit 0 + JSON on stdout).
    Exit 0 with nothing on stdout is an ALLOW, so if the JSON cannot be written the call is denied instead."""
    ledger_append(ledger_path, {**event, "decision": "ask", "rule": rule, "reason": reason})
    try:
        if sys.stdout is None:
            raise OSError("no stdout")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
              "permissionDecision": "ask", "permissionDecisionReason": f"[E3] {reason}"}}), flush=True)
    except Exception:
        deny(ledger_path, event, "E0", "could not deliver the ask verdict (stdout unusable); denied, fail-closed")
    sys.exit(0)


def deny(ledger_path, event, rule, reason):
    try:
        ledger_append(ledger_path, {**event, "decision": "deny", "rule": rule, "reason": reason})
    except Exception as exc:  # the deny must still reach Claude Code
        sys.stderr.write(f"FIELD ledger write failed: {exc!r}\n")
    emit_deny(rule, reason)


def _norm(value):
    return str(value or "").replace("\\", "/")


def string_leaves(value):
    """Every string inside a tool_input (dict/list values, recursively)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from string_leaves(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from string_leaves(v)


PS_COLON_PARAM = re.compile(r"^-([A-Za-z]{2,}):(.+)$")
# Parameters whose value is a path (PowerShell accepts any unique prefix: -Dest:, -Lit:). Other values (-Format:H:mm,
# -Pattern:a:b, -Value:x:y) are data and must not be read as drive-relative paths.
PS_PATH_PARAMS = ("path", "literalpath", "pspath", "destination", "filepath", "outfile", "name", "newname", "target",
                  "outputpath")
PS_TOKEN = re.compile(r"'([^']*)'|\"([^\"]*)\"|([^\s;|&(){}<>,'\"`=]+)")


def ps_tokens(cmd):
    """PowerShell text -> candidate path tokens. Deliberately crude: quoted strings whole, else
    runs of non-separator characters. E5 checks every one (no read-only allowlist)."""
    toks = [a or b or c for a, b, c in PS_TOKEN.findall(cmd or "")]
    # -Path:x, -LiteralPath:'x y', -Destination:x bind the value to the parameter with a colon (PR 15): the value is a
    # token of its own. The parameter name is letters only, so http://h:80 is not split.
    for tok in list(toks):
        m = PS_COLON_PARAM.match(tok)
        if m and any(full.startswith(m.group(1).lower()) for full in PS_PATH_PARAMS):
            toks.append(m.group(2))
    return toks


PS_FOLD = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
                         "\u201c": '"', "\u201d": '"', "\u201e": '"',
                         "\u2013": "-", "\u2014": "-", "\u2015": "-"})


def shell_command(tool, ti):
    """Command text of a shell tool. PowerShell: every string input, whatever its key."""
    if tool == "Bash":
        return str(ti.get("command", "") or "")
    # PowerShell: fold smart quotes/dashes to ASCII and drop escape backticks (`x -> x).
    return re.sub(r"`(.)", r"\1", " ".join(string_leaves(ti)).translate(PS_FOLD))


def text_tokens(text, depth=0):
    """ps_tokens plus, for every quoted string among them, the tokens a nested shell would see in
    it (sh -c 'rm x; true', -Command "..."), three levels deep. Unquoted tokens hold no separator,
    so only quoted strings recurse."""
    toks = ps_tokens(text)
    if depth < 3:
        for t in list(toks):
            if re.search(r"[\s;|&(){}<>,=]", t):
                toks += text_tokens(t, depth + 1)
    return toks


# Bash commands whose arguments E2 checks even when quoted or globbed, and which arguments:
# all non-flag arguments; the destination (last) only, sources too when the destination is a
# governance path; of= values; all arguments when an in-place flag (-i, -pi, --in-place) is present.
MUTATING = {"rm": "all", "rmdir": "all", "unlink": "all", "shred": "all", "mv": "all", "ln": "all",
            "tee": "all", "truncate": "all", "chmod": "all", "chown": "all", "chattr": "all",
            "cp": "dest", "install": "dest", "dd": "of", "sed": "inplace", "perl": "inplace",
            "touch": "all"}  # touch: the estate heartbeat stamp is a file whose mtime is the evidence
# Words that run another command given as their arguments (sudo -u root rm x, xargs rm, timeout 5 rm x).
E2_WRAPPERS = WRAPPERS | {"timeout", "xargs", "su", "doas", "ionice"}
# Shells that run a command string after -c (bash -c, bash -lc, su -c, pwsh -Command).
SHELL_C = re.compile(r"^(?:(?:ba|z|da|k)?sh|su|pwsh|powershell)$")
FIND_EXEC = {"-exec", "-execdir", "-ok", "-okdir"}
GLOB_CHARS = re.compile(r"[*?\[{]")


def _base(word):
    return re.sub(r"(?i)\.exe$", "", posixpath.basename(_norm(word))).lower()


def _xargs_mutating(stage):
    """True for an `xargs ... rm`-style stage: what the pipeline feeds it gets deleted or rewritten."""
    i = _command_index([w for w, _q in stage])
    return (i is not None and _base(stage[i][0]) == "xargs"
            and any(_base(w) in MUTATING or SHELL_C.match(_base(w)) or _base(w) == "eval" for w, _q in stage[i + 1:]))


def _interpreter_sink(stage):
    """True for a stage that runs what the pipeline feeds it (`... | sh`, `... | bash -s`, `... | python3`)."""
    i = _command_index([w for w, _q in stage])
    return i is not None and bool(SHELL_C.match(_base(stage[i][0])) or INTERPRETER_RE.match(_base(stage[i][0]))
                                  )


# cmd's command switch: /c /k /r, any case, Git Bash's //c (MSYS turns a leading // into one /). cmd takes the rest of
# the token as the command (`/c"echo x"`, `"/c echo x"`, `//cecho x`), so the switch is matched at the start of a word.
CMD_SWITCH = re.compile(r"^(?:/[A-Za-z](?::[A-Za-z0-9]+)?)*?/{1,2}[ckrCKR](.*)$", re.S)  # also bundled: /d/c, /s/c, /v:on/c
CMD_BUILTINS = {"del": "rm", "erase": "rm", "rd": "rmdir", "move": "mv", "ren": "mv",
                "rename": "mv", "copy": "cp", "xcopy": "cp"}


def _cmd_line(line):
    """The command line after cmd /c, as the Bash analysis can read it: cmd's `^` escape removed (field-m^anifest.yaml
    is field-manifest.yaml), backslashes as separators, and cmd's file commands renamed to their Bash twins at command
    position (del x -> rm x, so `del field-manifest.*` is judged like `rm field-manifest.*`)."""
    line = _norm(line.replace("^", "").replace('"', " ")).strip()  # a quote only splits words for cmd: del"x" is del x
    line = re.sub(r"[()&|]+", " & ", line)  # ( ) & | split commands whether or not spaces surround them
    # call x, start [/b] x, do x, else x, `if <condition> x` and a leading @ leave x at command position: read them as
    # command separators. rd/s/q (no spaces) is rd /s /q.
    line = re.sub(r"(?i)(?<![\w./-])(?:call|start(?:\s+/\w+(?::\S+)?)*|do|else)\s+"
                  r"|(?<![\w./-])if\s+(?:/i\s+)?(?:not\s+)?(?:exist\s+\S+|defined\s+\S+|errorlevel\s+\d+|\S+==\S+)\s+",
                  "& ", line).replace("@", "")
    return re.sub(r"(?i)(^|[&|;(]\s*)(del|erase|rd|rmdir|move|ren|rename|copy|xcopy)(?=[\s/]|$)",
                  lambda m: m.group(1) + CMD_BUILTINS.get(m.group(2).lower(), "rmdir") + " ", line)


def cmd_payload(words):
    """The command line cmd runs, from the words after the cmd command word: everything from the first /c, /k or /r
    switch (the rest of that word included), else None."""
    for n, w in enumerate(words):
        m = CMD_SWITCH.match(w)
        if m:
            return _cmd_line(" ".join([m.group(1)] + list(words[n + 1:])))
    return None


BACKSLASH = chr(92)


def _lines_of(word):
    """A quoted word as lines: real newlines and a literal backslash-n (printf 'rd x\n') both end a line."""
    return word.replace(BACKSLASH + "n", "\n").replace(BACKSLASH + "r", "\n").split("\n")


def cmd_stdin_lines(cmd):
    """When the command line runs a cmd at all (`echo "rd /s /q .claude" | cmd /k`, `cmd <<< "..."`, `cmd <<EOF`),
    cmd may read command lines from stdin whatever its switches (/k keeps reading): every piece of the text is a
    candidate cmd line: each quoted or spaced word (split at newlines), each stage, and each stage without its first
    word (`echo rd x | cmd`: the producer is not part of the line). Returns those lines read as cmd lines (_cmd_line);
    [] when no cmd runs. An over-approximation that only matters when such a line touches a protected path."""
    try:
        stages = [st for pipe in _split(_shell_words(cmd)) for st in pipe]
    except ValueError:
        return []
    runs_cmd = False
    for st in stages:
        i = _command_index([w for w, _q in st])
        if i is not None and _base(st[i][0]) == "cmd":
            runs_cmd = True
    if not runs_cmd:
        return []
    lines = []
    for st in stages:
        words = [w for w, _q in st]
        for w, q in st:
            if q or " " in w:
                lines += _lines_of(w)
        lines += [" ".join(words), " ".join(words[1:])]
    return [_cmd_line(ln) for ln in dict.fromkeys(lines) if ln.strip()]


def _stage_marks(stage, i, hits):
    """For one simple command: {argument index: quoted-glob-counts} of the words E2 must check even
    when quoted or globbed, and the nested command strings (sh -c '...', eval ..., su -c) to analyse
    as commands. Scans past wrappers (sudo -u root rm x) to the real command."""
    marked, nested = {}, []
    span = range(i, len(stage)) if _base(stage[i][0]) in E2_WRAPPERS else [i]
    for k in span:
        b = _base(stage[k][0])
        rest = list(range(k + 1, len(stage)))
        args = [j for j in rest if not stage[j][0].startswith("-") or stage[j][0] == "-"]
        if b in MUTATING:
            rule = MUTATING[b]
            if rule == "all":
                sel = args
            elif rule == "dest":
                sel = args[-1:]
                if sel and hits(stage[sel[0]][0]):
                    sel = args
            elif rule == "of":
                sel = [j for j in rest if stage[j][0].startswith("of=")]
            else:  # inplace
                sel = args if any(re.match(r"^-[a-zA-Z]*i|^--in-place", stage[j][0]) for j in rest) else []
            marked.update((j, False) for j in sel)
            break
        if b == "cmd":  # cmd [/d /s /v:on] /c <command line> (PR 15)
            payload = cmd_payload([stage[j][0] for j in rest])
            if payload is not None:
                nested.append(payload)
            break
        if SHELL_C.match(b):
            nested += [stage[j + 1][0] for j in rest[:-1]
                       if re.match(r"^-[a-zA-Z]*c$", stage[j][0]) or stage[j][0] == "-Command"]
            break
        if b == "eval":
            nested.append(" ".join(stage[j][0] for j in rest))
            break
        if b == "find":  # find matches its own patterns: a quoted '*.yaml' counts as a glob here
            fw = [stage[j][0] for j in rest]
            if "-delete" in fw or any(w in FIND_EXEC and n + 1 < len(fw) and _base(fw[n + 1]) in MUTATING
                                      for n, w in enumerate(fw)):
                marked.update((j, True) for j in rest)
            break
    return marked, nested


def bash_e2_words(cmd, root, hits, depth=0):
    """(plain, globs) for a Bash command. plain: every unquoted word (a governance file named bare
    anywhere in the command is denied, as 1.2.2 did for the command's last word), plus quoted words
    that are arguments of a mutating command (MUTATING), redirect targets, fed to `xargs rm`, or part
    of a command string a shell, eval or wrapper runs (re-analysed, three levels). globs: words in
    those positions the shell (or find/xargs) would expand; `ls *` and `grep "x" f` yield none.
    `hits(word)` says whether a word names a governance path (cp/install sources count only when
    the destination does). When shlex cannot parse the text, crude tokens, no globs."""
    try:
        words = _shell_words(cmd)
    except ValueError:
        return ps_tokens(cmd), []
    plain, globs = [], []
    if depth == 0:
        for ln in cmd_stdin_lines(cmd):
            p, g = bash_e2_words(ln, root, hits, depth + 1)
            plain += p
            globs += g
    for pipe in _split(words):
        xargs_mut = any(_xargs_mutating(st) for st in pipe)
        sink = any(_interpreter_sink(st) for st in pipe)  # echo "rm x" | sh: upstream quoted text is a command
        for stage in pipe:
            plain += [w for w, q in stage if not q]
            marked = {j + 1: False for j, (w, _q) in enumerate(stage[:-1]) if REDIRECT.match(w)}
            i = _command_index([w for w, _q in stage])
            if i is not None:
                m, nested = _stage_marks(stage, i, hits)
                marked.update(m)
                if sink and not _interpreter_sink(stage):
                    nested += [w for w, q in stage if q]
                for n in nested:
                    if depth < 3:
                        p, g = bash_e2_words(n, root, hits, depth + 1)
                    else:  # beyond the cap: every word of the rest counts, a protected word or glob anywhere denies
                        p = ps_tokens(n)
                        g = [x for x in p if GLOB_CHARS.search(x)]
                    plain += p
                    globs += g
                if xargs_mut:
                    marked.update((j, True) for j in range(len(stage))
                                  if j != i and not stage[j][0].startswith("-") and j not in marked)
            for j, quoted_glob_ok in marked.items():
                w, q = stage[j]
                w = re.sub(r"^of=", "", w)
                plain.append(w)
                if GLOB_CHARS.search(w) and (not q or quoted_glob_ok):
                    globs.append(w)
    return plain, globs


def ps_as_bash(cmd):
    """PowerShell text for the Bash analysis: backslashes as separators, { } script blocks as command separators
    (`if ($x) { cmd /c "..." }` has cmd at command position, like `& { ... }`), ( ) $( ) @( ) groups too, at any depth."""
    keep = "\ue001"  # a backslash-quote is an escaped quote in a native command's argument, not a path separator
    text = _norm(cmd.replace(chr(92) + chr(34), keep)).replace(keep, chr(92) + chr(34))
    return re.sub(r"[(){}]", " ; ", text)


def e2_targets(tool, ti, root, hits):
    """(targets, globs). targets: the strings E2's regexes run on: the target path (file tools); the
    whole command plus the words bash_e2_words selects (Bash); the whole text and every token,
    quoted strings re-tokenised (PowerShell, which has no parser); every string input and its tokens
    (other tools). Each path-like one is matched in normalised absolute and root-relative form as
    well (_path_forms). globs: shell words to expand against the governance paths (shell tools only;
    PowerShell when a mutating cmdlet or a redirect is present)."""
    if tool in FILE_TOOLS:
        return _path_forms(ti.get("file_path") or ti.get("notebook_path") or "", root, force=True), []
    out, toks, globs = [], [], []
    if tool == "Bash":
        cmd = shell_command(tool, ti)
        out.append(_norm(cmd))
        toks, globs = bash_e2_words(cmd, root, hits)
    elif tool == "PowerShell":
        cmd = shell_command(tool, ti)
        out.append(_norm(cmd))
        toks = text_tokens(cmd)
        if "^" in cmd and re.search(r"(?i)\bcmd(?:\.exe)?\b", cmd):  # cmd's ^ escape: the OS sees the text without it
            toks += text_tokens(cmd.replace("^", ""))
        if ">" in cmd or any(t.casefold() in PS_MUTATING for t in toks):
            globs = [t for t in ps_tokens(cmd) if GLOB_CHARS.search(t) and not re.search(r"\s", t)]
        if re.search(r"(?i)\bcmd(?:\.exe)?\b", cmd):  # a cmd line inside the text: its words and globs, read as Bash (PR 15)
            p, g = bash_e2_words(ps_as_bash(cmd), root, hits)
            toks += p
            globs += g
    else:  # MCP and other tools
        for v in string_leaves(ti):
            out.append(_norm(v).strip())
            toks += text_tokens(v)
    if tool in SHELL_TOOLS:
        toks, globs = (list(dict.fromkeys(p for t in dict.fromkeys(ts) for p in _placed(t))) for ts in (toks, globs))
    for t in dict.fromkeys(toks):  # de-duplicated, order kept
        out += _path_forms(t, root)
    return out, globs


PS_MUTATING = set(MUTATING) | {"remove-item", "del", "erase", "rd", "ri", "move-item", "mi", "move",
                               "copy-item", "copy", "cpi", "rename-item", "ren", "rni", "set-content", "sc",
                               "add-content", "ac", "out-file", "clear-content", "clc", "new-item", "ni",
                               "tee-object", "set-itemproperty", "robocopy", "xcopy", "cmd"}


def state_dir_rules(flag, root):
    """(regex, label) pairs protecting the project's .claude/state/ directory and everything in it,
    in absolute and root-relative form, except the kill sentinel (/field kill creates it; E1 stops
    its removal) and the skill's field.json state file. ~/.claude/state of another root is not it."""
    abs_state, _rootn = _abs_norm(STATE_DIR, root)
    exempt = [r"field\.json"]
    k, _ = _abs_norm(flag, root)
    if k.startswith(abs_state + "/"):
        exempt.append(re.escape(k[len(abs_state) + 1:]))
    tail = r"(?:/(?!(?:%s)$)|$)" % "|".join(exempt)
    pre = r"(?:-[A-Za-z]+:)?"  # a PowerShell colon-bound parameter prefix: -Path:.claude/state/x
    return [("^" + pre + re.escape(abs_state) + tail, "the state directory"),
            ("^" + pre + re.escape(STATE_DIR) + tail, "the state directory")]


def _lean(pat):
    """Drop a leading '.*': a no-op under re.search that makes a miss quadratic in the text length."""
    return pat[2:] if pat.startswith(".*") and pat[2:3] not in ("?", "*", "+", "{") else pat


def _brace_expand(tok, limit=1024):
    """Shell {a,b} expansion, nested, capped at `limit` results."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", tok)
    if not m:
        return [tok]
    out = []
    for alt in m.group(1).split(","):
        out += _brace_expand(tok[:m.start()] + alt + tok[m.end():], limit)
    return out[:limit]


def glob_hit(tok, names, root):
    """Label of the first concrete governance path a shell glob token would expand to. Component-
    wise fnmatch of the normalised absolute forms: '*' does not cross '/' and, like the shell, does
    not match a leading dot. Only for shell words: a '*' inside MCP file content is not a glob."""
    for pat in _brace_expand(tok):
        p, _ = _abs_norm(pat, root)
        pc = p.casefold().split("/")
        for name, label in names:
            nc = name.casefold().split("/")
            if len(nc) == len(pc) and all(fnmatch.fnmatchcase(a, b) and not (a.startswith(".") and b[:1] in "*?")
                                           for a, b in zip(nc, pc)):
                return label
    return None


def _find_wipes(seg, i):
    """True for `find <dirs> ... -delete` or `-exec rm` with no name/path filter: every file under
    the start directories goes. With a filter, the glob check covers a governance name."""
    rest = seg[i + 1:]
    deletes = "-delete" in rest or any(w in FIND_EXEC and n + 1 < len(rest) and _base(rest[n + 1]) in MUTATING
                                       for n, w in enumerate(rest))
    return deletes and not any(w in ("-name", "-iname", "-path", "-ipath", "-regex", "-iregex") for w in rest)


# Label for text the wipe check cannot read to the end (nested deeper than three levels) that names a
# removal verb or a protected path: denied, not allowed (fail closed).
BEYOND = "a command line nested more than three levels deep that names a removal or a protected path (not analysed, so denied)"
RISKY = re.compile(r"(?i)(?<![A-Za-z0-9_-])(?:rm|rmdir|rd|del|erase|unlink|shred|mv|move|ren|rename|remove-item|ri|robocopy|format)(?![A-Za-z0-9_-])"
                   r"|-delete|field-manifest|hooks[.]json|[.]claude|settings(?:[.]local)?[.]json|ESTATE_KILL|field-ledger")


def _risky(text):
    """True when text holds a removal verb or a built-in protected name: the text a fail-closed check must not wave through."""
    return bool(RISKY.search(_norm(text)))


def dir_wipe_target(cmd, root, guard=(), depth=0):
    """Label of an argument of a Bash rm/rmdir/mv/shred/unlink (or an unfiltered find -delete) that
    is the project directory, one of its parents or the .claude/ directory (where the state and
    settings live) or a directory in `guard` ((absolute path, label) pairs), else None. Follows bash -c / sh -c /
    -Command payloads, cmd payloads and cmd reading stdin, three levels deep. An accident guard, not a security
    boundary: it reads text, not the process the command becomes (see the known-bypass register in the README)."""
    rootn, _win = _root_norm(root)
    try:
        segs = _segments(cmd)
    except ValueError:  # unbalanced quotes: the E5 tokenisation already denies the call (E0, fail closed)
        return None
    if depth == 0:  # cmd reading its lines from a pipe, here-string or here-document
        for ln in cmd_stdin_lines(cmd):
            hit = dir_wipe_target(ln, root, guard, 1)
            if hit:
                return hit
    for seg in segs:
        i = _command_index(seg)
        if i is None:
            continue
        b = _base(seg[i])
        if b == "cmd":  # cmd /c "rd /s /q .claude" wipes like rmdir/rm -r (PR 15)
            payload = cmd_payload(seg[i + 1:])
            if payload is not None and depth >= 3:
                if _risky(payload):
                    return BEYOND
            elif payload is not None:
                hit = dir_wipe_target(payload, root, guard, depth + 1)
                if hit:
                    return hit
        if SHELL_C.match(b):  # bash -c 'rm -r .claude', sh -c, pwsh -Command: judge the payload like top level
            for n, w in enumerate(seg[i + 1:-1]):
                if re.match(r"^-[a-zA-Z]*c$", w) or w == "-Command":
                    payload = seg[i + 2 + n]
                    if depth >= 3:
                        if _risky(payload):
                            return BEYOND
                        continue
                    hit = dir_wipe_target(payload, root, guard, depth + 1)
                    if hit:
                        return hit
        if b not in DESTRUCTIVE and not (b == "find" and _find_wipes(seg, i)):
            continue
        args = [x for x in seg[i + 1:] if not x.startswith("-")]
        if b == "mv" and len(args) >= 2:  # mv x . moves x: the last argument is the destination, not removed
            args = args[:-1]
        for t in seg[i + 1:]:
            if t.startswith("-"):
                if b == "find":
                    break  # find's options start here; the start directories came before
                continue
            if b == "mv" and t not in args:
                continue
            for a in (_abs_norm(p, root)[0] for p in _placed(t)):
                if a == rootn + "/.claude":
                    return "the .claude directory"
                if a == rootn or rootn.startswith(a.rstrip("/") + "/"):
                    return "the project directory"
                for g, label in guard:
                    if a == g or g.startswith(a.rstrip("/") + "/"):
                        return label
    return None


# PowerShell code that is a string until it runs: iex / Invoke-Expression, [scriptblock]::Create, & ("..."), & $x
PS_EVAL = re.compile(r"(?i)(?<![\w-])(?:iex|invoke-expression)(?![\w-])|\[scriptblock\]::create"
                     r"|(?:^|[;|&({\s])&\s*[(\"'$]")


def unreadable_input(cmd):
    """Reason when the command hands a shell its commands in a form the gate cannot read: cmd reading a file
    (`cmd < script.bat`) or an encoded PowerShell command (-EncodedCommand / -enc). Denied outright (fail closed)."""
    if re.search(r"(?i)\b(?:powershell|pwsh)(?:[.]exe)?\b[^|;&]*\s-(?:e|ec|enc|encodedcommand)\b", cmd):
        return "an encoded PowerShell command the gate cannot read"
    if PS_EVAL.search(cmd) and _risky(cmd):  # a string run as code (also built by concatenation): unreadable
        return "a PowerShell string evaluated as code (iex, [scriptblock]::Create, & (...)) in a line that names a removal or a protected path"
    try:
        stages = [st for pipe in _split(_shell_words(cmd)) for st in pipe]
    except ValueError:
        return None
    for st in stages:
        words = [w for w, _q in st]
        i = _command_index(words)
        if i is not None and _base(words[i]) == "cmd" and "<" in words[i + 1:]                 and words[words.index("<", i + 1) + 1:][:1] not in (["/dev/null"], ["nul"], ["NUL"]):
            return "cmd reading its commands from a file or process the gate cannot see"
    return None


def shell_pattern_hit(tool, cmd, globs, names, root, guard=()):
    """E2 reason when one of the selected glob/brace words expands to a governance path, or (Bash)
    when rm/rmdir/mv/shred/unlink is aimed at the project directory, a parent or .claude/; else None."""
    for w in dict.fromkeys(globs):
        hit = glob_hit(w, names, root)
        if hit:
            return f"shell glob/brace pattern expands to {hit}"
    if tool in ("Bash", "PowerShell"):
        why = unreadable_input(cmd)
        if why:
            return why
    hit = dir_wipe_target(cmd, root, guard) if tool == "Bash" else None
    if not hit and tool == "PowerShell":  # PowerShell text reads as a Bash line well enough: cmd /c "..." and rm/mv/rmdir -r
        hit = dir_wipe_target(ps_as_bash(cmd), root, guard)
    return f"destructive command aimed at {hit}" if hit else None


def governed_registry_dir():
    """Directory holding the out-of-project governed markers, outside every project's .claude/state/."""
    d = os.environ.get("FIELD_GOVERNED_DIR")
    return pathlib.Path(os.path.expanduser(d)) if d else pathlib.Path.home() / ".claude" / "state" / GOVERNED_DIRNAME


def _governed_marker(root):
    key = hashlib.sha256(str(pathlib.Path(root).resolve()).casefold().encode()).hexdigest()[:16]
    return governed_registry_dir() / (key + ".json")


def register_governed(root):
    """Record that `root` is governed, outside the project. Best effort: an unwritable registry leaves the
    in-project artefacts as the only record (the 2.1.0 behaviour), it never blocks a call."""
    try:
        m = _governed_marker(root)
        if not m.exists():
            m.parent.mkdir(parents=True, exist_ok=True)
            m.write_text(json.dumps({"root": str(pathlib.Path(root).resolve()),
                                     "first_seen": datetime.datetime.now(datetime.timezone.utc).isoformat()}),
                         encoding="utf-8")
    except OSError:
        pass


def governed_by(root):
    """Why governance is expected without a manifest, else None: FIELD_MANIFEST is set, or .claude/state/
    holds a FIELD artefact. A project that never ran the gate has neither and stays ungoverned."""
    if os.environ.get("FIELD_MANIFEST"):
        return "FIELD_MANIFEST is set"
    try:
        if present(_governed_marker(root)):
            return "this project is registered as governed outside the project"
    except OSError:
        pass
    for name in STATE_ARTEFACTS:
        if present(root / STATE_DIR / name):
            return f".claude/state/{name} exists"
    return None


def make_event(inp, root, store_source):
    """The fields every ledger record of this call carries."""
    tool, ti = inp.get("tool_name", ""), inp.get("tool_input", {}) or {}
    event = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "session": inp.get("session_id", "unknown"), "tool": tool,
             "tool_use_id": inp.get("tool_use_id"),
             "permission_mode": inp.get("permission_mode"),
             "input_digest": hashlib.sha256(json.dumps(ti, sort_keys=True).encode()).hexdigest()[:16],
             "store_source": store_source}
    if tool in FILE_TOOLS:
        event["path"] = path_key(ti.get("file_path") or ti.get("notebook_path") or "", root)
    return event


def early_deny(inp, root, manifest, rule, reason):
    """Deny before the manifest has been enforced (kill sentinel; governed project with no manifest). The ledger
    is the manifest's when it parsed, else the default one; the record is written under the gate lock."""
    ledger_path, store_source = resolve_store(manifest if isinstance(manifest, dict) else None, root)
    try:
        event = make_event(inp, root, store_source)
    except Exception:  # a malformed tool_input must not turn the deny into an allow
        event = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "tool": "unknown"}
    try:
        _lock = gate_lock(root)  # noqa: F841  (held until exit)
    except Exception:
        pass
    deny(ledger_path, event, rule, reason)


# Words that run code handed to them as text: E2 reads the whole command for protected names when one is present.
E2_CODE_RUNNERS = re.compile(r"^(?:py|awk|gawk|mawk|lua|tclsh|osascript|eval|cmd)$")
CODE_FALLBACK = re.compile(
    r"(?i)(?<![\w-])(?:py|python|node|perl|ruby|php|deno|bun|pwsh|powershell|sh|bash|zsh|dash|ksh|awk|lua|eval)")


def _runs_code_word(word):
    b = _base(word)
    return bool(INTERPRETER_RE.match(b) or SHELL_C.match(b) or E2_CODE_RUNNERS.match(b))


GIT_FILE_OPS = {"rm", "mv", "checkout", "restore", "reset", "update-index", "stash", "clean"}


def git_untracked_wipe(cmd):
    """True for `git clean` and `git stash -u/-a/--include-untracked/--all`: they remove untracked files (an
    untracked manifest or state directory) without naming them."""
    try:
        segs = _segments(cmd)
    except ValueError:
        return False
    for seg in segs:
        for k, w in enumerate(seg):
            if _base(w) != "git":
                continue
            rest = seg[k + 1:]
            if "clean" in rest:
                return True
            if "stash" in rest:
                short, long_ = _flags(rest[rest.index("stash") + 1:])
                if short & {"u", "a"} or {"include-untracked", "all"} & long_:
                    return True
    return False


def runs_code(cmd):
    """True when a Bash command invokes an interpreter or evaluates a code string: python -c, node -e, perl -e,
    ruby -e, php -r, sh -c, awk, eval, also behind a wrapper (sudo -u root python3 ...). Unparseable text counts
    when it contains such a word."""
    try:
        words = _shell_words(cmd)
    except ValueError:
        return bool(CODE_FALLBACK.search(cmd or ""))
    for pipe in _split(words):
        for stage in pipe:
            ws = [w for w, _q in stage]
            i = _command_index(ws)
            if i is None:
                continue
            if _base(ws[i]) == "git" and GIT_FILE_OPS & set(ws[i + 1:]):
                return True  # git rm "field-manifest.yaml": a quoted name is not an E2 word for git
            if _runs_code_word(ws[i]) or (_base(ws[i]) in E2_WRAPPERS and any(_runs_code_word(w) for w in ws[i + 1:])):
                return True
    return False


def cwd_rel(cwd, root):
    """The hook input's cwd: '' for the project root itself and for no cwd, relative to the root for a directory inside
    the project, absolute for one outside it. The shell's directory persists between calls, so `cd .claude` in one call
    and `rm -r state` in the next must still read as .claude/state."""
    if not cwd or not isinstance(cwd, str):
        return ""
    a, rootn = _abs_norm(cwd, root)
    if a == rootn:
        return ""
    return a[len(rootn) + 1:] if a.startswith(rootn + "/") else a


CD_WORDS = {"cd", "pushd", "chdir", "set-location", "push-location", "sl"}


def cd_dirs(cmd, starts, root, depth=0):
    """Directories a shell command may run in besides the project root, relative to it or absolute: `starts` (the shell's
    directory when the call began, see cwd_rel) and where every `cd` leads, also inside sh -c / eval strings. Each `cd`
    is read from where the ones before it lead AND from the start directories, because an earlier one may not have held:
    it failed, ran in a subshell, was undone (cd -, popd), or could not be read ($VAR, $(...): those are skipped).
    Stops above MAX_SHELL_DIRS; the caller denies such a command."""
    rootn, win = _root_norm(root)
    starts = dict.fromkeys(["", *starts])
    here, seen = starts, dict(starts)
    try:
        stages = [st for pipe in _split(_shell_words(cmd)) for st in pipe]
    except ValueError:
        stages = []
    for stage in stages:
        i = _command_index([w for w, _q in stage])
        if i is None:
            continue
        if depth < 3:
            for nested in _stage_marks(stage, i, lambda _w: False)[1]:
                seen.update(dict.fromkeys(cd_dirs(nested, [*starts, *here], root, depth + 1)))
        while _base(stage[i][0]) in ("command", "builtin") and i + 1 < len(stage):
            i += 1
        args = [w for w, _q in stage[i + 1:] if not w.startswith("-")]
        if _base(stage[i][0]) not in CD_WORDS or not args or re.search(r"\$| ; ", args[0]):  # " ; ": see _shell_words
            continue
        target, there = _norm(os.path.expanduser(args[0])), {}
        for d in {**starts, **here}:
            step = _join(d, target)
            if len(step) > 4096:  # longer than a path can be: this `cd` fails
                continue
            flat = posixpath.normpath(step)
            there[flat] = None
            # Through a link there are two readings of `..`: `cd ..` returns to the link's parent, but `rm ../x` and
            # cd -P start from where the link points. Keep that directory as well when it is another one.
            spelled = posixpath.normpath(_join(rootn, flat))
            for real in (_abs_norm(step, root)[0], _abs_norm(flat, root)[0]):
                if real != (spelled.casefold() if win else spelled):
                    there[real] = None
        here = there
        seen.update(here)
        if len(seen) > MAX_SHELL_DIRS + 2:
            break
    return [d for d in seen if d not in ("", ".")]


def _flags(args):
    """(single-letter flags, long-option names) among a command's arguments; stops at `--`."""
    short, long_ = set(), set()
    for a in args:
        if a == "--":
            break
        if a.startswith("--"):
            long_.add(a[2:].split("=", 1)[0])
        elif re.match(r"^-[A-Za-z]+$", a):
            short.update(a[1:])
    return short, long_


def _long_is(names, full, minimum=1):
    """True when one of the long-option names is `full` or an abbreviation of it that getopt would accept."""
    return any(n and len(n) >= minimum and full.startswith(n) for n in names)


def e3_variants(cmd, depth=0):
    """Canonical spellings of the rm and git push commands in a shell command, for E3 to match beside the
    text itself: rm with a recursive flag (-r -R --recursive) and a force flag (-f --force), however spelled or
    ordered, reads `rm -rf ARGS`; git push with -f, --force, --force-with-lease, --force-if-includes or a
    +refspec reads `git push --force ARGS`. Command strings given to sh -c / eval are read too."""
    try:
        words = _shell_words(cmd)
    except ValueError:
        words = [(t, False) for t in re.findall(r"\S+", cmd or "")]
    out = []
    for pipe in _split(words):
        for stage in pipe:
            ws = [w for w, _q in stage]
            for k, w in enumerate(ws):
                b = _base(w)
                rest = ws[k + 1:]
                if b == "rm":
                    short, long_ = _flags(rest)
                    if (short & {"r", "R"} or _long_is(long_, "recursive")) and ("f" in short or _long_is(long_, "force")):
                        out.append("rm -rf " + " ".join(a for a in rest if not a.startswith("-")))
                elif b == "git" and "push" in rest:
                    after = rest[rest.index("push") + 1:]
                    short, long_ = _flags(after)
                    if ("f" in short or "d" in short or _long_is(long_, "force", 2) or "delete" in long_
                            or any(n.startswith("force-") for n in long_)
                            or any(a[:1] in "+:" and len(a) > 1 for a in after if not a.startswith("-"))):
                        out.append("git push --force " + " ".join(a.lstrip("+:") for a in after if not a.startswith("-")))
            i = _command_index(ws)
            if i is not None and depth < 3:
                _marked, nested = _stage_marks(stage, i, lambda _w: False)
                for n in nested:
                    out += e3_variants(n, depth + 1)
    return out


_T0 = 0.0


def _overdue():
    return time.monotonic() - _T0 > TIME_BUDGET_S


def enforce(inp, manifest, root, ledger_path, store_source):
    global _T0, _SHELL_DIRS
    _T0 = time.monotonic()  # after the gate lock: time waiting for parallel calls is not ours
    tool = inp.get("tool_name", "")
    ti = inp.get("tool_input", {}) or {}
    session = inp.get("session_id", "unknown")
    event = make_event(inp, root, store_source)

    if manifest.get("_unparsed"):
        deny(ledger_path, event, "E0", f"manifest unreadable ({manifest['_unparsed']}); fail-closed")
    enf = manifest.get("enforcement") or {}
    if not isinstance(enf, dict):
        deny(ledger_path, event, "E0", "enforcement section is not a mapping; fail-closed")

    # E1 kill switch: sentinel file (endpoint when method is `file`, else the default).
    flag, _flag_source, err = kill_switch_path(enf, root)
    if err:
        deny(ledger_path, event, "E0", f"{err}; fail-closed")
    if flag.exists():
        # path_key, not the raw path: an absolute sentinel path would put a username in the ledger.
        deny(ledger_path, event, "E1", f"kill switch tripped ({path_key(flag, root)}); all tool calls halted")
    # E1, estate form: the file a host watcher keeps in step with the estate kill switch (ADR-0072).
    estate, stamp, max_age, err = estate_sentinel(enf, root)
    if err:
        deny(ledger_path, event, "E0", f"{err}; fail-closed")
    if estate is not None:
        if present(estate):
            deny(ledger_path, event, "E1",
                 f"estate kill sentinel present ({path_key(estate, root)}); all tool calls halted")
        if max_age is not None:
            try:
                age = time.time() - stamp.stat().st_mtime
            except OSError:
                deny(ledger_path, event, "E1",
                     f"estate heartbeat stamp missing ({path_key(stamp, root)}); the watcher is not running; "
                     "all tool calls halted")
            if age > max_age or age < -FUTURE_SKEW_S:
                deny(ledger_path, event, "E1",
                     f"estate heartbeat stale (stamp older than {max_age} s or dated in the future); "
                     "the watcher is not running; all tool calls halted")

    # Size cap: E2/E3/E5 scan the command text and a scan that outlives the hook timeout fails open.
    if tool in SHELL_TOOLS and len(shell_command(tool, ti).encode("utf-8")) > MAX_COMMAND_BYTES:
        deny(ledger_path, event, "E0", f"shell command exceeds {MAX_COMMAND_BYTES} bytes; fail-closed")
    if tool in SHELL_TOOLS:  # before E2 and E5: where the command's relative words point
        cmd = shell_command(tool, ti)
        _SHELL_DIRS = cd_dirs(cmd if tool == "Bash" else ps_as_bash(cmd), [cwd_rel(inp.get("cwd"), root)], root)
        if len(_SHELL_DIRS) > MAX_SHELL_DIRS:
            deny(ledger_path, event, "E0", f"command changes directory too often (over {MAX_SHELL_DIRS} places to check); fail-closed")

    # E2 protected governance files: built-ins + state directory + resolved manifest/ledger/counter
    # + manifest extras, all case-insensitive (a case-insensitive file system can exist anywhere).
    counter = root / COUNTER_FILE
    # (regex, label). Labels for resolved paths avoid echoing absolute paths in the deny reason.
    protected = [(p, p) for p in BUILTIN_PROTECTED] + state_dir_rules(flag, root)
    for p, label in ((manifest_path(root), "the manifest"), (ledger_path, "the ledger"),
                     (counter, "the call counter")):
        a, rootn = _abs_norm(p, root)
        protected.append((re.escape(a) + "$", label))
        if a.startswith(rootn + "/"):
            protected.append((re.escape(a[len(rootn) + 1:]) + "$", label))
    reg_abs, _rn = _abs_norm(governed_registry_dir(), root)
    protected.append(("^" + re.escape(reg_abs) + r"(?:/|$)", "the governed registry"))
    protected.append((r"(?:^|[\\/])" + re.escape(GOVERNED_DIRNAME) + r"(?:[\\/]|$)", "the governed registry"))
    guard = [(reg_abs, "the governed registry")]  # directories the sentinel, stamp and registry live in: rm / mv of them is denied (shell_pattern_hit)
    for p, label in ((estate, "the estate kill sentinel"), (stamp, "the estate heartbeat stamp")):
        if p is not None:
            a, rootn = _abs_norm(p, root)
            protected.append((re.escape(a) + "$", label))
            if a.startswith(rootn + "/"):
                protected.append((re.escape(a[len(rootn) + 1:]) + "$", label))
                d = posixpath.dirname(a)
                if d != rootn and d != rootn + "/.claude/state" and (d, "the estate sentinel directory") not in guard:
                    guard.append((d, "the estate sentinel directory"))
    if stamp is not None:
        # by name, wherever it is written from: `cd estate && touch KILL.alive`, `touch $d/KILL.alive`,
        # `touch lnk/KILL.alive` all name the stamp, but the exact-path rule above never sees the directory.
        protected.append((r"(?:^|[\\/])" + re.escape(stamp.name) + "$", "the estate heartbeat stamp"))
    if estate is not None:
        # likewise the sentinel: `cd estate && rm -f ESTATE_KILL`. Not as the default sentinel itself, which
        # /field kill creates in .claude/state/.
        protected.append((r"(?:^|[\\/])(?<!\.claude/state/)(?<!\.claude\\state\\)" + re.escape(estate.name) + "$",
                          "the estate kill sentinel"))
    protected += [(str(p), str(p)) for p in (enf.get("protected_paths") or [])]
    try:
        rules = [(re.compile(_lean(pat), re.IGNORECASE), label) for pat, label in protected]
    except re.error:
        deny(ledger_path, event, "E0", "invalid protected_paths pattern; fail-closed")
    # Concrete governance paths, for glob words the shell would expand after the gate has seen
    # the text (rm *.yaml, rm {field-manifest,}.yaml): matched against these, not the regexes.
    names = [(_abs_norm(p, root)[0], label) for p, label in (
        (manifest_path(root), "the manifest"), (ledger_path, "the ledger"), (counter, "the call counter"),
        (STATE_DIR, "the state directory"), (".claude/settings.json", ".claude/settings.json"),
        (".claude/settings.local.json", ".claude/settings.local.json"))]
    names += [(_abs_norm(p, root)[0], label) for p, label in
              ((estate, "the estate kill sentinel"), (stamp, "the estate heartbeat stamp")) if p is not None]
    names.append((reg_abs, "the governed registry"))

    def hits(word):  # does one shell word name a governance path (cp/install destination test)
        return (any(rx.search(f) for f in _path_forms(word, root) for rx, _l in rules)
                or (GLOB_CHARS.search(word) and glob_hit(word, names, root) is not None))

    targets, globs = e2_targets(tool, ti, root, hits)
    for target in targets:
        if _overdue():
            deny(ledger_path, event, "E0", f"E2 check exceeded {TIME_BUDGET_S:g} s; fail-closed")
        for rx, label in rules:
            if rx.search(target):
                deny(ledger_path, event, "E2", f"write/touch of protected governance path matched '{label}'")
    if tool in SHELL_TOOLS:
        text = _norm(shell_command(tool, ti))
        if tool == "Bash" and git_untracked_wipe(text):
            deny(ledger_path, event, "E2", "git clean / git stash -u removes untracked files, governance files included")
        if tool == "PowerShell" or runs_code(text):
            # Interpreter and PowerShell text: protected names anywhere in it, not only as a whole word or at the
            # end (python3 -c "os.remove('field-manifest.yaml')" ends in `')"`). The kill sentinel and the
            # skill's field.json stay writable; a `/` or `.` after them is a longer path and not exempt.
            ab, _r = _abs_norm(STATE_DIR, root)
            k, _r = _abs_norm(flag, root)
            exempt = [r"field\.json"] + ([re.escape(k[len(ab) + 1:])] if k.startswith(ab + "/") else [])
            scrubbed = re.sub(r"\.claude/state/(?:%s)(?![\w.\-/])" % "|".join(exempt), "", text, flags=re.IGNORECASE)
            end = r"(?![\w\-]|\.[\w\-])"  # name.example and name.bak are other files; the name followed by . ' " ) or end is the file
            loose = [r"field-manifest\.ya?ml" + end, r"\.claude/settings[^\s'\"/]*\.json" + end, r"hooks\.json" + end,
                     r"\.claude/state(?![\w\-])", re.escape(GOVERNED_DIRNAME) + end, re.escape(reg_abs)]
            for p in (manifest_path(root), ledger_path, counter) + tuple(x for x in (estate, stamp) if x is not None):
                a, rootn = _abs_norm(p, root)
                loose.append(re.escape(a[len(rootn) + 1:] if a.startswith(rootn + "/") else a) + end)
            for pat in loose:
                if re.search(pat, scrubbed, re.IGNORECASE):
                    deny(ledger_path, event, "E2",
                         f"interpreter or PowerShell command text names a protected governance path matched '{pat}'")
        reason = shell_pattern_hit(tool, shell_command(tool, ti), globs, names, root, guard)
        if reason:
            deny(ledger_path, event, "E2", reason)

    # E3 irreversible action patterns (shell command text). Default: a match is denied. With
    # irreversible_actions.deny_patterns_verdict: policy the match follows irreversible_action_policy.
    e3_pending = None  # ("ask" | "allow", reason): a non-deny E3 verdict, applied after E5 and E4 have passed
    if tool in SHELL_TOOLS:
        cmd = shell_command(tool, ti)
        ia3 = enf.get("irreversible_actions") or {}
        if not isinstance(ia3, dict):
            deny(ledger_path, event, "E0", "irreversible_actions is not a mapping; fail-closed")
        vmode = str(ia3.get("deny_patterns_verdict") or "deny").strip().casefold()
        if vmode not in VERDICT_MODES:
            deny(ledger_path, event, "E0", "deny_patterns_verdict must be deny or policy; fail-closed")
        pats = ia3.get("deny_patterns") or []
        spellings = [cmd] + e3_variants(cmd)  # the text, then rm / git push in canonical spelling (see e3_variants)
        for pat in pats:
            if _overdue():
                deny(ledger_path, event, "E0", f"E3 check exceeded {TIME_BUDGET_S:g} s; fail-closed")
            if any(re.search(str(pat), sp, re.IGNORECASE if tool == "PowerShell" else 0) for sp in spellings):
                if vmode == "deny":
                    deny(ledger_path, event, "E3", f"command matched irreversible-action pattern '{pat}'")
                policy = str(enf.get("irreversible_action_policy") or "").strip().casefold()
                verdict = POLICY_VERDICT.get(policy)
                if verdict is None:
                    deny(ledger_path, event, "E0",
                         "deny_patterns_verdict is policy but irreversible_action_policy is missing or not one of "
                         "forbid, require_human_approval, allow_with_ledger; fail-closed")
                if verdict == "deny":
                    deny(ledger_path, event, "E3",
                         f"command matched irreversible-action pattern '{pat}' (irreversible_action_policy: forbid)")
                if verdict == "ask":
                    mode = inp.get("permission_mode")
                    if mode not in ASK_MODES:
                        deny(ledger_path, event, "E3",
                             f"command matched irreversible-action pattern '{pat}'; policy is "
                             "require_human_approval but permission_mode "
                             f"{mode!r} is not one where a prompt is known to reach a human; denied")
                    e3_pending = ("ask", f"command matched irreversible-action pattern '{pat}'; "
                                         "irreversible_action_policy is require_human_approval")
                else:
                    e3_pending = ("allow", f"command matched irreversible-action pattern '{pat}'; "
                                           "irreversible_action_policy is allow_with_ledger")
                break

    # E5 session-written execution (opt-in): deny running a file this session wrote via a file tool.
    if tool in SHELL_TOOLS:
        ia = enf.get("irreversible_actions") or {}
        if not isinstance(ia, dict):
            deny(ledger_path, event, "E0", "irreversible_actions is not a mapping; fail-closed")
        mode = str(ia.get("session_written_exec") or "allow").strip().casefold()
        if mode not in SWE_MODES:
            deny(ledger_path, event, "E0", "session_written_exec must be allow or deny; fail-closed")
        if mode == "deny":
            allow = ia.get("session_written_exec_allow") or []
            if not isinstance(allow, list):
                deny(ledger_path, event, "E0", "session_written_exec_allow must be a list; fail-closed")
            try:
                flags = re.IGNORECASE if (os.name == "nt" or re.match(r"^[A-Za-z]:", _norm(str(root)))) else 0
                exempt = [re.compile(str(p), flags) for p in allow]
            except re.error:
                deny(ledger_path, event, "E0", "invalid session_written_exec_allow pattern; fail-closed")
            try:
                written = session_written_paths(ledger_path, session, root, _T0 + TIME_BUDGET_S)
            except LedgerIndexBusy as exc:
                deny(ledger_path, event, "E0", f"{exc}; denied, fail-closed")
            except (OSError, ValueError) as exc:
                deny(ledger_path, event, "E0", f"ledger unreadable for E5 ({exc.__class__.__name__}); fail-closed")
            try:
                if tool == "Bash":
                    toks = exec_suspect_tokens(shell_command(tool, ti), root=root, written=written)
                else:  # PowerShell: no parser, so every token counts (over-blocks reads; safe side)
                    toks = ps_tokens(shell_command(tool, ti))
                    # $PWD/x.sh, -FilePath:x.sh: also try the text after the last ':' or '$var/'.
                    toks += [re.sub(r"^.*(?::|\$[^/]*/)", "", _norm(t)) for t in toks
                             if not re.match(r"(?i)^(?!file:)[a-z][a-z0-9+.-]*://", t)]  # not a URL: //host/x would read as UNC
            except ValueError:
                deny(ledger_path, event, "E0", "command could not be tokenised for E5; fail-closed")
            for tok in dict.fromkeys(p for t in toks for p in _placed(t)):  # de-duplicated: path_key resolves the file system
                if _overdue():
                    deny(ledger_path, event, "E0", f"E5 check exceeded {TIME_BUDGET_S:g} s; fail-closed")
                key = path_key(tok, root)
                if key in written and not (not key.startswith("sha256:")
                                           and any(rx.search(key) for rx in exempt)):
                    # Name the ledger key, not the raw token: an absolute token would put a
                    # plaintext path (username, client folder) into the ledger.
                    deny(ledger_path, event, "E5",
                         f"command executes '{key}', a file this session wrote")

    # E4 tool-call budget (runtime proxy for spend_cap): counts gated calls per session.
    budget = tool_call_budget(enf)
    if budget:
        counts = json.loads(counter.read_text(encoding="utf-8")) if counter.exists() else {}
        n = counts.get(session, 0) + 1
        counts[session] = n
        counter.parent.mkdir(parents=True, exist_ok=True)
        tmp = counter.with_name(counter.name + ".tmp")
        tmp.write_text(json.dumps(counts), encoding="utf-8")
        os.replace(tmp, counter)  # atomic: a parallel reader never sees a truncated file
        if n > budget:
            deny(ledger_path, event, "E4", f"session tool-call budget {budget} exceeded (call #{n})")

    # The old ledger_append read the whole ledger before every append, so a ledger that was not valid UTF-8 denied
    # every call that would have been allowed. ledger_view keeps that, reading only what was appended since.
    try:
        ledger_view(ledger_path, root, _T0 + TIME_BUDGET_S)
    except LedgerIndexBusy as exc:
        deny(ledger_path, event, "E0", f"{exc}; denied, fail-closed")
    if e3_pending and e3_pending[0] == "ask":
        emit_ask(ledger_path, event, "E3-policy", e3_pending[1])
    if e3_pending:  # allow_with_ledger
        ledger_append(ledger_path, {**event, "decision": "allow", "rule": "E3-allowed", "reason": e3_pending[1]})
        sys.exit(0)
    ledger_append(ledger_path, {**event, "decision": "allow"})
    sys.exit(0)


def main():
    bad_input = oversize = False
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            inp, oversize = {}, True  # not parsed: the root comes from CLAUDE_PROJECT_DIR or cwd
        else:
            inp = json.loads(raw)
        if not isinstance(inp, dict):
            inp, bad_input = {}, True
    except Exception:
        inp, bad_input = {}, True
    if not bad_input and not isinstance(inp.get("tool_name", ""), str):
        bad_input = True
    if not (bad_input or oversize) and inp.get("tool_name") in UNGATED:
        sys.exit(0)  # read-only tool: not gated
    root = project_root(inp)
    manifest = load_manifest(manifest_path(root))
    # The default kill sentinel is read before the manifest is enforced (or even present): a kill always holds.
    kill = root / DEFAULT_KILL
    if present(kill):
        early_deny(inp, root, manifest, "E1", f"kill switch tripped ({path_key(kill, root)}); all tool calls halted")
    if isinstance(manifest, dict) and "_unparsed" not in manifest:
        register_governed(root)
    if manifest is None:
        why = governed_by(root)
        if why is None:
            sys.exit(0)  # no manifest and no FIELD state: not a FIELD-governed project, do nothing
        early_deny(inp, root, manifest, "E0",
                   f"field-manifest is missing or unreadable but this project is governed ({why}); fail-closed")
    if oversize:
        emit_deny("E0", f"hook input exceeds {MAX_INPUT_BYTES} bytes; fail-closed")
    if bad_input:
        emit_deny("E0", "hook input is not a JSON object; fail-closed")
    ledger_path, store_source = resolve_store(manifest, root)
    try:
        _lock = gate_lock(root)  # noqa: F841  (held until exit)
        enforce(inp, manifest, root, ledger_path, store_source)
    except SystemExit:
        raise
    except OverBudget:
        deny(ledger_path, make_event(inp, root, store_source), "E0", f"path checks exceeded {TIME_BUDGET_S:g} s; fail-closed")
    except OSError as exc:  # strerror only: str(exc) carries the file path
        emit_deny("E0", f"gate internal error ({exc.__class__.__name__}: {exc.strerror or 'I/O error'}); fail-closed")
    except Exception as exc:
        emit_deny("E0", f"gate internal error ({exc.__class__.__name__}: {exc}); fail-closed")


if __name__ == "__main__":
    # Once the gate runs it exits 0 or 2 only; field-gate.sh relies on this to tell "ran" from "never started".
    try:
        main()
    except SystemExit as exc:
        if exc.code not in (0, 2):
            os._exit(2)
        raise
    except BaseException:  # an error before main()'s own handlers, KeyboardInterrupt: deny, never exit 1
        os._exit(2)
