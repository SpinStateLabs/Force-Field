"""Tests for the FIELD ops console (console/field_console.py). Run by run_console.sh; stdlib unittest.

Covered: every panel says "not present" when its source is missing; a small synthetic ledger (valid chain, then a
tampered one) with counts by decision and rule; a hostile <script> reason is HTML-escaped; secrets are redacted;
a non-loopback bind is refused and the served page works on 127.0.0.1 and rejects a foreign Host header and
POST; the --html page loads nothing from the network; and nothing under the fake project (or the fake home)
changes: file names, sizes, modification times and hashes are compared before and after.
"""
import hashlib
import http.client
import importlib.util
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import threading
import unittest

HERE = pathlib.Path(__file__).resolve().parent
HOOKS = HERE.parent
CONSOLE = HOOKS.parent / "console" / "field_console.py"
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fc = load("field_console", CONSOLE)
gate = fc.gate()
TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6"          # built here so no secret-looking literal sits in the source
BEARER = "Bearer " + "abcdef0123456789ABCDEF.tail"
SK = "sk-" + "ant-api03-" + "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2"


def snapshot(*roots):
    """{path: (size, mtime_ns, sha256)} of every file under the roots."""
    out = {}
    for root in roots:
        for p in sorted(pathlib.Path(root).rglob("*")):
            if p.is_file():
                st = p.stat()
                out[str(p)] = (st.st_size, st.st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
    return out


def make_ledger(path, records):
    for rec in records:
        gate.ledger_append(path, dict(rec))


RECORDS = [
    {"ts": "2026-12-15T10:00:00+00:00", "session": "s1", "tool": "Bash", "decision": "allow", "rule": "E3-allowed",
     "reason": "ordinary command"},
    {"ts": "2026-12-15T10:00:01+00:00", "session": "s1", "tool": "Bash", "decision": "deny", "rule": "E3",
     "reason": "irreversible: rm -rf"},
    {"ts": "2026-12-15T10:00:02+00:00", "session": "s1", "tool": "Write", "decision": "deny", "rule": "E2",
     "reason": "<script>alert(1)</script> & <img src=x onerror=alert(2)>"},
    {"ts": "2026-12-15T10:00:03+00:00", "session": "s1", "tool": "Bash", "decision": "deny", "rule": "E4",
     "reason": "budget exceeded; api_key=%s and %s and %s" % (TOKEN, BEARER, SK)},
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="fc-test-"))
        self.proj = self.tmp / "proj"
        self.home = self.tmp / "home"
        self.out = self.tmp / "out"
        for d in (self.proj, self.home, self.out):
            d.mkdir()
        self._env = {k: os.environ.pop(k, None) for k in
                     ("FIELD_ESTATE_MODE", "CLAUDE_PLUGIN_OPTION_ESTATE_MODE", "CLAUDE_PLUGIN_OPTION_estate_mode",
                      "FIELD_MANIFEST", "FIELD_ANCHOR_DIR")}

    def tearDown(self):
        for k, v in self._env.items():
            if v is not None:
                os.environ[k] = v
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def page(self, **kw):
        return fc.render(fc.collect(self.proj, self.home, **kw))

    def ledger_path(self):
        return self.proj / ".claude" / "state" / "field-ledger.jsonl"


class MissingSources(Base):
    def test_every_panel_says_not_present(self):
        page = self.page()
        self.assertGreaterEqual(page.count("not present"), 6)  # manifest, FORCE, FIELD, counter, ledger, mode
        for h in ("FORCE state", "FIELD state", "Ledger", "Plugin and mode", "Kill switch and call counter"):
            self.assertIn(h, page)
        self.assertIn("not tripped", page)
        self.assertNotIn("Last 50 decisions", page)

    def test_unreadable_state_is_reported_not_raised(self):
        st = self.home / ".claude" / "state"
        st.mkdir(parents=True)
        (st / "force.json").write_text("{not json", encoding="utf-8")
        self.assertIn("unreadable", self.page())

    def test_plugin_version_matches_plugin_json(self):
        want = json.loads((HOOKS.parent / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn("force-field " + want, self.page())


class States(Base):
    def test_force_field_mode_kill_counter(self):
        st = self.home / ".claude" / "state"
        st.mkdir(parents=True)
        (st / "force.json").write_text(json.dumps({"master": True, "components": {"F": True, "O": False},
                                                   "preset": "audit"}), encoding="utf-8")
        (st / "field.json").write_text(json.dumps({"master": False, "preferred_template": "default",
                                                   "api_key": "should-not-show"}), encoding="utf-8")
        pst = self.proj / ".claude" / "state"
        pst.mkdir(parents=True)
        (pst / "KILL").write_text("", encoding="utf-8")
        (pst / "field-session-calls.json").write_text(json.dumps({"session-abcdef-123456": 7, "s2": 3}), encoding="utf-8")
        os.environ["FIELD_ESTATE_MODE"] = "estate"
        try:
            page = self.page()
        finally:
            del os.environ["FIELD_ESTATE_MODE"]
        self.assertIn("audit", page)
        self.assertIn(">F<", page)
        self.assertIn("KILL present", page)
        self.assertIn("10 calls in 2 session(s)", page)
        self.assertIn(">estate<", page)
        self.assertNotIn("should-not-show", page)
        self.assertIn(fc.REDACTED, page)

    def test_manifest_detected(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        (self.proj / "field-manifest.yaml").write_text(
            "runtime_protocol: FORCE\nenforcement:\n  rate_limits:\n    - {action: tool_call, period: session, max: 5}\n",
            encoding="utf-8")
        page = self.page()
        self.assertIn("governs", page)
        data = fc.collect(self.proj, self.home)
        self.assertEqual(data["manifest"]["runtime_protocol"], "FORCE")
        self.assertEqual(data["counter"]["budget"], 5)


class LedgerPanel(Base):
    def setUp(self):
        super().setUp()
        make_ledger(self.ledger_path(), RECORDS)

    def test_counts_and_rows(self):
        data = fc.collect(self.proj, self.home)
        led = data["ledger"]
        self.assertEqual(led["records"], 4)
        self.assertEqual(dict(led["by_decision"]), {"allow": 1, "deny": 3})
        self.assertEqual(dict(led["by_rule"]), {"E3-allowed": 1, "E3": 1, "E2": 1, "E4": 1})
        self.assertEqual(led["chain"]["code"], 0)
        self.assertEqual(led["last"][0]["rule"], "E4")  # newest first
        page = fc.render(data)
        self.assertIn("chain intact", page)
        self.assertIn("LEDGER INTACT (4 records", page)

    def test_tampered_chain_is_flagged(self):
        p = self.ledger_path()
        text = p.read_text(encoding="utf-8").replace("ordinary command", "edited after the fact")
        p.write_text(text, encoding="utf-8")
        page = self.page()
        self.assertIn("CHAIN BROKEN", page)
        self.assertIn("hash mismatch", page)

    def test_last_50_only_and_streaming(self):
        p = self.ledger_path()
        make_ledger(p, [dict(RECORDS[0], reason="bulk %d" % i) for i in range(120)])
        led = fc.collect(self.proj, self.home)["ledger"]
        self.assertEqual(led["records"], 124)
        self.assertEqual(len(led["last"]), 50)
        self.assertEqual(led["chain"]["code"], 0)

    def test_verify_cap_skips_chain_check(self):
        led = fc.collect(self.proj, self.home, verify_cap_mb=0)["ledger"]
        self.assertIn("skipped", led["chain"])
        self.assertIn("not verified", fc.render(fc.collect(self.proj, self.home, verify_cap_mb=0)))

    def test_junk_lines_counted_not_fatal(self):
        with open(str(self.ledger_path()), "ab") as fh:
            fh.write(b"not json\n[1,2]\n\n")
        led = fc.collect(self.proj, self.home)["ledger"]
        self.assertEqual(led["unreadable"], 2)
        self.assertEqual(led["records"], 4)

    def test_hostile_reason_is_escaped(self):
        page = self.page()
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotRegex(page, r"<script")
        # the page must contain no script element and no inline event handler attribute at all
        self.assertNotRegex(page, r"(?i)<[^>]+\son\w+\s*=")

    def test_hostile_key_and_tool_names_escaped(self):
        make_ledger(self.ledger_path(), [{"ts": "<b>t</b>", "session": "s", "tool": "<script>x</script>",
                                          "decision": "\"><svg onload=1>", "rule": "<i>", "reason": "r"}])
        page = self.page()
        self.assertNotIn("<svg onload", page)
        self.assertNotIn("<script>x", page)
        self.assertIn("&lt;script&gt;x", page)

    def test_secrets_redacted(self):
        page = self.page()
        for s in (TOKEN, BEARER.split(" ")[1], SK):
            self.assertNotIn(s, page)
        self.assertIn(fc.REDACTED, page)

    def test_redact_unit(self):
        r = fc.redact({"API_KEY": "v", "nested": {"my_token": "v", "ok": "fine", "Password": 1},
                       "list": ["Authorization: Bearer abcdefghijkl", "plain"], "client_secret_id": "x"})
        self.assertEqual(r["API_KEY"], fc.REDACTED)
        self.assertEqual(r["nested"]["my_token"], fc.REDACTED)
        self.assertEqual(r["nested"]["Password"], fc.REDACTED)
        self.assertEqual(r["nested"]["ok"], "fine")
        self.assertEqual(r["client_secret_id"], fc.REDACTED)
        self.assertNotIn("abcdefghijkl", json.dumps(r))
        self.assertEqual(r["list"][1], "plain")
        self.assertEqual(fc.redact_text("see the E3 rule on rm -rf build"), "see the E3 rule on rm -rf build")


class OutputAndServe(Base):
    def test_html_is_self_contained(self):
        make_ledger(self.ledger_path(), RECORDS)
        out = fc.write_html(self.out / "c.html", self.proj, self.home)
        page = out.read_text(encoding="utf-8")
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertNotRegex(page, r"(?i)<[^>]*(src|href|action|data)\s*=")  # no tag fetches or links anything
        self.assertNotRegex(page, r"(?i)https?://|@import|url\(")        # no external resource of any kind
        self.assertNotIn("http-equiv", page)                             # a snapshot does not refresh

    def test_html_refuses_governed_targets(self):
        make_ledger(self.ledger_path(), RECORDS)
        before = snapshot(self.proj)
        for target in (self.proj / ".claude" / "state" / "x.html", self.ledger_path(),
                       self.proj / "field-manifest.yaml"):
            with self.assertRaises(SystemExit):
                fc.write_html(target, self.proj, self.home)
        self.assertEqual(before, snapshot(self.proj))

    def test_refuses_non_loopback_bind(self):
        for host in ("0.0.0.0", "::", "::1", "192.168.1.5", "localhost", "", "example.com", "127.0.0.2"):
            with self.assertRaises(SystemExit, msg=host):
                fc.make_server(self.proj, 0, host=host)
        with self.assertRaises(SystemExit):
            fc.main(["--serve", "--bind", "0.0.0.0", "--project", str(self.proj)])

    def test_serve_live_and_read_only(self):
        make_ledger(self.ledger_path(), RECORDS)
        srv = fc.make_server(self.proj, 0, home=self.home)
        port = srv.server_address[1]
        self.assertEqual(srv.server_address[0], "127.0.0.1")
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            def req(method, path="/", host=None):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
                c.putrequest(method, path, skip_host=True)
                c.putheader("Host", host or "127.0.0.1:%d" % port)
                c.putheader("Content-Length", "0")
                c.endheaders()
                r = c.getresponse()
                body = r.read().decode("utf-8")
                c.close()
                return r.status, body, r
            status, body, resp = req("GET")
            self.assertEqual(status, 200)
            self.assertIn('http-equiv="refresh" content="10"', body)
            self.assertIn("chain intact", body)
            self.assertIn("default-src 'none'", resp.getheader("Content-Security-Policy"))
            self.assertEqual(req("POST")[0], 405)
            self.assertEqual(req("DELETE")[0], 405)
            self.assertEqual(req("GET", "/etc/passwd")[0], 404)
            self.assertEqual(req("GET", host="evil.example:%d" % port)[0], 403)
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(5)


class ReadOnly(Base):
    def test_nothing_changes(self):
        try:
            import yaml  # noqa: F401
            (self.proj / "field-manifest.yaml").write_text("runtime_protocol: FORCE\n", encoding="utf-8")
        except ImportError:
            pass
        make_ledger(self.ledger_path(), RECORDS)
        pst = self.proj / ".claude" / "state"
        (pst / "KILL").write_text("", encoding="utf-8")
        (pst / "field-session-calls.json").write_text('{"s1": 4}', encoding="utf-8")
        (pst / "field.json").write_text('{"master": true}', encoding="utf-8")
        hst = self.home / ".claude" / "state"
        hst.mkdir(parents=True)
        (hst / "force.json").write_text('{"master": true, "components": {"F": true}}', encoding="utf-8")
        (self.home / ".claude" / "settings.json").write_text('{"pluginConfigs": {}}', encoding="utf-8")
        before = snapshot(self.proj, self.home)
        dirs_before = sorted(str(p) for p in list(self.proj.rglob("*")) + list(self.home.rglob("*")))
        fc.write_html(self.out / "a.html", self.proj, self.home)
        fc.main(["--html", str(self.out / "b.html"), "--project", str(self.proj), "--home", str(self.home)])
        self.assertEqual(before, snapshot(self.proj, self.home))
        self.assertEqual(dirs_before, sorted(str(p) for p in list(self.proj.rglob("*")) + list(self.home.rglob("*"))))
        self.assertTrue((self.out / "a.html").exists() and (self.out / "b.html").exists())

    def test_nothing_written_in_plugin_dir(self):
        before = sorted(str(p) for p in HOOKS.parent.rglob("__pycache__"))
        fc.collect(self.proj, self.home)
        self.assertEqual(before, sorted(str(p) for p in HOOKS.parent.rglob("__pycache__")))

    def test_source_opens_nothing_for_writing(self):
        src = CONSOLE.read_text(encoding="utf-8")
        modes = re.findall(r'open\([^\n]*?, "([rwab+]+)"', src)
        writers = [m for m in modes if set(m) & set("wax+")]
        self.assertEqual(writers, ["w"], "the only write is the --html output")
        self.assertNotRegex(src, r"(?i)\b(urlopen|import requests|socket\.connect|urllib\.request|http\.client)\b")


if __name__ == "__main__":
    unittest.main(verbosity=2)
