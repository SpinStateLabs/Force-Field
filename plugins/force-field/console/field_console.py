#!/usr/bin/env python3
"""FIELD ops console: a read-only, portable view of a project's Force-Field state.

  python field_console.py --html OUT.html [--project DIR]   one self-contained static HTML snapshot
  python field_console.py --serve [--project DIR] [--port 8765]   the same page, live, on 127.0.0.1 only

Shows: plugin version, FORCE and FIELD state, FIELD mode, the governing manifest, the kill switch, the session
call counter, and the ledger (record count, counts by decision and rule, the last 50 decisions, hash-chain check).
Each panel says "not present" when its source is missing.

Properties (tests: console/test/test_field_console.py):
  * Read-only. It opens state, ledger, kill-switch and manifest files for reading only. The one file it writes is
    the --html output, and it refuses a target inside the project's .claude/state/ directory or on a governance
    file. The Python bytecode cache is switched off so importing the gate cannot write beside it.
  * No network in --html mode. --serve binds 127.0.0.1 and refuses any other address; it also rejects requests whose
    Host header is not the loopback address (DNS rebinding).
  * No secrets: a value whose key matches key|token|secret|password|credential, and any string that looks like a
    bearer or API token, is replaced by [REDACTED]. The API key of the estate settings is never read.
  * Every value from state or the ledger is HTML-escaped: ledger records carry tool input text, which is hostile.
  * The hash chain is checked by hooks/verify-ledger.py, run as a subprocess (one implementation, not a copy).
    Ledger and manifest locations are resolved with the gate's own functions (hooks/field-gate.py).
  * Large ledgers are streamed line by line (memory is bounded by the 50 kept rows, not by the file size). The
    chain check is skipped above --verify-cap-mb (default 256) because verify-ledger.py reads the file whole.

Standard library only; Python 3.8+. The manifest is parsed by the gate, which needs PyYAML; without it the manifest
panel says so and the console falls back to the default ledger path.
"""
import argparse
import collections
import datetime
import html
import importlib.util
import ipaddress
import json
import os
import pathlib
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # importing the gate must not write a __pycache__ into the plugin directory

PLUGIN_DIR = pathlib.Path(__file__).resolve().parent.parent
HOOKS_DIR = PLUGIN_DIR / "hooks"
LOOPBACK = "127.0.0.1"
LAST_N = 50
MAX_LINE = 1 << 20          # a ledger line longer than this is counted, not parsed
REASON_MAX = 160
DEFAULT_VERIFY_CAP_MB = 256
SECRET_KEY = re.compile(r"key|token|secret|password|credential", re.I)
REDACTED = "[REDACTED]"
# Strings that look like credentials. Order matters: the specific shapes first, the generic run last.
SECRET_TEXT = [
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),            # JWT
    re.compile(r"\b(?:sk|pk|rk)[-_](?:live|test|ant|proj)?[-_A-Za-z0-9]{16,}"),            # sk-..., sk_live_...
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\b[\w-]*(?:key|token|secret|password|passwd|credential)[\w-]*\s*[=:]\s*[^\s,;\"']+"),
    re.compile(r"\b(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{32,}\b"),  # long mixed run
]


# ---------------------------------------------------------------- redaction and escaping
def redact_text(text):
    s = str(text)
    for pat in SECRET_TEXT:
        s = pat.sub(REDACTED, s)
    return s


def redact(value):
    """Recursively copy `value` with secret-keyed values and token-looking strings replaced."""
    if isinstance(value, dict):
        return {str(k): (REDACTED if SECRET_KEY.search(str(k)) else redact(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def esc(value):
    return html.escape(str(value), quote=True)


def safe(value, limit=None):
    """Redact, shorten and escape one value for display."""
    s = redact_text(value).replace("\r", " ").replace("\n", " ")
    if limit and len(s) > limit:
        s = s[:limit - 1] + "…"
    return esc(s)


# ---------------------------------------------------------------- the gate (path logic only) and the verifier
_GATE = None


def gate():
    global _GATE
    if _GATE is None:
        spec = importlib.util.spec_from_file_location("field_gate", str(HOOKS_DIR / "field-gate.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # defines functions; no side effect at import
        _GATE = mod
    return _GATE


def read_json(path):
    """(data, status): status is 'ok', 'absent' or a short reason. Opens for reading only."""
    try:
        with open(str(path), "r", encoding="utf-8") as fh:
            return json.load(fh), "ok"
    except FileNotFoundError:
        return None, "absent"
    except NotADirectoryError:
        return None, "absent"
    except Exception as exc:
        return None, "unreadable (%s)" % exc.__class__.__name__


def effective_state(name, root, home):
    """Project state beats user state, as the /force and /field commands read them."""
    for label, base in (("project", root), ("user", home)):
        data, status = read_json(base / ".claude" / "state" / name)
        if status == "ok":
            return {"present": True, "source": label, "path": str(base / ".claude" / "state" / name),
                    "data": redact(data)}
        if status != "absent":
            return {"present": False, "problem": status, "path": str(base / ".claude" / "state" / name)}
    return {"present": False}


def plugin_info():
    data, status = read_json(PLUGIN_DIR / ".claude-plugin" / "plugin.json")
    if status != "ok" or not isinstance(data, dict):
        return {"present": False, "problem": status}
    return {"present": True, "name": data.get("name"), "version": data.get("version")}


def plugin_mode(home):
    """FIELD mode (local | estate). Order: the connector's environment variable, then the user's settings.json
    plugin options if present. The API key is never read."""
    for var in ("FIELD_ESTATE_MODE", "CLAUDE_PLUGIN_OPTION_ESTATE_MODE", "CLAUDE_PLUGIN_OPTION_estate_mode"):
        v = os.environ.get(var)
        if v:
            return {"present": True, "mode": v.strip().lower(), "source": "environment " + var}
    data, status = read_json(home / ".claude" / "settings.json")
    if status == "ok" and isinstance(data, dict):
        cfg = data.get("pluginConfigs")
        if isinstance(cfg, dict):
            for k, v in cfg.items():
                if str(k).startswith("force-field") and isinstance(v, dict):
                    opts = v.get("options") if isinstance(v.get("options"), dict) else v
                    mode = opts.get("estate_mode")
                    if mode:
                        return {"present": True, "mode": str(mode).strip().lower(), "source": "settings.json"}
    return {"present": False, "default": "local"}


# ---------------------------------------------------------------- ledger
def scan_ledger(path):
    """One streaming pass: counts and the last LAST_N records. Opens read-only; never holds the file in memory."""
    out = {"records": 0, "unreadable": 0, "oversized": 0, "by_decision": collections.Counter(),
           "by_rule": collections.Counter(), "last": collections.deque(maxlen=LAST_N), "size": 0}
    try:
        out["size"] = path.stat().st_size
        fh = open(str(path), "rb")
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        return {"problem": "unreadable (%s)" % exc.__class__.__name__}
    with fh:
        while True:
            raw = fh.readline(MAX_LINE + 1)
            if not raw:
                break
            if len(raw) > MAX_LINE and not raw.endswith(b"\n"):
                out["oversized"] += 1
                while raw and not raw.endswith(b"\n"):  # drain the rest of the line
                    raw = fh.readline(MAX_LINE)
                continue
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw.decode("utf-8"))
                if not isinstance(rec, dict):
                    raise ValueError("not an object")
            except Exception:
                out["unreadable"] += 1
                continue
            out["records"] += 1
            out["by_decision"][str(rec.get("decision", "?"))] += 1
            out["by_rule"][str(rec.get("rule", "?"))] += 1
            out["last"].append(rec)
    return out


def verify_chain(path, cap_mb):
    """Run hooks/verify-ledger.py (the one implementation of the chain check) on `path`. Returns
    {'code', 'lines'} or {'skipped': why}."""
    try:
        size = path.stat().st_size
    except OSError:
        return {"skipped": "ledger not readable"}
    if size > cap_mb * 1024 * 1024:
        return {"skipped": "ledger is %.0f MiB, over the %d MiB cap; run hooks/verify-ledger.py directly"
                           % (size / 1048576.0, cap_mb)}
    cmd = [sys.executable, "-B", str(HOOKS_DIR / "verify-ledger.py"), str(path)]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                              timeout=120, universal_newlines=True, errors="replace")
    except subprocess.TimeoutExpired:
        return {"skipped": "verify-ledger.py timed out after 120 s"}
    except OSError as exc:
        return {"skipped": "could not run verify-ledger.py (%s)" % exc.__class__.__name__}
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if proc.returncode not in (0, 1, 2):  # a crash, not a verdict
        return {"skipped": "verify-ledger.py failed (exit %s): %s" % (proc.returncode, " | ".join(lines[-2:]))}
    return {"code": proc.returncode, "lines": lines[:20]}


# ---------------------------------------------------------------- collection
def collect(project, home=None, verify_cap_mb=DEFAULT_VERIFY_CAP_MB):
    root = pathlib.Path(project).resolve()
    home = pathlib.Path(home) if home else pathlib.Path.home()
    g = gate()
    data = {"generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "project": str(root), "plugin": plugin_info(), "mode": plugin_mode(home),
            "force": effective_state("force.json", root, home), "field": effective_state("field.json", root, home)}

    mpath = g.manifest_path(root)
    manifest = {"path": str(mpath), "present": False}
    parsed = None
    try:
        parsed = g.load_manifest(mpath)
    except Exception as exc:
        parsed = {"_unparsed": "could not read (%s)" % exc.__class__.__name__}
    if parsed is not None:
        manifest["present"] = True
        if isinstance(parsed, dict) and "_unparsed" in parsed:
            manifest["problem"] = str(parsed["_unparsed"])
            parsed = None
        elif isinstance(parsed, dict):
            runtime = parsed.get("runtime_protocol")
            manifest["runtime_protocol"] = runtime if isinstance(runtime, (str, int, float)) else None
    data["manifest"] = manifest
    mdict = parsed if isinstance(parsed, dict) else None
    enf = (mdict or {}).get("enforcement")
    enf = enf if isinstance(enf, dict) else {}

    # kill switch
    kill = {"present": False}
    try:
        kpath, ksrc, kerr = g.kill_switch_path(enf, root)
        if kerr:
            kill["problem"] = kerr
        else:
            kill.update(path=str(kpath), source=ksrc, tripped=bool(g.present(kpath)))
        sent, stamp, age, serr = g.estate_sentinel(enf, root)
        if sent is not None:
            kill["estate_sentinel"] = {"path": str(sent), "tripped": bool(g.present(sent)),
                                       "stamp_present": bool(g.present(stamp)), "max_age_s": age}
    except Exception as exc:
        kill["problem"] = "could not resolve (%s)" % exc.__class__.__name__
    data["kill"] = kill

    # session call counter
    cpath = root / g.COUNTER_FILE
    counts, status = read_json(cpath)
    counter = {"path": str(cpath), "present": status == "ok" and isinstance(counts, dict)}
    if counter["present"]:
        sessions = {str(k)[:12]: v for k, v in counts.items() if isinstance(v, int)}
        counter.update(sessions=sessions, total=sum(sessions.values()))
    elif status not in ("absent", "ok"):
        counter["problem"] = status
    try:
        counter["budget"] = g.tool_call_budget(enf)
    except Exception:
        counter["budget"] = None
    data["counter"] = counter

    # ledger
    try:
        lpath, lsrc = g.resolve_store(mdict, root)
    except Exception:
        lpath, lsrc = root / g.DEFAULT_LEDGER, "default"
    ledger = {"path": str(lpath), "source": lsrc, "present": False}
    scan = scan_ledger(lpath)
    if scan is None:
        pass
    elif "problem" in scan:
        ledger["problem"] = scan["problem"]
    else:
        ledger.update(present=True, records=scan["records"], unreadable=scan["unreadable"],
                      oversized=scan["oversized"], size=scan["size"],
                      by_decision=sorted(scan["by_decision"].items(), key=lambda kv: (-kv[1], kv[0])),
                      by_rule=sorted(scan["by_rule"].items(), key=lambda kv: kv[0]),
                      last=list(reversed(scan["last"])))
        ledger["chain"] = verify_chain(lpath, verify_cap_mb)
    data["ledger"] = ledger
    return data


# ---------------------------------------------------------------- rendering
CSS = """
:root{color-scheme:light dark;--bg:#0f1720;--card:#16212d;--ink:#e6edf3;--mute:#8aa0b4;--ok:#3fb950;--bad:#f85149;--warn:#d29922;--line:#263647}
@media (prefers-color-scheme:light){:root{--bg:#f4f6f8;--card:#fff;--ink:#14202b;--mute:#5a6b7b;--ok:#1a7f37;--bad:#cf222e;--warn:#9a6700;--line:#d0d7de}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;padding:20px}
h1{font-size:20px;margin:0 0 2px}h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--mute);margin:0 0 10px}
.sub{color:var(--mute);margin-bottom:16px;word-break:break-all}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px}
.wide{grid-column:1/-1}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:4px 8px 4px 0;vertical-align:top;border-bottom:1px solid var(--line)}
th{color:var(--mute);font-weight:600}td.n{text-align:right;font-variant-numeric:tabular-nums}
code,.mono{font-family:ui-monospace,Consolas,monospace;font-size:12.5px;word-break:break-all}
.pill{display:inline-block;padding:1px 8px;border-radius:10px;font-weight:600;font-size:12px;border:1px solid currentColor}
.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}.mute{color:var(--mute)}
footer{margin-top:16px;color:var(--mute);font-size:12px}
"""


def pill(text, cls):
    return '<span class="pill %s">%s</span>' % (cls, safe(text))


def np(text="not present"):
    return '<span class="mute">%s</span>' % esc(text)


def kv_rows(rows):
    return "<table>" + "".join("<tr><th>%s</th><td>%s</td></tr>" % (esc(k), v) for k, v in rows) + "</table>"


def render_state(st):
    if not st.get("present"):
        why = st.get("problem")
        return np("not present" + (" (%s)" % why if why else ""))
    d = st["data"]
    rows = [("source", safe("%s: %s" % (st["source"], st["path"])))]
    if isinstance(d, dict):
        if "master" in d:
            rows.append(("master", pill("on", "ok") if d.get("master") else pill("off", "warn")))
        comps = d.get("components")
        if isinstance(comps, dict):
            rows.append(("components", " ".join(pill(k, "ok" if v else "mute") for k, v in comps.items())))
        for k, v in d.items():
            if k in ("master", "components") or k.startswith("_"):
                continue
            rows.append((k, safe(json.dumps(v) if not isinstance(v, str) else v, 200)))
    else:
        rows.append(("value", safe(json.dumps(d), 200)))
    return kv_rows(rows)


def render(data, refresh=None):
    p = []
    plug = data["plugin"]
    ver = "%s %s" % (plug.get("name"), plug.get("version")) if plug.get("present") else "not present"
    head = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width,initial-scale=1">']
    if refresh:
        head.append('<meta http-equiv="refresh" content="%d">' % int(refresh))
    head.append("<title>FIELD ops console</title><style>%s</style></head><body>" % CSS)
    p.append("".join(head))
    p.append("<h1>FIELD ops console</h1>")
    p.append('<div class="sub">%s &middot; project <code>%s</code> &middot; %s</div>' % (
        esc(data["generated"]), safe(data["project"]),
        "live, refreshes every %d s" % refresh if refresh else "static snapshot"))
    p.append('<div class="grid">')

    # overview
    mode = data["mode"]
    mrow = (pill(mode["mode"], "ok") + " " + np("from " + mode["source"])) if mode.get("present") else \
        np("not present (default: %s)" % mode["default"])
    man = data["manifest"]
    if man.get("present") and "problem" in man:
        mrow2 = pill("unparsed", "bad") + " " + safe(man["problem"]) + "<br><code>%s</code>" % safe(man["path"])
    elif man.get("present"):
        mrow2 = pill("governs", "ok") + "<br><code>%s</code>" % safe(man["path"])
        if man.get("runtime_protocol"):
            mrow2 += "<br>runtime_protocol: " + safe(man["runtime_protocol"])
    else:
        mrow2 = np("not present") + "<br><code>%s</code>" % safe(man["path"])
    p.append('<div class="card"><h2>Plugin and mode</h2>%s</div>' % kv_rows([
        ("plugin", safe(ver) if plug.get("present") else np()), ("FIELD mode", mrow), ("manifest", mrow2)]))

    p.append('<div class="card"><h2>FORCE state</h2>%s</div>' % render_state(data["force"]))
    p.append('<div class="card"><h2>FIELD state</h2>%s</div>' % render_state(data["field"]))

    # kill switch and counter
    k = data["kill"]
    if "problem" in k:
        krow = pill("misconfigured", "bad") + " " + safe(k["problem"])
    elif k.get("tripped"):
        krow = pill("KILL present: all gated calls denied", "bad")
    else:
        krow = pill("not tripped", "ok")
    krows = [("kill switch", krow)]
    if k.get("path"):
        krows.append(("sentinel", "<code>%s</code> %s" % (safe(k["path"]), np("(" + k.get("source", "") + ")"))))
    es = k.get("estate_sentinel")
    if es:
        krows.append(("estate sentinel", (pill("present", "bad") if es["tripped"] else pill("absent", "ok")) +
                      " <code>%s</code>" % safe(es["path"]) + " liveness stamp: " +
                      ("present" if es["stamp_present"] else "absent")))
    c = data["counter"]
    if c.get("present"):
        bud = c.get("budget")
        crow = "%s calls in %d session(s)" % (esc(c["total"]), len(c["sessions"]))
        crow += (" &middot; budget %s per session" % esc(bud)) if bud else " &middot; no budget set"
        for sid, n in sorted(c["sessions"].items(), key=lambda kv: -kv[1])[:10]:
            crow += "<br><code>%s</code> %s" % (safe(sid), esc(n))
    else:
        crow = np("not present" + (" (%s)" % c["problem"] if c.get("problem") else ""))
    krows.append(("session call counter", crow))
    p.append('<div class="card"><h2>Kill switch and call counter</h2>%s</div>' % kv_rows(krows))

    # ledger
    L = data["ledger"]
    if not L.get("present"):
        body = np("not present" + (" (%s)" % L["problem"] if L.get("problem") else "")) + \
            "<br><code>%s</code>" % safe(L["path"])
        p.append('<div class="card wide"><h2>Ledger</h2>%s</div>' % body)
    else:
        ch = L["chain"]
        if "skipped" in ch:
            chain = pill("not verified", "warn") + " " + safe(ch["skipped"])
        else:
            cls = {0: "ok", 1: "bad", 2: "warn"}[ch["code"]]
            chain = pill({0: "chain intact", 1: "CHAIN BROKEN", 2: "ledger empty"}[ch["code"]], cls)
            chain += "<br>" + "<br>".join("<code>%s</code>" % safe(ln, 200) for ln in ch["lines"])
        sub = [("path", "<code>%s</code> %s" % (safe(L["path"]), np("(" + L["source"] + ")"))),
               ("records", "%s &middot; %.1f KiB" % (esc(L["records"]), L["size"] / 1024.0)),
               ("hash chain", chain)]
        if L["unreadable"] or L["oversized"]:
            sub.append(("skipped lines", pill("%d unreadable, %d oversized" % (L["unreadable"], L["oversized"]), "warn")))
        p.append('<div class="card wide"><h2>Ledger</h2>%s</div>' % kv_rows(sub))
        dec = "".join('<tr><td>%s</td><td class="n">%s</td></tr>' % (safe(k2), esc(v)) for k2, v in L["by_decision"])
        rul = "".join('<tr><td>%s</td><td class="n">%s</td></tr>' % (safe(k2), esc(v)) for k2, v in L["by_rule"])
        p.append('<div class="card"><h2>By decision</h2><table>%s</table></div>' % (dec or "<tr><td>none</td></tr>"))
        p.append('<div class="card"><h2>By rule</h2><table>%s</table></div>' % (rul or "<tr><td>none</td></tr>"))
        rows = []
        for rec in L["last"]:
            d = str(rec.get("decision", "?"))
            cls = {"deny": "bad", "ask": "warn", "allow": "ok"}.get(d, "mute")
            rows.append('<tr><td class="mono">%s</td><td>%s</td><td><span class="%s">%s</span></td><td>%s</td><td>%s</td></tr>' % (
                safe(rec.get("ts", ""), 25), safe(rec.get("tool", ""), 40), cls, safe(d, 12),
                safe(rec.get("rule", ""), 20), safe(rec.get("reason", ""), REASON_MAX)))
        p.append('<div class="card wide"><h2>Last %d decisions (newest first)</h2><table><tr><th>time</th><th>tool</th>'
                 '<th>decision</th><th>rule</th><th>reason</th></tr>%s</table></div>' % (
                     LAST_N, "".join(rows) or "<tr><td colspan=5>none</td></tr>"))
    p.append("</div><footer>Read-only view. Values that look like secrets are redacted. Generated by "
             "field_console.py; nothing on this page can change Force-Field state.</footer></body></html>")
    return "".join(p)


# ---------------------------------------------------------------- output and serving
def governed_paths(root):
    g = gate()
    paths = [root / g.STATE_DIR, g.manifest_path(root)]
    try:
        m = g.load_manifest(g.manifest_path(root))
        paths.append(g.resolve_store(m if isinstance(m, dict) and "_unparsed" not in m else None, root)[0])
    except Exception:
        paths.append(root / g.DEFAULT_LEDGER)
    return paths


def refuse_governed_target(out, root):
    """The --html target must not sit on or under a governance path: the console never writes project state."""
    target = pathlib.Path(os.path.realpath(str(out)))
    for gp in governed_paths(root):
        gp = pathlib.Path(os.path.realpath(str(gp)))
        if target == gp or gp in target.parents:
            raise SystemExit("refusing to write %s: it is on or under the governed path %s" % (target, gp))
    return target


def write_html(out, project, home=None, verify_cap_mb=DEFAULT_VERIFY_CAP_MB):
    root = pathlib.Path(project).resolve()
    target = refuse_governed_target(out, root)
    page = render(collect(root, home, verify_cap_mb))
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(str(target), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)
    return target


def check_bind(host):
    """Only 127.0.0.1 is accepted. Anything else, including 0.0.0.0, ::1, localhost and LAN addresses, is refused."""
    try:
        ok = ipaddress.ip_address(host) == ipaddress.ip_address(LOOPBACK)
    except ValueError:
        ok = False
    if not ok:
        raise SystemExit("refusing to bind %r: the console serves on %s only" % (host, LOOPBACK))
    return host


def make_server(project, port, home=None, verify_cap_mb=DEFAULT_VERIFY_CAP_MB, host=LOOPBACK, refresh=10):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    check_bind(host)
    root = pathlib.Path(project).resolve()

    class Handler(BaseHTTPRequestHandler):
        server_version = "FieldConsole"
        sys_version = ""

        def _send(self, code, body, ctype="text/plain; charset=utf-8"):
            raw = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(raw)

        def _page(self):
            hostname = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if hostname != LOOPBACK and hostname != "localhost":  # DNS rebinding guard
                return self._send(403, "forbidden host\n")
            if self.path.split("?", 1)[0] not in ("/", "/index.html"):
                return self._send(404, "not found\n")
            try:
                body = render(collect(root, home, verify_cap_mb), refresh=refresh)
            except Exception as exc:
                return self._send(500, "console error: %s\n" % exc.__class__.__name__)
            self._send(200, body, "text/html; charset=utf-8")

        do_GET = do_HEAD = _page

        def _no(self):
            self._send(405, "read-only console: GET and HEAD only\n")

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _no

        def log_message(self, fmt, *args):
            pass

    return HTTPServer((host, port), Handler)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read-only FIELD ops console (static HTML or live on 127.0.0.1).")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--html", metavar="OUT.html", help="write one self-contained HTML snapshot")
    mode.add_argument("--serve", action="store_true", help="serve live on 127.0.0.1, refreshing every 10 s")
    ap.add_argument("--project", default=os.environ.get("CLAUDE_PROJECT_DIR") or ".", help="project directory")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--bind", default=LOOPBACK, help="bind address; only 127.0.0.1 is accepted")
    ap.add_argument("--home", default=None, help=argparse.SUPPRESS)  # tests: stand-in for the user's home
    ap.add_argument("--verify-cap-mb", type=int, default=DEFAULT_VERIFY_CAP_MB)
    args = ap.parse_args(argv)
    if not os.path.isdir(args.project):
        raise SystemExit("project directory not found: %s" % args.project)
    if args.html:
        print(write_html(args.html, args.project, args.home, args.verify_cap_mb))
        return 0
    srv = make_server(args.project, args.port, args.home, args.verify_cap_mb, host=args.bind)
    print("FIELD ops console on http://%s:%d/  (Ctrl-C to stop)" % (args.bind, srv.server_address[1]), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
