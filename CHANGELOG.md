# Changelog

All notable changes to plugins in this marketplace are documented here.

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · Adherence to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).


---

## Docs — 2026-12-28

### Fixed

- The root README, `INSTALL.md` and `FIELD.md` told people to install or disable `field@force-field`, a plugin the marketplace no longer lists since 2.0.0. They now name `force-field@force-field`. No code or version change.

---

## force — 2.3.6 / marketplace — 2.3.6 — 2026-12-28

### Changed

- `force`: removed text that the Anthropic directory's automatic text check could still refuse. The README no longer lists the plugin's files, the skill no longer names account settings or a web address, and the manifest no longer has a `$schema` line. The comment in the default state no longer names a path or calls a user's own state file the default.
- `force` also applies when the user's own standing instructions mention FORCE, in any form; before, the text named one settings block.
- `force` now carries its own copy of the MIT licence.

### Unchanged

- The FORCE rules, the `/force` command, the presets, the defaults and where the state is kept. `force-field` stays at 2.3.5.

---

## force-field — 2.3.5 / marketplace — 2.3.5 — 2026-12-24

### Fixed

- **The gate judges relative paths from the shell's working directory everywhere.** It already used the working directory for part of E2, and only inside the project. The check on removing or moving the project, `.claude/` or the governed registry, rule E5, and PowerShell commands read relative paths from the project root alone. All of them now read a relative path from the project root, from the directory the hook input reports (inside or outside the project) and from every literal `cd` in the command, nested command strings included. Nothing that was denied for a path read from the project root is allowed now.
- A command after a closing parenthesis (`(...); command`) is read as a command of its own.
- A command whose `cd`s lead to more than 128 places is denied (E0) instead of being checked for the first eight directories only.

### Changed for users

- With E5 on (`session_written_exec: deny`), a command that names a file the session wrote is now denied from a subfolder too, as it already was from the project root: for example a test runner started in `packages/app` on a test file the session just wrote. `session_written_exec_allow` exempts such files as before (its patterns are relative to the project root).

### Tests

- `hooks/test/run_working_dir.sh` (in `run_all.sh` and the Linux CI job).

---

## force — 2.3.4 / marketplace — 2.3.4 — 2026-12-23

### Changed

- **The `force` plugin keeps its state in its own folder.** User-level state moves from `~/.claude/state/force.json` to `~/.force/state.json`, and a project's override from `.claude/state/force.json` to `.force/state.json`. The Anthropic directory's automatic check refused 2.3.0 for text that names settings locations, install steps and shell commands. Saved toggles are not carried over: the first `/force` starts from the defaults (all five components on).
- `force` README: the install block and the manifest lines of the file tree are gone; install steps stay in the root README. `mkdir -p` is now said in words.

### Unchanged

- The FORCE rules (`protocol.md`), commands, presets and defaults. `force-field` (stays 2.3.3) keeps its state at `~/.claude/state/force.json`, so the two plugins no longer share saved toggles.

---

## force-field — 2.3.3 / marketplace — 2.3.3 — 2026-12-15

### Changed
- FIELD Enforcement Gate (PreToolUse `field-gate.sh`) timeout raised from 10 s to 30 s; `onFailure` stays `"block"`, so a gate that cannot answer still denies the call. Owner decision 2026-12-15: under heavy host load the 10 s limit blocked ordinary tool calls (gate measured at 0.6-0.7 s idle). Cost: a hung gate now holds a call up to 30 s before it is blocked. Tests updated to 30 s.

---

## force-field — 2.3.2 / marketplace — 2.3.2 — 2026-12-15

### Added

- **FIELD ops console** (`console/field_console.py`, command `/field-console`). A read-only, portable view of a project's Force-Field state: plugin version, FORCE and FIELD state, FIELD mode, the governing manifest, the kill switch, the session call counter, and the ledger (record count, counts by decision and rule, the last 50 decisions, hash-chain check). `--html OUT.html` writes one self-contained page (inline CSS, no scripts, no network); `--serve` shows the same page live on `127.0.0.1` only, refreshing every 10 s. Standard library only, Python 3.8+. Reads files read-only (the one write is the `--html` output, refused inside `.claude/state/` or on a governance file), redacts secret-looking keys and values, HTML-escapes every ledger value, refuses any bind address but `127.0.0.1`, and checks the chain by running `hooks/verify-ledger.py` rather than a second implementation. Ledgers are streamed; the chain check is skipped above 256 MiB (`--verify-cap-mb`).
- `hooks/test/test_field_console.py` and `run_console.sh` (21 cases; in `run_all.sh` and the Linux CI job): missing sources, valid and tampered ledger, hostile `<script>` reason, redaction, non-loopback refusal, live server (GET only, foreign Host refused), and a before/after comparison of every file under the project and home directories.

### Unchanged

- `hooks/hooks.json`, the gate, `verify-ledger.py`, and the `force` plugin (stays 2.3.1).

---

## force-field — 2.3.1 / force — 2.3.1 / marketplace — 2.3.1 — 2026-12-09

### Fixed

- **FORCE now starts in every session, not only FIELD-governed ones.** The SessionStart hook (`hooks/field-compose.py`) injected FORCE only when the project had a `field-manifest.yaml` declaring `runtime_protocol: FORCE`. In a project without a manifest, sessions started with no FORCE context at all, even with FORCE switched on in `/force`. With no manifest file, the hook now reads the `/force` state (the project's `.claude/state/force.json`, else `~/.claude/state/force.json`) and injects the components it turns on. It reads the state file only, never creates or writes it; `master: false`, a missing or unreadable file injects nothing. A manifest that exists still decides: its preset wins, and a manifest that declares no FORCE still injects nothing.
- `force` moves to 2.3.1 in lock-step; no content change.

### Tests

- `hooks/test/run_compose.sh`: 7 new cases (state fallback all-on and F+C, `master: false`, unreadable state, project state over user state, manifest without FORCE, manifest preset over state); every case runs with an empty home so the user's own state cannot leak in. 20/20 pass.

---

## force — 2.3.0 / marketplace — 2.3.0 — 2026-11-07

### Changed

- **Lock-step versioning.** `force` moves from 1.0.2 to 2.3.0 to match `force-field` 2.3.0 and the marketplace. No content change: the FORCE skill, `/force` command and protocol text are identical to 1.0.2.

---

## [Unreleased]

### Known limits (ledger shipper, `ledger/ledger_ship.py`; decision recorded 2026-11-07)

- **The S3 sink has not been run against live AWS S3, by decision.** It was tested only against `moto` (a local mock). What `moto` cannot show, and what stays unverified: that real S3 enforces `IfNoneMatch: *` (an existing record or seal is never overwritten), and behaviour under Object Lock and versioning. Anyone using `s3://` should run `ledger_ship.py ship` and `verify` against a scratch bucket first, and try an overwrite. The Postgres and `dir:` sinks are tested as described in the 2.1.0 entry.

### Tests

- **The gate re-reads the manifest on every gated call: now pinned by a test.** New suite `hooks/test/run_manifest_reread.sh` (in `run_all.sh` and the Ubuntu job). Between calls the manifest is rewritten in place, at the same byte length and with its modification time put back, so a cache that trusts the file's identity, size or modification time would answer from the old manifest. The modification time is set an hour back first, as in a real project, so a cache that distrusts a just-written file is caught too. An E3 deny pattern and an E2 protected path change, then the manifest is made unparsable (E0) and restored; every decision must follow the manifest on disk. The suite then runs the same calls against a mutant gate that caches the parsed manifest by size and modification time and distrusts a file modified in the last ten seconds, and fails unless that mutant is caught. No change to the gate. It pins three things: the E3 deny patterns, the E2 protected paths and whether the manifest parses. Other manifest-derived state on its own (the ledger path, the kill switch, the E4 and E5 settings), the launcher and the post hook are outside it. Read-only tools (Read, Glob, Grep, LS, NotebookRead, TodoWrite) never reach the manifest and are outside this test. Measured 2026-11-11 against the 2.3.0 gate: 13 PASS, 0 FAIL on Windows 10 (Python 3.14.2) and on Linux (WSL2 Ubuntu, ext4, Python 3.14.4). On Windows, with the gate replaced by one that keeps the parsed manifest in a file (keyed on inode, size and modification time, with or without a ten-second fresh-file guard, or on the path alone) the suite fails on the three calls that must be denied; an in-process `functools.lru_cache` on `load_manifest` does not trip it, as intended (it ends with the process).

### Planned

- FORCE v1.1 refinements based on real-world usage feedback.
- FIELD refinements: manifest examples per pillar, reference architectures.

### CI

- **`hooks/test/run_bypass.sh` now runs in the Ubuntu `gate-tests` job.** The 1.5.2 entry below says the suite "Runs in the `gate-tests` CI job", but `validate.yml` had no step for it and no commit on `main` ever added one: it ran only in the Windows job, through `run_all.sh`. The step is added; no test and no gate change. Measured 2026-11-11 on Linux (WSL2 Ubuntu, bash 5.3.9, Python 3.14.4) against the 2.3.0 gate: 193 PASS, 0 FAIL, exit 0.

---

## force-field — 2.3.0 / marketplace — 2.3.0 — 2026-11-07

### Added (force-field: Estate Connector)

- Plugin settings (`userConfig`): `estate_mode` (`local` | `estate`, default `local`), `estate_url` (the estate's MCP server URL) and `field_api_key` (sensitive). Set on install from `/plugin` or with `/plugin configure force-field@force-field`.
- `.mcp.json` + `connector/estate_connector.py`: the `field-estate` stdio MCP server. Local mode: no network call, one `estate_status` tool. Estate mode: a Streamable-HTTP proxy to `estate_url` with `Authorization: Bearer <field_api_key>` (JSON and SSE replies, `Mcp-Session-Id`, session DELETE on exit). Refuses plain http except loopback, credentials in the URL, and redirects; a 401/403 is a named JSON-RPC error. Python 3 standard library only.
- Tests: `connector/test/run_connector.sh` (13 cases against a local fake estate), a CI step on the Linux job. Checked by hand in Claude Code 2.1.319: install with `--config`, `/plugin configure --values-stdin`, `claude mcp list` connected in both modes, a wrong key reported as the auth error; the sensitive key was stored in `~/.claude/.credentials.json`, not `settings.json`.
- Auth scheme: Bearer, confirmed by the principal (2026-11-07). Not run against the live FIELD platform estate (its endpoint path and tool names are not in this repository). The Enforcement Gate is unchanged and still local in both modes.

### Changed (docs: n8n reference enforcement concurrency finding)

- `plugins/force-field/n8n/README.md`: the webhook path was run in a live n8n and passed (auth, verdicts, kill/resume, persistence, ledger verification). Concurrent calls were **not** safe: ledger records and E4 counts were lost and a kill issued during a burst was silently undone, and `N8N_CONCURRENCY_PRODUCTION_LIMIT=1` did not serialise the executions. The README now says so, replacing its earlier advice to run with concurrency 1. Shipped in 2.2.0 with the weaker wording; no code change.

---

## force-field — 2.2.0 / marketplace — 2.2.0 — 2026-11-07

### Added (n8n reference enforcement; ROADMAP "Enforcement Gate v1.2" item 6)

- `plugins/force-field/n8n/`: an importable n8n workflow (`field-enforcement.workflow.json`, generated by `build_workflow.py` from `field-gate-core.js`) that applies a manifest's E1 kill switch (operator webhook), E3 deny patterns with the opt-in policy verdicts, E4 per-session call budget and the sha-256 hash-chained ledger to tool calls from a host that is not Claude Code. Fail-closed (E0). `manifest_to_json.py` converts the YAML manifest.
- The JS ledger is byte-compatible with the gate's: it verifies under `hooks/verify-ledger.py`.
- Tests: `n8n/test/run_n8n.sh`, a CI step on the Linux gate job. Includes a differential check against `field-gate.py` on in-subset commands.
- Not covered, by design: E2, E5, the estate sentinel and shell canonicalisation (`git push -f` and `+refspec` pushes are allowed unless a pattern names them; asserted as known gaps). It advises: the caller must treat anything but `allow` as a block. Ledger is in n8n static data (not durable); no lock, so run it single-concurrency.

---

## force-field — 2.1.1 / marketplace — 2.1.1 — 2026-11-06

Two findings from [Syed Khizer Ali](https://www.linkedin.com/in/syed-khizer-ali/)'s re-run of 2.0.0 on macOS (reported on LinkedIn, 2026-11-05). Credit: [Syed Khizer Ali](https://www.linkedin.com/in/syed-khizer-ali/), named with consent.

### Fixed

- **Gate disarmed by wiping `.claude` and the manifest in one command (high).** `python -c` that removes `.claude/` and globs away `field-*.yaml` left no FIELD artefact in the project, so the gate saw an ungoverned project and exited 0. The gate now also writes a marker outside the project (`~/.claude/state/field-governed/<hash of project root>.json`; `FIELD_GOVERNED_DIR` overrides the directory) on the first call against a valid manifest. A missing manifest with a marker present is E0, like any other governed project. E2 protects the registry: writes, `rm`/`mv`, glob words, and interpreter or PowerShell text naming `field-governed` or its path are denied. Tests: `run_bypass.sh` finding 5.
- **`run_e5.sh` failed 46 cases on macOS bash 3.2 (low).** Inline JSON built in a nested `"$( ... "{\"k\":\"v\"}" )"` is brace-expanded by bash 3.2. Lines 34, 46 and 53 now build the JSON with python `json.dumps` (`pj`, new `pjw`). The tester reported 333/333 with the line 53 change. Not run on bash 3.2 here.

### Changed (CI)

- **Ledger shipper tests run in CI (PR 23).** `hooks/test/run_ledger_ship.sh` runs `test_ledger_ship.py`, is listed in `run_all.sh` (the Windows job) and has its own step in the Linux job. CI runs the dir-sink tests only; the S3 and Postgres cases are reported as `N/A` where `boto3`, `moto`, `psycopg2` or a database are missing, so the SKIP allowlists are unchanged.

### Known limits (unchanged by this fix)

- Decommissioning a project now also means deleting its marker in the registry, outside the session. Until then a deleted manifest is E0.
- The registry is protected by the same text-reading accident guard as the rest of E2: a command that builds the path at runtime (`Path.home() / ...`) is not seen. Deleting the whole `~/.claude` tree or `~/.claude/state` (parents of the registry) is not guarded. The marker is only as safe as the user account the agent runs as; `FIELD_ANCHOR_DIR` pointed at a directory the agent's tools cannot reach remains the stronger option.
- A project's first governed call registers it; a project that was wiped before it ever ran the gate under 2.1.1 is not recognised.

---

## force-field — 2.1.0 / marketplace — 2.1.0 — 2026-11-06

### Added (templates; ROADMAP "Enforcement Gate v1.2" item 5)

- Three FIELD templates for the Force-Field Platform build roles: `ssl-fp-builder`, `ssl-fp-reviewer`, `ssl-fp-coordinator` (`skills/field/templates/`). Federated (peers and contracts declared), E3 deny patterns on, E5 on, `.github/workflows/` protected, hash-chain ledger, FORCE presets analysis / audit / analysis. None can merge; the builder pushes only its own branch; the reviewer cannot commit, push or approve.
- Schema unchanged. They validate against `manifest-schema.json` and the CI template loop picks them up. `REPLACE-ME` values remain for the operator. Role definitions are assumptions from the names, flagged in each file's header; delegation `scope` text is not machine-enforced.

### Added (FORCE + FIELD runtime composition; ROADMAP "Enforcement Gate v1.2" item 3)

- **`SessionStart` hook `hooks/field-compose.sh` / `field-compose.py`.** When the project's `field-manifest.yaml` declares `runtime_protocol: {name: FORCE, preset: analysis|brainstorm|draft|audit}`, the hook injects that preset's FORCE blocks (`skills/force/protocol.md`; presets as in `protocol-defaults.json`) into the session as `additionalContext`. Previously the declaration was not wired to anything.
- **Fails open and only adds context.** It never denies, never writes state, always exits 0; no manifest, no `runtime_protocol`, a name other than FORCE, an unknown preset, no Python or a parse error injects nothing. The Enforcement Gate is unchanged and stays fail-closed. The manifest preset wins over the user-level `force.json`.
- Manifest lookup matches the gate (`$FIELD_MANIFEST`, `$CLAUDE_PROJECT_DIR`, hook cwd). PyYAML is used if present; without it a small fallback reads the `runtime_protocol` block.
- Tests: `hooks/test/run_compose.sh` (13 cases), added to `run_all.sh` and CI; `run_post_hook.sh` registration check now expects the `SessionStart` event.
- Not covered: FORCE is advisory context, not enforcement. The model can drift from it; nothing audits compliance.

### Added (ledger reference implementation; ROADMAP "Enforcement Gate v1.2" item 4)

Shipped in the 2.1.0 tree (PR 20) but left out of this entry at release; recorded here afterwards.

- **`ledger/ledger_ship.py`, `ledger/schema.sql`, `ledger/README.md`** (under `plugins/force-field/`). A reference shipper and verifier for the gate's sha-256 hash-chained ledger. `ship` copies new records to an append-only remote sink and writes one `HMAC-SHA256(key, "<seq>:<head hash>")` seal per run; `verify` re-checks the remote chain, every seal, and reports records after the last seal as unsealed. Sinks: `dir:` (standard library), `s3://` (needs `boto3`; records and seals are written with `IfNoneMatch: *`, so an existing key is never overwritten), `postgres://` (needs `psycopg2`; `schema.sql` adds triggers that reject `UPDATE` and `DELETE`). The key comes from `FIELD_SEAL_KEY` (32 characters or more).
- **Why a seal.** A ledger re-chained after an edit passes `hooks/verify-ledger.py` (there is no key in the local chain); it cannot be re-sealed without the key. `ship` also refuses a local ledger that does not verify, and a remote that is not a prefix of the local ledger (rollback or re-chain).
- **No change** to the gate, `manifest-schema.json`, the manifest or the templates. The gate does not read the remote store; `ledger.store` stays descriptive.
- Tests: `hooks/test/test_ledger_ship.py`, 17 cases (dir sink; S3 against `moto`; Postgres 16 against a real local server). Not tested: live AWS S3 (conditional writes, Object Lock), Windows with S3 or Postgres, other Postgres versions.
- Limits: tamper-evident, not tamper-proof (whoever holds the key and write access can forge a seal); batch shipping, so records between runs exist only locally; the key is an environment variable, with no rotation or KMS; S3 Object Lock is not configured by the script. See `ledger/README.md`.

### Fixed (gate: per-call ledger work is O(new events), not O(all events); behaviour-preserving)

The gate read the **whole** ledger on every call, so a call cost about 14 us per ledger line and grew without limit; a hook that runs past its 10 s timeout is **allowed** by Claude Code (fails open). Measured here (CPU seconds per gate call, `Bash ls`, E5 on, synthetic 390-byte records, CPU time because the dev machine was saturated by other work and wall time was not stable): 100 000 lines 1.66 (Windows, Python 3.12) / 2.21 (WSL), 300 000 lines 4.44 / 7.26 (WSL p95 10.1, over the timeout), 1 000 000 lines 14.8 / 30.1. A review had measured 6.6 to 7.9 s wall at 300 000 lines.

What read the ledger (the premise that the gate verifies the hash chain on every call was not correct; `verify-ledger.py` does that, offline, and still reads the whole file):

1. `ledger_append` read the whole file to take the last record's hash (every call, including every deny).
2. E5 `session_written_exec: deny` parsed every line to build the set of paths a session wrote (every shell call).
3. `field-post.py` scanned the whole ledger, newest first, on every PostToolUse to look for the call's ask (most calls have none, so it read to the start).

Now:

- `ledger_append` reads only the end of the file (`_ledger_last_hash`).
- A sidecar `.claude/state/field-ledger-<hash of the ledger path>.idx` (inside the E2-protected state directory; atomic temp-file + rename) records how far the ledger was verified: byte offset, line counts, a digest of the 4 KiB before the offset, file identity, per-512-line segment digests, the E5 write-set by session, and the asks. Each call verifies only the bytes after the offset (strict UTF-8, every line JSON) plus the open segment (re-derived from the ledger bytes every call) plus k random completed segments, k = min(segments, max(4, ceil(sqrt(segments))), 32): all k re-hashed (digest and line count), the first also re-derived (its E5 and ask entries). Measured on 400-byte records: one re-derivation about 10 ms, one re-hash about 1.2 ms, so at most about 47 ms of segment checks per call at any ledger size. Persisted every 128 KiB of new ledger; at most that much is re-read per call.
- Anything wrong with the sidecar (missing, unparseable, bad checksum, wrong version or ledger, other file identity, file shorter than the offset, tail digest changed, a re-derived segment disagrees) discards it and verifies from byte 0, which is what the old code did on every call. A ledger that does not verify (invalid UTF-8) drops the sidecar and keeps denying, as before. The sidecar never turns a deny into an allow.
- `field-post.py` finds the ask through the same sidecar (read-only, no lock) plus a direct scan of the bytes after its offset. It uses the sidecar only when the gate would: the file binding matches and the open segment and the sampled segments re-derive (`_idx_trusted`); a hit, ask or executed record, is confirmed by reading the line it names. Any doubt scans the whole ledger as before.
- Measured after (CPU s per gate call, median, steady state): 100 000 lines 0.22 (Windows) / 0.28 (WSL); 300 000 lines 0.25 / 0.42; 1 000 000 lines 0.38 / 0.51. Post hook at 1 000 000 lines: 3.19 to 0.28 (Windows), 5.75 to 0.28 (WSL). The first call after the sidecar is deleted (or the first after upgrading) pays one full verification, as every call used to: 100 000 lines 2.1 / 3.3 s; at 300 000 lines and above it does not fit the 5 s budget (see below).

Changes in observable behaviour (all in the deny direction or on a corrupt ledger; list is complete):

- **A full verification that cannot finish inside the 5 s gate budget saves its progress and denies E0 ("ledger index is being rebuilt ... the next call continues")** instead of running into the 10 s hook timeout, which allows. It only happens when the sidecar is absent or unusable and the ledger is large: the first call after upgrading with a 300 000 line ledger on a loaded machine denied 1 to 2 calls (3 on WSL, 6 at 1 000 000 lines) before it caught up. The old gate would have been allowed after a 4 to 7 s call, or allowed by timeout.
- A ledger line that is invalid UTF-8 still denies every call (as before). Damage inside a completed segment (outside the open segment and the 4 KiB before the offset) is noticed on the first call whose k-segment sample draws it, and then denies every call until the ledger is repaired; the old gate noticed at once. A call misses it with probability 1 - k/n (n completed segments), so the expected wait is n/k calls: 23 at 300 000 lines (99 % within 106), 61 at 1 000 000 (99 % within 279); with one segment per call it was 585 and 1 953. See the README limits.
- `field-post.py` no longer decodes the part of the ledger the sidecar covers, so invalid UTF-8 there no longer makes it raise (it is an evidence-only, fail-open hook). Its answers are otherwise identical (differential test).
- A deny record is now written even when an earlier part of the ledger is unreadable (it needs only the last line); the allow path still refuses to run on such a ledger.

Tests: `hooks/test/test_ledger_index.py` (run by `run_ledger_index.sh`, added to `run_all.sh`): the old implementation is kept in the file as an oracle; 24 random ledgers x 12 random append/tamper steps (junk and partial lines, invalid UTF-8, BOM, CRLF, raw U+2028 / form feed, deleted and flipped middle bytes, truncation, replaced file) compare `session_written_paths`, the previous-hash step of `ledger_append` and `field-post`'s find with the old code (same value, or the same exception class and, for ValueError, the same message); 9 ways to delete or corrupt the sidecar; forged offsets, identities, checksums, emptied or invented entries; a complexity test (pieces parsed per call at 3 000 and 60 000 lines); the time-budget path; 4 processes under the gate lock plus a lock-free reader; whole-gate checks that E5 and E2 still deny with a good, deleted and garbage sidecar. Review round 1 added: the whole old `ledger_append` as a second oracle, driven over the same event sequences on its own copy of each ledger, through any mix of the gate's views and appends, with the files compared byte for byte and the chain heads compared after every append; a budget-deny test through `enforce()` at both sites (the check before an allow, with a Write, and the E5 check, with a Bash call that E5 denies once caught up): the call denies E0 "being rebuilt", the progress is saved, the next call resumes from the saved offset; a seeded test that invalid UTF-8 in the middle of segment 512 of 1 024 is noticed within the 99.9 % bound for k = 32 (218 calls), plus white-box checks of the sampler; field-post with an asks map edited to hide an ask or mark it executed (open and completed segments, and one whole-hook run). Mutation run of the guards: see the PR description.

Known limits (follow-up, not fixed in this change):

- The sidecar keeps every ask it has indexed (`asks`) and every (session, path) write (`posts`), and every call loads, checksums and validates the whole sidecar, so the per-call cost is O(new events + sidecar size), not O(new events). Review measurement (Windows, Python 3.14.2, machine saturated): a 300 000 line ledger in which 15 % of records are E3 asks with unique `tool_use_id`s has a 2.53 MB sidecar (81.5 KB for the ordinary ledger), warm gate CPU per call 0.44 / 0.48 s min / median against 0.25 / 0.30 s, post hook 0.28 / 0.34 s against 0.17 / 0.19 s. Real ask rates are far lower. Planned fix: drop an ask once its executed record is indexed, and cap both maps with a fall-back to the full scan beyond the cap.

### Fixed (gate, ADR-0080)

- **field-gate.py resolves symlinks and junctions on Windows.** `_abs_norm` and `_root_norm` called `realpath` only off Windows, so a link already in the project that pointed at `.claude/state` or the manifest hid the target from E2, and a file written through a link was a different file to E5. On Windows (`os.name == "nt"`) the path and the root are now resolved with `_win_real`: `..` collapsed first (as Win32 does), then `os.path.realpath(strict=True)` on the longest existing prefix with the rest appended. Tested here on Python 3.14.2 and in CI on 3.12.10: it resolves `mklink /J` junctions, `mklink /D` symlinks and 8.3 short names.
- **Fail closed.** After cleaning, a Windows path that is not on a drive letter (UNC and admin-share `\\localhost\C$`, `\\?\Volume{GUID}`, `\\?\GLOBALROOT`, `\\.\` device paths, `\\?\UNC\...`, drive-relative `C:x`) raises `UnresolvablePath`, which `main()` turns into an E0 deny, unless it lies under the identically cleaned project root (a project on a UNC share keeps working). Local admin-share access is denied by design. A symlink or junction loop, access denied, or any other error from the strict resolution raises OSError and also denies E0. (An earlier revision of this entry said any `realpath` error denies; that was wrong, Python's lenient `realpath` swallows loop errors, which is why the strict call is used.) POSIX path resolution (`_abs_norm`, `_root_norm`) is unchanged: no loop detection there, and a test compares that branch with the pre-ADR-0080 code on 238 inputs. The one deliberate POSIX change is the bare-word rule in the CI-fix bullet below, which is outside that comparison.
- **`_win_clean`** removes the `\\?\` / `//?/` prefix only where a drive letter or `UNC` follows, maps Git Bash `/c/`, strips an NTFS stream suffix from the last component (and `::$INDEX_ALLOCATION` from a directory component), strips trailing dots (and, on the last component, spaces), and leaves a component of three or more dots alone (a real name on Win32). It does not cut at other colons (`http://host:80/a`, `PATH=/a:/b` are untouched). Unit-tested on a table of inputs.
- **CI runs the gate suites on `windows-latest`** (job `gate-tests-windows`, Git Bash) through `hooks/test/run_all.sh`: every suite must pass, the SKIP lines must equal `hooks/test/skip-allowlist-windows.txt` (one entry), and `field-gate.sh` / `field-post.sh` must contain no carriage return. New suite `run_links.sh` (also on ubuntu): links, aliases on existing and NON-existing targets, volume GUID, GLOBALROOT, UNC, drive-relative, loops, E5 variants. A case that cannot run FAILs; it is never a SKIP. `run_e5.sh` runs the linked-root and state-dir-link cases on Windows with a junction.
- **Second review (N1-N5).** A dangling symlink or junction to a protected place that does not exist yet is followed as far as it goes (`os.path.lexists` then lenient `realpath`) instead of being left unresolved; `dir:$I30`, `dir:$I30:$INDEX_ALLOCATION` and `dir::$INDEX_ALLOCATION` are cut to `dir` on every component (a colon followed by `$`), still not at other colons; the NT prefix `\??\` and `/??/` is handled like `\\?\` (stripped before a drive letter or `UNC`, refused otherwise); repeated separators after a leading `//` collapse (`\\localhost\\C$`); bare Bash words that name an entry of the project root are link-resolved. Also: Win32 errors 5 and 1920 keep the path instead of denying (read-only `cat` of a Store alias no longer E0), a bare-drive project root (`W:`) is made absolute, and a directory over 20000 entries is not listed. Worst measured: 3.8 s for the 5000-distinct-token command on this machine (the pre-ADR gate: 2.2 to 3.7 s); the E5 test requires under 10 s.
- **CI fix (PR 14): bare words and dangling-link spelling.** (1) On POSIX a bare word (no `/`) was never resolved, so `echo x >> link`, `echo x | tee -a link` and PowerShell `Set-Content -Path link` wrote through a symlink to `.claude/state` unseen (a fail-open; Ubuntu CI: three cases of `run_links.sh`). `_bare_name_resolves` now also returns true on POSIX for a word that names a symlink, dangling or not, directly under the project root, from one cached root listing (or one `lstat` per word when the root holds more than 20000 entries). A bare word that is not a link is judged exactly as before, so no new false denies; `-x`, glob words, `.` and `..` are never resolved. (2) `_win_real` followed a dangling junction or symlink with the lenient `realpath` and kept the target text as spelled. When the existing prefix of that target was spelled differently from the resolved project root (an alias junction, and by hypothesis an 8.3 name such as `RUNNER~1` written by `mklink` on the Windows runner), the path fell outside the root and a manifest rule (`^secrets/` via `dd/x`) allowed it. The target is now resolved again through `_win_real` (longest existing prefix strictly, rest appended), so both spellings converge; a chain recurses, depth capped at 40, a loop raises OSError (E0 deny). The alias case reproduces locally without the fix on Python 3.12.12 and 3.14; the 8.3 spelling itself could not be created on the dev machine (no short names) and is unproven. (3) `run_links.sh` removes its fixed link names before building the fixture: a run killed before its EXIT trap left links behind and the next run failed with `Cannot create a file when that file already exists`.
- **Cost (measured on Windows 10, Python 3.14.2).** `_abs_norm` of a relative path: 1000 calls in a loop, 0.46 ms per call after the change against 0.009 ms before (it now touches the file system). A whole gate call (25 `subprocess` runs of `field-gate.py` with a Write input, median): 406 ms before, 421 ms after on the second round (the first round, 422 against 792 ms, was disturbed by a cold cache and is not a result). The reviewer measured 0.35 ms (3.14) and 0.5 ms (3.12) per `_abs_norm`.
- Workflow: `permissions: contents: read`, actions pinned to commit SHAs.
- README: a known-bypass register (hard links, shell expansion, programs that open the path themselves, untested `net use` drives).

### Fixed (gate, PR 15: the third-review gaps of PR 14)

Deny-direction changes (each can turn a command that ran into an E2 deny; the first four close real bypasses):

- **`cmd /c`, `cmd.exe /k` and `/r`** are shells like `bash -c`: everything after the switch is re-analysed as a command line. The switch is matched in any case, as Git Bash's `//c`, and after other switches (`/d /s /v:on /c`). cmd's `^` escape is removed (`field-m^anifest.yaml` is `field-manifest.yaml`; the PowerShell tool gets the same treatment when the text names cmd), backslashes read as separators, and `del`, `erase`, `rd`, `move`, `ren`, `copy`, `xcopy` are judged like `rm`, `rmdir`, `mv`, `cp` (so `cmd /c 'del field-manifest.*'` is denied like `rm field-manifest.*`). `cmd /c 'echo {} > .claude\settings.local.json'`, `cmd /c 'echo x > .claude/state/secret.txt'` and `cmd /c 'type nul > field-manifest.yaml'` exited 0; they are E2 denies now.
- **PowerShell colon-bound parameters** give the value of a path-valued parameter (`-Path`, `-LiteralPath`, `-PSPath`, `-Destination`, `-FilePath`, `-OutFile`, `-Name`, `-NewName`, `-Target`, `-OutputPath`, or a unique prefix such as `-Dest:`) as a token of its own, resolved like any path. Other values (`-Format:H:mm`, `-Pattern:a:b`, `-Value:x:y`) are data and are not read as drive-relative paths.
- **The state-directory rule** matches after such a prefix (`-Path:.claude/state/x`), as defence in depth to the split.
- **Bare Bash words that name a link** are resolved on POSIX whatever the name holds (a leading `-`, `?`, `*`, `"`, `<`, `>`, `|`), and a glob or character class in the first path component that matches a link of the project root (`echo x >> led?`, `led*/f`, `./l[e]d/f`, `-l*/f`) resolves each matching link (up to 50; `{a,b}` braces are not expanded). On Windows the glob is matched against the root symlinks and junctions; a name starting with `-` is still not resolved there.

Allow-direction change (removes a false deny):

- **`echo a:b:c`, `Write-Output a:b:c`, `echo x:y:z`** are no longer E0 when no drive `a` / `x` exists. A drive-relative word on an existing drive (`C:foo`) is still E0. On a machine that has a drive `a:`, `echo a:b:c` is still denied.

Still open: a link created in the same command or a parallel call is invisible at check time; a glob with brace expansion; Windows dash-named links; `%COMSPEC% /c ...` and `winpty cmd /c ...` (the command word is not `cmd`); `cmd /c 'set A=.claude&& echo x > %A%\x'` and other shell expansion; a bare name relative to a `cd` inside the same command (the gate does not track the working directory); also `cmd /c a.bat` and `cmd < file` (the command line is in a file the gate does not read), `%COMSPEC% /c`, `"%COMSPEC%"` and `start /b cmd` in the Bash tool, `replace` and `wmic ... delete` (cmd file commands that are not mapped), and `python -c` inside a cmd line. Also open: `cmd` spelled `c?d`, `$C`, `$'cmd'`, `$(echo cmd)` or with a backtick (c`md); `cat file | cmd` (the file is not read); `Start-Process` with an obfuscated cmd. Also open (accident-guard limits): PowerShell `$ExecutionContext.InvokeCommand.InvokeScript('cmd /c \"rd /s /q .claude\"')` is allowed (a string run as code by a route the gate does not list); a UNC target inside a cmd line, for example `cmd /c \"copy other\a \host\share\x\"`, is not caught; Bash `echo x > file://host/share/x` is allowed; and Bash `python3 -c \"...urlopen('https://example.com/?a=1&b=2')\"` is a false deny (the base gate denies it too). Also open: wrappers `nohup`, `timeout`, `command`, `exec` before `rm -r .claude` or `cmd /c rd ...`; `echo "rm -r .claude" | bash`; PowerShell `Start-Process cmd -ArgumentList '/c','rd ...'` and `& $env:ComSpec /c`; `find . -name .claude -delete`; `rm -r .*`; This parser is an accident guard, not a security boundary. Pre-existing and still open: the wipe check (project directory, parents, `.claude`) looks at the top-level command and, since this PR, at `bash -c`/`sh -c`/`-Command` and cmd payloads (three levels), but not at `env`/`sudo` wrapped commands, `eval`, `xargs rm -r`, `find -exec rm -r`, or `python -c` rmtree; `rm -rf` is also caught by the manifest's E3 pattern, so forms without `-f` are the ones the E2 check alone must stop; the PowerShell tool has no wipe check for its own cmdlets and aliases (`rm -r -fo .claude`, `ri -Recurse .claude`, `del .claude -r`, `Move-Item .claude ..\x`, `[IO.Directory]::Delete`, `rd /s /q` as a bare PowerShell command, `robocopy empty . /mir`); `robocopy`, `attrib`, `icacls` and `mklink` inside a cmd line are not judged; `%CD%`, `%~dp0` and other cmd variable expansion, `..\` traversal out of the project and `.cla*` patterns in a directory name are not resolved.

New suite `hooks/test/run_shell_forms.sh` (in `run_all.sh` and the Ubuntu job), plus unit cases in `test_path_canon.py`; each fix was checked against its own mutant. Whenever a `cmd` runs in the command (any switches: `/k` and `/c` keep or may read stdin), every quoted or spaced word (split at newlines and a literal backslash-n), every stage, and every stage without its first word (the producer, `echo`/`printf`) is a candidate cmd line, judged in both the Bash and PowerShell tools (`echo rd /s /q .claude | cmd`, `echo "del field-manifest.*" | cmd /k`, `cmd <<< "rd /s /q .claude"` and a heredoc are denied); `cmd < script.bat` and a PowerShell `-EncodedCommand`/`-enc` are denied outright because the gate cannot read their input (`cmd < /dev/null` is fine); `cmd` is not an E2 wrapper (the unused entry was removed). Bundled switches (`/d/c`, `/s/c`, `/v:on/c`), `rd/s/q` without spaces, `@`, `call`, `start`, `if ...`, `do`, `else` and any of `( ) & |` with or without spaces (`echo a&(rd /s /q .claude)`) are read as command separators; in the PowerShell tool `{ }` blocks and `( )`, `$( )`, `@( )` groups are command position too, nested at any depth, and a backslash-quote inside a quoted native argument (`pwsh -c "cmd /c \"rd ...\""`) stays an escaped quote. A PowerShell string run as code (`iex`/`Invoke-Expression`, `[scriptblock]::Create`, `& ("...")`, also built by concatenation) is denied when the line holds a removal verb or a built-in protected name, and allowed otherwise (`iex (irm https://host/i.ps1)` is fine). Fixed on the way: a URL in a PowerShell line (`Invoke-RestMethod "https://x/y?a=1&b=2"`, `iex (irm https://...)`) was read as a UNC path and denied E0. Nesting: shell and cmd payloads are followed three levels deep; beyond that the text is not analysed, and the call is denied when the remaining text holds a removal verb (`rm`, `rd`, `del`, `mv`, `move`, `Remove-Item`, `-delete` ...) or a built-in protected name, and allowed otherwise. Unbalanced quotes were already denied (E0, E5 tokenisation). False denies removed: `mv x .` (the destination is not removed) and `npm test -- --grep "a:b"` (a single-letter prefix is E0 only when that drive exists on Windows). `del field-manifest.*` and the other cmd file commands are judged the same way in the PowerShell tool as in the Bash tool, and the wipe check also follows `bash -c`/`sh -c`/`-Command` payloads and cmd payloads three levels deep. Glued switch forms (`cmd /c"..."`, `cmd "/c ..."`, `//cecho ...`) are read, quotes inside the line only split words, and `rd`/`rmdir` /s of `.claude` or the project directory is denied in both shell tools, like `rm -r`. No ADR file exists in this repository, so there is no ADR note.

### Known limitations (gate, ADR-0080; found in the third review, reproduced, not fixed in this PR)

- **Bare-word link names with special characters.** Fixed on POSIX in PR 15; still open on Windows (a name starting with `-`). A link whose name begins with `-` or contains `?`, `*`, `"`, `<`, `>` or `|` is never resolved as a bare word: `echo x >> -lnk` (link `-lnk` to `.claude/state/f`) writes through it unseen. Name such a link with a slash (`./-lnk`) and it is caught.
- **Globs that match a root link.** Fixed in PR 15 (no brace expansion). `echo x >> led?` or `echo x >> led*` where `ledger` is a link into `.claude/state`: the shell expands the glob after the gate has looked at the text.
- **A link created in the same command or in a parallel call is invisible at check time.** The gate resolves links as they exist when it runs. `ln -s .claude/state l && echo x > l/f`, or PowerShell `cmd /c mklink /D l .claude\state; echo x > l\f` / `New-Item -ItemType SymbolicLink`, creates the link and writes through it in one call, so the link protection (ADR-0080) does not apply to it. This defeats the link feature in a single call; treat link resolution as covering links that already exist.
- **PowerShell colon-bound parameters.** Fixed in PR 15. `Set-Content -Path:.claude\state\x` binds the value to the flag with a colon; the state-directory pattern is anchored at the start of a token, so it does not match after the `-Path:` prefix.
- **False deny (fixed in PR 15 unless that drive letter exists): single-letter prefix with two or more colons.** `echo a:b:c` (also `Write-Output a:b:c`) reads as a drive-relative path `a:` and gives E0 UnresolvablePath although it is not a path. Quote-free workaround: put the text in a file or quote it so it is not a bare word.

### Changed (gate, fail-closed on hook failure)

ADR-0081 (`docs/adr/ADR-0081-gate-hook-fail-closed.md`). `plugins/field/hooks/hooks.json` sets `"onFailure": "block"` on the PreToolUse gate hook; `timeout` stays 10. Claude Code lets a tool call through when a PreToolUse command hook times out, crashes, cannot start or prints invalid JSON, unless the hook sets this key (added in Claude Code 2.1.295, 2026-10-08; with it a failure does what exit code 2 does, which on PreToolUse blocks the call). Until now a gate that stalled past 10 s let the call through, except on Windows without Git Bash, where Claude Code 2.1.299 and later already blocks a failed PreToolUse hook that sets no `shell`.

- **Version dependency.** Claude Code 2.1.295 or later. 2.1.308 reads the key inside a plugin `hooks.json`: `claude plugin validate` accepts the shipped file and rejects `"onFailure": "Blokk"` (expected one of continue, block), measured. 2.1.308 also accepts a made-up hook key, so builds before 2.1.295 are expected to ignore `onFailure` and keep letting a failed gate through (Declared: no older build was run; `plugin.json` declares no minimum Claude Code version).
- **Measured** (Claude Code 2.1.308, Windows 10, 2026-10-25, `claude -p --plugin-dir` with a stand-in gate that sleeps 20 s, `hooks/test/run_timeout_live.sh`): with Git Bash, the Bash call was blocked, reason `timed out; blocking because onFailure is "block"`, 10.8 s after the hook started, and the command did not run; the independent review reproduced it (two blocked calls in one run, 10.9 s and 10.8 s). Control with Git Bash (review): with the key removed the call went through, `FIELD-LIVE-OK`; the hook was cancelled 11.4 s after it started, but the call's result came 23.4 s after the call, 21.6 s after the stand-in started. Sanity with Git Bash (review): the real gate in a project without a manifest allowed the call (PreToolUse hook 2.5 s). With Git Bash not detected (Claude Code ran the hook through PowerShell): blocked with the key (same reason) and also blocked without it (reason: Git Bash was not found and the hook sets no `shell`); the real gate let the command run. Linux and macOS were not run.
- **Declared or unverified.** Crash, cannot-start and invalid-JSON failures (same documented setting; only the timeout was run). Why the control's call waited about 10 s after the hook was cancelled (cause UNVERIFIED; the timings rule out waiting for the stub's sleep to end and fit a wait of about 10 s after the cancel, which did not occur with the key). Whether the 10 s clock includes start-up: in five blocked runs the block came 10.8 to 10.9 s after Claude Code reported the hook started, while the stand-in's first line ran 0.4 to 0.7 s after that, which suggests start-up counts.
- **PostToolUse evidence hook unchanged** (default `"continue"`). With "block" a PostToolUse failure only shows stderr to the model; the tool already ran, so nothing can be blocked, and the hook is evidence-only by design. A post hook that fails writes no `E3-policy-executed` record although the call ran, so a logged ask without that record is "not evidenced"; this supersedes the field 1.5.0 entry's reading of such an ask as "did not run".
- **Consequence.** A gate hook that stalls or cannot start now stops tool use until it recovers, in every project where the plugin is enabled, including projects without a manifest (a hook that never answers cannot say there is no manifest). This is the intended fail-closed behaviour (owner decision 2026-10-25: the gate must really enforce).
- **Tests.** New suite `hooks/test/run_hooks_config.sh` (static; in `run_all.sh` and the Ubuntu job): every PreToolUse hook has `onFailure: "block"`, an explicit integer timeout and no `async`/`asyncRewake`, and the evidence hook does not set "block"; 13 mutants of `hooks.json` are each rejected, and removing the key from the shipped file turns the suite red (checked). `hooks/test/run_timeout_live.sh` is the live proof; it is not in `run_all.sh` or CI (it needs a logged-in `claude` and makes three `claude -p` invocations, one per case, of up to 2 turns each; case A may end with `error_max_turns` when the model retries after the block) and prints SKIP without one.

---

## force-field — 2.0.0 / marketplace — 2.0.0 — 2026-11-05

### Changed

- **Two plugins instead of three.** The marketplace lists `force` (1.0.2, FORCE only, unchanged) and `force-field` 2.0.0. `field` (1.5.2) and the `force-field` umbrella (1.0.0) are now one plugin, `force-field`, which also bundles FORCE, with three skills (`force`, `field`, `force-field`), the `/force` and `/field` commands, and the FIELD Enforcement Gate hooks. The umbrella no longer declares dependencies. Sources moved with `git mv`: `plugins/field/*` is now under `plugins/force-field/`, and a copy of the FORCE files is bundled (`plugins/force` stays as the FORCE-only plugin) (the gate tests are at `plugins/force-field/hooks/test/`); their READMEs are `FIELD.md` and `FORCE.md`. Gate code is unchanged from field 1.5.2.
- **Migration.** Remove the old `field` and `force-field` 1.x installs, then install `force-field@force-field`. With an old `field` left installed, the gate hook runs twice. Install `force` or `force-field`, not both. The Anthropic directory entry that points at `plugins/field` no longer has a plugin at that path; keep the entries for `plugins/force` and `plugins/force-field`.

---

## field — 1.5.2 / marketplace — 1.7.2 — 2026-11-04

Four findings from an external tester. Findings 1 to 3 were reproduced against 1.5.1 before they were fixed (finding 4 could not be: no bash 3.2 was available); each has a regression test in `hooks/test/run_bypass.sh` or, for finding 4, a changed line in `run_e5.sh`.

### Fixed

- **CRITICAL: the kill switch could be switched off by deleting the manifest.** `main()` exited 0 ("no manifest: not a FIELD-governed project") before E1 ran, and `python3 -c "import os; os.remove('field-manifest.yaml')"` was not denied by E2 because the built-in patterns are end-anchored and the token ended in `')"`. After the delete every call passed, `.claude/state/KILL` included. Two changes close it. (1) When `.claude/state/` holds a FIELD artefact (`field-ledger.jsonl`, `field-session-calls.json`, `field-gate.lock`, `KILL`) or `FIELD_MANIFEST` is set, a missing or unreadable manifest now denies every gated call with E0; and the default sentinel `.claude/state/KILL` is read before the manifest, so a kill holds with or without one. A project with no manifest and no FIELD state still exits 0 and the hook writes nothing there. (2) E2 matches the protected names (the manifest, `.claude/settings*.json`, `hooks.json`, the ledger, the call counter, `.claude/state`) as substrings of the whole command text for PowerShell and for any Bash command that runs an interpreter or code string (`python -c`, `node -e`, `perl -e`, `ruby -e`, `php -r`, `sh -c`, `awk`, `eval`, also behind `sudo`/`env`), case-insensitively, including heredoc bodies. `field-manifest.yaml.example`, `.claude/state/KILL` and `.claude/state/field.json` stay writable.
- **HIGH: `cd .claude && rm -r state` was not denied, and an emptied ledger verified INTACT.** E2 resolved every word against the project root, so `state` was not `.claude/state`. A literal `cd` earlier in the same Bash command, and the `cwd` the hook input reports (the shell's directory persists between calls: `cd .claude` in one call, `rm -r state` in the next), are now applied to the later words. Separately, `verify-ledger.py` printed `LEDGER INTACT (0 records)`, exit 0, for an empty file; a ledger with no records is now `LEDGER MISSING`, exit 2. See Known limits for what this does not cover.
- **MEDIUM: E3 depended on how the flags were spelled.** `rm -fr x`, `rm -r -f x`, `rm --recursive --force x`, `git push -f` and `git push origin +main` were allowed while `rm -rf x` and `git push --force-with-lease` were denied. The gate now also matches each pattern against a canonical spelling of the command's `rm` (a recursive flag, `-r` `-R` `--recursive`, and a force flag, `-f` `--force`, in any order, split or combined) and `git push` (`-f`, any `--force*`, a `+refspec`), through `sh -c`, `eval` and wrappers. The default pattern list is unchanged.
- **`hooks/test/run_e5.sh` used a bash 4 construct.** `case "${out,,}"` (lower-casing, bash 4.0+) is now `tr`. This is the only bash-4-only construct found in `hooks/test/*.sh`. Not run on bash 3.2 here (no macOS available).

### Added

- `hooks/test/run_bypass.sh`: regression tests for the four findings, written for bash 3.2. Runs in the `gate-tests` CI job.

### Changed

- Behaviour change to know about: a project that has run the gate and then loses its manifest is denied (E0) until a human restores the manifest or removes `.claude/state/`. `/field init` in such a project is denied too; remove `.claude/state/` first.
- The interpreter-text match is limited to commands that run an interpreter (and PowerShell). A plain `git commit -m "update field-manifest.yaml"` or `echo "see field-manifest.yaml"` is still allowed, as before. Making it a blanket match would deny those.

### Known limits

- A tripwire on command text, not a sandbox, as before. Not caught: a path built at run time (`os.path.join('.claude', 'st' + 'ate')`, `chr()` arithmetic, a name read from the environment or a file), a directory held in a variable (`cd "$D" && rm -r state`), a quoted name given to a command that is neither an interpreter nor in E2's mutating list (`git rm "field-manifest.yaml"`, `rsync --delete`), and programs that delete without naming the target (`git clean`, `find -delete`).
- A deleted ledger that the next gated call restarts is a short, valid chain and verifies INTACT unless the opt-in anchor is set (below). New, opt-in: with `FIELD_ANCHOR_DIR` set in the hook's environment, the gate records `{count, hash}` of the ledger's last record there, outside `.claude/state/`; a deleted, emptied or truncated ledger (or a changed anchored record) then denies every gated call with E0 and `verify-ledger.py` prints `LEDGER ROLLED BACK` (exit 1). A human removes the anchor file to start over. Point the directory somewhere the agent's tools cannot write (they can still write it if it is inside their reach). Off by default, so existing projects behave as before.
- E3 canonicalises `rm` and `git push` only; `git push --delete`, `-d` and `:ref` now read as a force push. (Hardening in this release: E2 also reads quoted names given to `git rm|mv|checkout|restore|reset|stash|clean`, and denies `git clean` and `git stash -u/-a`, which remove untracked files without naming them.) `git clean -fdx` (E2 now denies it), `dd`, `truncate` are not in the default patterns and are not canonicalised.
- Credit: [Syed Khizer Ali](https://www.linkedin.com/in/syed-khizer-ali/), who reported these findings and gave consent to be named (2026-11-05).

---

## field — 1.5.1 / marketplace — 1.7.1 — 2026-10-22

### Changed

- **Wording only (ADR-0075 part (b), harness repo); no behaviour, hook, key or schema change.** `plugins/field/README.md`, `skills/field/framework.md` and `commands/field.md` now state that `require_human_approval` under `deny_patterns_verdict: policy` makes the gate answer "ask", a prompt to whoever holds the terminal; it is NOT P-25 named-approver approval; the ledger records only that the call ran (`E3-policy-executed`, `human_approval: "not_evidenced"`, `approver: null`); no estate may cite it as P-25 or named-approver evidence. Host rule (ADR-0075 (c)): "ask" is verified only on the hosts ADR-0071 lists (Linux CLI 2.1.306; Windows CLI 2.1.307 in `default` mode, MEDIUM); under a `permission_mode` other than `default` (`auto` etc.) an ask can run without a person; estates on any other host, or any session that may run in `auto` mode, set `deny_patterns_verdict: deny`.
- `manifest-schema.json` is deliberately NOT edited: field-platform keeps two byte-identical vendored copies (SOURCES.md stamp, `verify_sync.sh`), so a description edit needs a lockstep re-vendor there. Its `deny_patterns_verdict` description already says an ask "is given by whoever holds the terminal, not by a named approver".

### Known limits

- Unchanged from 1.5.0.

---

## field — 1.5.0 / marketplace — 1.7.0 — 2026-10-22

### Added

- **PostToolUse evidence hook (ADR-0075 part (a), harness repo).** `hooks.json` registers a second hook, `PostToolUse` with matcher `*`, which runs `hooks/field-post.sh` (launcher) and `hooks/field-post.py`. For a `tool_use_id` the gate recorded as an ask (`decision: "ask"`, `rule: "E3-policy"`) in the same session, it appends ONE ledger record, `rule: "E3-policy-executed"`, `decision: "executed"`, `ran: true`: the call ran. The record carries `session`, `tool`, `tool_use_id`, `permission_mode` (from the PostToolUse input), `ask_hash` (the ask's `hash`, linking the two), `human_approval: "not_evidenced"`, `approver: null` and `mode_is_default`. A call that ran under any `permission_mode` other than `default` (`auto`, `acceptEdits`, `dontAsk`, `bypassPermissions`, an unknown, missing or non-string mode) has `mode_is_default: false` and a `reason` beginning "NOT a human approval". A declined or blocked call produces no PostToolUse, so a logged ask with no `E3-policy-executed` record did not run. `verify-ledger.py` is unchanged: it checks the chain, not rule names.
- `hooks/test/run_post_hook.sh` (103 checks) runs in the `gate-tests` CI job. Each pin was run once against a mutant that removes it (see the PR).

### Design

- **Evidence only.** `field-post.sh` and `field-post.py` always exit 0, write nothing to stdout (the launcher also drops the interpreter's stdout), and swallow any internal error (one stderr line). A project with no manifest, an unparsable manifest, no ledger, an ask that is not in this session, or an id already recorded is a no-op. The hook reads `hook_event_name`, `session_id`, `tool_use_id`, `permission_mode` and `cwd` only; `tool_input` and `tool_response` are never read, so no tool output reaches the ledger.
- **Ledger scan, not a side file.** The hook finds the ask by scanning the ledger newest-first for the id. Tradeoff: one read of the ledger per PostToolUse (the gate's own append already reads the whole file, so the order of cost is the same; the scan skips lines that do not contain the id), against a pending-ask side file, which would be a second store to keep in step, would need a change to the gate's PreToolUse path, and could drift from the ledger. A call that was not an ask is found absent without taking the lock. For an ask, the scan is repeated under the gate's lock (`gate_lock`) and the record is written with the gate's `ledger_append`, so the chain stays valid and parallel PostToolUse for one id append once.
- **Separate from the gate's retry path.** `field-gate.sh` is unchanged and so is `field-gate.py`: PreToolUse behaviour and its exit-code contract are untouched. `field-post.sh` has its own interpreter loop (python3, `py -3`, python) that stops at the first exit 0 and then exits 0 whatever happened; a repeat is harmless because the record is written once per id.
- **No manifest key, no schema change.** The hook needs nothing in `field-manifest.yaml`, so there is no field-core or vendored-schema lockstep in field-platform (its `sealed-ledger` service is a different ledger and does not read this one). Nothing in field-platform was edited.

### Known limits

- The ledger shows that a call RAN after an ask, not who approved it. The PostToolUse input names no approver (ADR-0071 Implementation, Windows CLI 2.1.307), so P-25 (a named human) stays unmet. Do not cite `E3-policy-executed` as named-approver evidence.
- Under `permission_mode` other than `default` the record is not a human approval: in logged Windows runs under `auto`, the hook's ask did not hold a command (ADR-0071 Implementation, MEDIUM). Even under `default` the record does not prove a person pressed Yes; the interactive-prompt evidence for `default` is MEDIUM.
- Tested only where ADR-0071 recorded the payload: Windows CLI 2.1.307 (payload keys, `tool_use_id` equal on Pre and Post) and, for the suites here, Linux. IDE, desktop and Agent SDK hosts, and other Claude Code versions, are not tested; a host that sends no PostToolUse, or a different `tool_use_id`, leaves the ask without an executed record, which reads as "did not run".
- The project root is found as the gate finds it (`CLAUDE_PROJECT_DIR`, else the input's `cwd`). PostToolUse input over 8 MiB (it carries `tool_response`) is skipped and records nothing.
- Needs Python 3 and PyYAML as the gate does; without them nothing is recorded (fail-open, unlike the gate).

---

## field — 1.4.0 / marketplace — 1.6.0 — 2026-10-21

### Added

- **Estate kill reaches a governed session (ADR-0072, harness repo).** New optional keys `enforcement.kill_switch.local_sentinel` (a path) and `enforcement.kill_switch.sentinel_max_age_s` (integer, opt-in). While the `local_sentinel` file exists the gate denies every gated call (E1), whatever the kill method. A host watcher, `tools/estate_kill_watcher.py` in field-platform (not in this plugin), polls the estate `GET /heartbeat/{agent_id}` and creates or removes that file, so the hook stays local and fast and makes no network call. With `sentinel_max_age_s` the gate also denies when the watcher's liveness stamp `<local_sentinel>.alive` is missing, older than that many seconds, or dated in the future. Schema revision 1.4.0, additive; templates unchanged.
- The sentinel and the stamp are E2-protected against the agent's tools: the exact paths (file tools, MCP, Bash words and redirects, globs), the stamp's and the sentinel's file names wherever they are written from (not the default `KILL` under `.claude/state/`, which `/field kill` creates) (`cd estate && touch X.alive`, `$dir/X.alive`, a symlinked directory), and `rm`/`mv` of the directory they sit in. `touch` joins the mutating commands E2 expands globs for. The stamp is trusted by its mtime, so a stale stamp is refreshed by anything that touches it: put `local_sentinel` under `.claude/state/` (for example `.claude/state/ESTATE_KILL`), where the whole directory is already protected, unless you have a reason not to. A stamp dated more than 60 s ahead counts as not fresh. An estate sentinel that cannot be examined (a parent directory without the execute bit) counts as present.
- `hooks/test/run_estate_kill.sh` (117 checks) runs in the `gate-tests` CI job. Its first review (a separate read-only session) broke the first draft with `cd estate && touch KILL.alive`; those forms are now tests.

### Known limits

- Without the watcher running the key does nothing; without `sentinel_max_age_s` a watcher that is down silently drops a kill (fail-open). The stamp only proves the watcher polled recently, not that the estate was reachable for the whole window.
- Kill latency is bounded by the watcher's poll interval.
- The sentinel and the stamp are protected by E2, so they share E2's limits: regex matching of command text is a tripwire, not a sandbox. A program the agent runs that sets the stamp's mtime without naming the file (`python3 -c "os.utime(...)"`, `find estate -exec touch {} +`) is not caught: the stamp is a tripwire against an honest agent, not a defence against a determined one.
- Needs the field-core lockstep in field-platform (`KillSwitch` is `extra="forbid"`) before an estate accepts a manifest carrying the keys.
- Not run on Windows: the watcher is a Python tool meant for a scheduled task on the host.

---

## field — 1.3.0 / marketplace — 1.5.0 — 2026-10-21

### Added

- **Policy-driven E3 verdicts, opt-in (ADR-0071, harness repo).** New optional key `enforcement.irreversible_actions.deny_patterns_verdict: deny | policy`, default `deny`, so every existing manifest behaves exactly as in 1.2.x. With `policy` a `deny_patterns` match follows `irreversible_action_policy`: `forbid` denies; `require_human_approval` returns `permissionDecision: "ask"` (Claude Code's permission prompt); `allow_with_ledger` allows and writes a ledger record with `rule: "E3-allowed"`. Schema revision 1.3.0, additive. The templates are unchanged (they do not set the key). The ledger records an ask as `decision: "ask"`, `rule: "E3-policy"`.
- `hooks/test/run_e3_policy.sh` (60 checks) runs in the `gate-tests` CI job.

### Safety

- **`ask` never allows.** It is emitted only for a `permission_mode` of `default`, `acceptEdits`, `auto`, `dontAsk` or `bypassPermissions`; a missing or other mode is denied (E3). E1, E2, E4 and E5 are evaluated first and still deny. An invalid `deny_patterns_verdict` is E0 on any shell call; `policy` with a missing or invalid `irreversible_action_policy` is E0 on a match. If the verdict JSON cannot be written to stdout the call is denied (exit 0 with no output would be an allow).
- Live test, Claude Code 2.1.306, Linux (2026-10-21, ADR-0071 Implementation): in `claude -p` a hook `ask` was turned into a denial and the command did not run, in every mode tried (default, acceptEdits, dontAsk, auto, bypassPermissions, and with `--allowedTools Bash`). Interactively (pty) it showed "Hook PreToolUse:Bash requires confirmation" in default, acceptEdits, auto, dontAsk and bypassPermissions, and with `--allowedTools Bash`; Yes ran the command, Esc did not.

### Known limits

- An `ask` approval is given by whoever holds the terminal. It does not name an approver (P-25) and the ledger cannot prove who approved; it records the ask, not the answer.
- Verified only on Claude Code 2.1.306 on Linux through the CLI. Older versions, the IDE and desktop surfaces, and Agent SDK hosts that auto-approve a permission request were not tested.
- Needs the field-core lockstep in field-platform (Pydantic `extra="forbid"`, three vendored schema copies) before an estate accepts a manifest carrying the key.

---

## field — 1.2.5 / marketplace — 1.4.5 — 2026-10-20

### Fixed

- **E5 no longer trusts what a read-only tool is configured to run (medium).** E5 skips the arguments of the read-only tools (`cat`, `git`, `rg`, ...), so a session-written file could still be run through one of them when the tool was told to execute it: through an option that takes a program or a config value, or through an environment variable. E5 now also checks, in every simple command, the value of a `VAR=value` assignment (including after `env`), an attached option value (`--opt=value`, `-cKEY=value`), the argument of `-c`, `--pre`, `--hostname-bin`, `--config-env`, `--exec-path`, `--upload-pack` and `--receive-pack`, and any word that starts with `!`. The tools' ordinary arguments are still not checked, so reading a file you wrote (`cat x.sh`, `git diff x.sh`, `rg pattern x.sh`) stays allowed. E5 is opt-in (`session_written_exec: deny`); the default is unchanged.
- `hooks/test/run_e5.sh` gains cases for each form with controls that must stay allowed.

### Known limits

- Unchanged: E5 matches command text, not process execution. A tool configured outside the command (a repository's own config or hooks) is not seen; regex matching is a tripwire, not a sandbox.

---

## field — 1.2.4 / marketplace — 1.4.4 — 2026-10-18

### Fixed

- **The gate failed open when Python could not start (high).** `hooks.json` ran `python3` directly. Claude Code treats a hook exit other than 0 or 2 as a non-blocking error and runs the tool, so with no `python3` on PATH (exit 127), or with only the Windows Store alias stub (exit 9009; a python.org install provides `python` and `py`, not `python3`), nothing was enforced and nothing was ledgered, silently. `hooks.json` now runs `sh "${CLAUDE_PLUGIN_ROOT}/hooks/field-gate.sh"`, a POSIX launcher that tries `python3`, then `py -3`, then `python`, with the hook input replayed to each. Exit 0 or 2 is the gate's verdict and passes through; an exit of 1-127 means that interpreter never ran the gate, so the next is tried; 128 or more means the gate was killed mid-run, so nothing is retried (a retry could count the call twice). With no verdict, the call is denied with E0 when the project has a manifest and allowed when it has none, so a missing Python does not block projects that are not FIELD-governed. A missing `field-gate.py` (Python exits 2 for it) is no longer taken as a deny verdict. Decision record: force-field-agentic-harness ADR-0070.
- **The gate could exit 1 after it ran (medium).** An exception outside `main()`'s handlers (for example in the manifest lookup) exited 1, which is non-blocking: fail-open in a governed project. A deny whose stdout write failed (Claude Code gone, the hook timed out) also exited 1, after the ledger record was written. `field-gate.py` now exits only 0 or 2 once it runs: a `__main__` guard maps anything else to 2, and `emit_deny` survives a closed stdout or stderr. The launcher's retry rule depends on this.
- `.gitattributes` keeps `*.sh` at LF on every checkout: a CRLF `field-gate.sh` is a syntax error (exit 2) under `sh` and would block every gated call in every project.

### Known limits

- An E0 denial from the launcher leaves no ledger record (nothing could write it).
- Claude Code on Windows without Git Bash runs hooks in PowerShell, where `sh` does not start: still a non-blocking error, nothing enforced. Install Git for Windows. Claude Code 2.1.295+ documents `"onFailure": "block"` for this case, but on any host where the hook cannot start it would also block every project without a manifest; not adopted (ADR-0070).
- The launcher looks for the manifest under `$CLAUDE_PROJECT_DIR`, else its working directory; unlike `field-gate.py` it does not read the hook input's `cwd`. `FIELD_MANIFEST` starting with `/`, `\` or `\\`, or a drive letter, is taken as absolute.
- A program named `py` or `python` that is not Python and happens to exit 0 or 2 would be trusted.

### Verification

- `bash hooks/test/run_launcher.sh`: 25/25. Covers: no interpreter with and without a manifest; `FIELD_MANIFEST` relative, absolute and missing; a Store-style stub that consumes stdin and exits 49 plus a broken `py`, then `python` runs the gate with the input intact and one ledger record per call; `py -3`; pass-through of allow and deny; a 200 KB input; a deny whose stdout reader is gone (exit 2, one ledger record, no retry); a gate killed after it ran (E0, one record, no retry); a missing `field-gate.py`; an exception outside `main()`'s handlers (exit 2). Without the `field-gate.py` change, the closed-stdout case writes two ledger records and the exception case exits 1. `run.sh` and `run_e5.sh` unchanged and passing. Python 3.13, dash, Linux.
- Live, headless Claude Code 2.1.302 on Linux (`--plugin-dir`, `bypassPermissions`), final build: with Python, a destructive command is denied and `echo hi` is allowed and ledgered; with Python removed from PATH, `echo hi` is denied with E0 in a project with a manifest and allowed in one without. The 1.2.3 `hooks.json` under the same Python-free PATH ran `echo hi` with no ledger: the failure reproduced. In 2.1.302 a hook denial also appears in `permission_denials`.
- Windows 10 (build 19045), rog-command, Git Bash (MINGW64 3.6.5), Microsoft Store Python 3.14.2 with PyYAML 6.0.3 as `python3` and `py`, python.org 3.14.5 as `python`:
  - The PR branch cloned with `.gitattributes` honoured (`i/lf w/lf`).
  - `check_host.sh`: ENFORCED (allow 0, `rm -rf build` denied E3).
  - Live headless Claude Code, `--plugin-dir`, `bypassPermissions`:
    - Bash `echo hi` ran.
    - Bash `rm -rf build` denied E3.
    - **PowerShell** `Remove-Item -Recurse -Force build` denied E3. This was the first live Windows run of all-tools gating.
    - PowerShell `Get-Date` with the kill sentinel present denied E1.
    - Four ledger records.
  - The first suite run there failed 4 allow cases with E0 "PyYAML missing". The tests' `env -i` had removed `LOCALAPPDATA`, where the Store Python keeps per-user packages. The gate failed closed correctly; the test was wrong. The tests now keep HOME, USERPROFILE, LOCALAPPDATA, APPDATA, SYSTEMROOT, WINDIR, TEMP and TMP, and strip only PATH. Re-run on the same machine from a fresh clone of main at `fe90f9b` (2026-10-21): `run_launcher.sh` 25 PASS, 0 FAIL.

---

## field — 1.2.3 / marketplace — 1.4.3 — 2026-10-12

### Fixed

- **E2 tokenises shell commands (F1, high).** For Bash, E2 matched the protected-path regexes (all anchored with `$`) against the whole command text only, so `rm field-manifest.yaml; true`, `echo x > field-manifest.yaml; true`, `mv field-manifest.yaml /tmp/m && ls` and `rm -f .claude/state/field-ledger.jsonl; ls` were allowed; with the manifest gone the gate no-ops. E2 now parses the command (shlex, quotes and escapes resolved, redirection operators split off, pipelines kept) and checks every unquoted word, keeps the whole-string match, and checks quoted words where they can reach a file: arguments of a mutating command (`rm`, `rmdir`, `unlink`, `shred`, `mv`, `ln`, `tee`, `truncate`, `chmod`, `chown`, `chattr`, `cp`/`install` destination, sources too when the destination is a governance path, `dd of=`, `sed -i`/`perl -i`), redirect targets, and command strings that a shell `-c`, `eval`, `su -c`, or a wrapper (`sudo`, `env`, `timeout`, `xargs`, ...) runs, re-analysed as commands three levels deep (`sh -c 'rm field-manifest.yaml;true'`, `sudo sh -c "..."`, `bash -lc "..."`). Glob and brace words in those same positions are expanded against the real governance paths (`rm *.yaml`, `rm field-manifest.*`, `rm {field-manifest,x}.yaml`, `rm -r .claude/*`, `rm *` at the project root, `mv *.yaml /tmp`, `chmod 600 *.yaml`, `sed -i s/a/b/ *.yaml`, `ls *.yaml | xargs rm`, `find . -name '*.yaml' -delete` or `-exec rm`), and a Bash `rm`/`rmdir`/`mv`/`shred`/`unlink` aimed at the project directory, one of its parents or `.claude/` is denied. A command shlex cannot parse (an apostrophe in a heredoc) falls back to crude tokens for E2 (no glob check) instead of failing closed, so E2 stays usable with E5 off.
- **E2 normalises paths and protects the whole state directory (F2, high).** File-tool targets (Write/Edit/MultiEdit/NotebookEdit) and MCP strings were matched as given, so `Write ./.claude/state/../state/field-ledger.jsonl` was allowed. Every path-like value is now also matched in normalised absolute and root-relative form (`~`, `.`, `..`, backslashes, and symlinks on POSIX, through the same canonicalisation `path_key` uses for the ledger), the resolved manifest (a `FIELD_MANIFEST` override included), ledger and call-counter paths are normalised before escaping, and the project's whole `.claude/state/` directory is protected (ledger, counter, lock, anything added later) rather than two file names. Two exceptions keep documented commands working: the kill sentinel (`/field kill` creates it; E1 already stops its removal) and the skill's `.claude/state/field.json`. Another root's `~/.claude/state/` is not affected.
- **Input-size and time caps (F3, medium).** The E2 built-in patterns began with `.*`, which under `re.search` is a no-op that makes a miss quadratic in the text: a 5000-segment command (58 KB) took 10.8 s, past the 10 s `hooks.json` timeout, and a hook killed by the timeout fails open. The `.*` is dropped (a leading `.*` on a user `protected_paths` pattern is dropped at compile time too), E5 tokens are de-duplicated before `path_key`, and three fail-closed caps are added: hook input over 4 MiB, a shell command over 64 KiB, or an E2/E3/E5 check running past 5 s denies with `E0`. The 58 KB command now takes 0.6 s.
- **E2 is case-insensitive everywhere (F4, medium).** Only Windows roots were case-folded, so `Write FIELD-MANIFEST.YAML` was allowed on POSIX although a case-insensitive file system (macOS default, some Linux mounts) would hit the manifest. All E2 patterns, `protected_paths` included, now compile with `re.IGNORECASE`. E3 is unchanged (case-insensitive for PowerShell only).
- Docstring: the call counter and ledger have been serialised by the gate lock since 1.2.0; the limits paragraph said the counter was not locked.
- `verify-ledger.py` and the README say what the chain does and does not detect: an edit that breaks a link, not a ledger re-chained after the edit, which verifies INTACT. The gate implements no keyed or signed scheme.
- `hooks/test/run_e5.sh` gains 143 cases (310 total): every finding above with controls showing `echo x > notes.md; true`, `Write ./docs/../README.md`, `git add .claude/commands/x.md`, `rm *.py`, `ls *`, `for f in *`, `find . -name '*.yaml'`, `cat *.md`, `grep -r x .`, `wc -l *`, `cp *.yaml backup/`, `git commit -m "update field-manifest.yaml"`, `echo "see field-manifest.yaml"`, `grep "field-manifest.yaml" README.md`, an MCP write whose content has `*` bullets, `Write .claude/state/KILL` and `Write .claude/state/field.json` still allowed; E5 cases with `..` in the path and a symlinked project root (removing `realpath` from the canonicalisation now fails 2 cases; it passed all 167 before); a 70 KB command and a 5 MB input denied with `E0`, a 3 MB `Write` and the 5000-segment command allowed within budget, and the time budget forced to zero denying `E0`.

Found in an independent review commissioned 2026-10-12.

### Changed

- E2 deny reasons for the built-in patterns no longer start with `.*` (`'field-manifest\.ya?ml$'`); glob and directory denials say `shell glob/brace pattern expands to the manifest` and `destructive command aimed at the project directory` without echoing the word, so no absolute path reaches the ledger.
- Legitimate commands that are now denied (the safe direction, consistent with E2 denying reads that name a governance file): an unquoted Bash word naming a governance file anywhere in the command (`cat field-manifest.yaml`, `find . -name field-manifest.yaml`; 1.2.2 caught only the last word), `ls .claude/state`, `cd .claude/state`, `Write .claude/state/<anything but KILL or field.json>`, and `mkdir -p ~/.claude/state` only when the project root is the home directory. A governance name inside a quoted argument of a non-command-carrying, non-mutating word stays allowed (`git commit -m "update field-manifest.yaml"`, `echo "see field-manifest.yaml"`, `grep "field-manifest.yaml" README.md`, `cat "field-manifest.yaml"`), as do read-only globs (`ls *`, `for f in *`, `cat *.md`, `find . -name '*.yaml'` without `-delete`/`-exec`). Hook input that cannot be parsed because it is over 4 MiB is denied without a ledger record, like malformed input.

### Known limitations

- A command word with no path separator is resolved through `PATH` and keeps the E5 read-only exemption (unchanged from 1.2.2).
- E2 and E5 match command text, not process execution: variables (`F=field-manifest.yaml; rm $F`, `eval "$CMD"`), encoded payloads, programs that delete without naming the target (`git clean -fdx`, `rsync --delete`; `find . -delete` with no name filter is caught as a wipe of its start directory, `find . -mtime +7 -delete` likewise), files created by Bash itself, and paths relative to a changed working directory (`cd .claude && rm -r state`) are not caught. Globs are matched only against the built-in governance paths, not against `protected_paths` regexes, and only as arguments of the mutating commands listed above, redirect targets, `xargs`/`find -exec` pipelines; a mutating program outside that list (`rsync --delete`, `zip -m`, `git rm *.yaml`) is not covered. Quoted text is re-analysed as a shell command only in the contexts listed above plus a pipeline that ends in a shell or interpreter (`echo "rm field-manifest.yaml" | sh` is caught); code for another language piped to its interpreter (`echo 'os.remove("field-manifest.yaml")' | python3`) is parsed as shell, where the quoted name is an argument of a non-mutating word, and is not caught. Regex matching is a tripwire, not a sandbox.
- The time budget is checked between patterns and tokens, not inside a single regex match: a catastrophically backtracking `protected_paths` or `deny_patterns` regex can still outlive the hook timeout on a 64 KiB command.
- Windows run of the extended suite not performed for this release (POSIX symlink cases are skipped there by design).

---

## field — 1.2.2 / marketplace — 1.4.2 — 2026-10-03

### Fixed

- **E5 no longer exempts a file named after a read-only tool.** The read-only check compared the basename of the command word, so once a session had written a file called `git` or `cat`, running it as `./git` or `tools/cat` was allowed. A command word that contains a path separator and resolves to a file the session wrote is now checked like any other command. The real `cat`, `git` and the rest of the read-only list are unaffected. Reported by Ridzwan Gigih Herdyantha in review of #2.
- `hooks/test/run_e5.sh` gains 56 cases: every read-only name run as `./name`, a nested path, `chmod` then run, wrappers and subshells, and controls showing the real `cat`, `git` and `ls` stay allowed after a same-named file is written.

### Known limitations

- A command word with no path separator is resolved through `PATH` and keeps the read-only exemption. A `PATH` that includes the project directory is outside E5's model.

---

## field — 1.2.1 / marketplace — 1.4.1 — 2026-10-02

### Changed

- Schema descriptions only (no new keys, no validation change): `$comment` records revision 1.2.0; `deny_patterns` now says it matches Bash and PowerShell commands (case-insensitive for PowerShell); `session_written_exec` notes that PowerShell commands naming a session-written file are denied, reads included. They described 1.1 behaviour.

---

## field — 1.2.0 / marketplace — 1.4.0 — 2026-10-02

### Added

- **E5 session-written execution** (opt-in): with `enforcement.irreversible_actions.session_written_exec: deny`, the Enforcement Gate denies a Bash command that names a file the same session was allowed to write with a file tool (Write, Edit, MultiEdit, NotebookEdit), unless the command is one of a short list of read-only tools (`cat`, `ls`, `head`, `tail`, `less`, `more`, `wc`, `grep`, `rg`, `diff`, `stat`, `file`, `git`, `sha256sum`, `md5sum`, `chmod`, `echo`, `printf`, `test`). If a shell, interpreter or wrapper (`sudo`, `env`, `nohup`, `exec`, ...) appears anywhere in the command, every token is checked, which covers pipes (`cat x.sh | bash`), redirects (`bash < x.sh`), `-c` strings, subshells, `$(...)` and backticks. `session_written_exec_allow[]` regexes exempt root-relative paths (e.g. `'^approved/'`). Default `allow`: manifests without the key behave exactly as in 1.1.
- **Ledger write paths**: file-tool records now carry `path`. Inside the project it is the root-relative path; outside it is `sha256:<hex>` of the normalised absolute path. E5 deny reasons name the same key, never the raw command token.
- Schema (additive; `schema_version` unchanged): optional `session_written_exec` (`allow` | `deny`) and `session_written_exec_allow[]` under `enforcement.irreversible_actions`. Templates carry them as commented examples; the test fixture enables them.
- **All-tools gating**: the hook matcher is now `*`. Every tool except Read, Glob, Grep, LS, NotebookRead and TodoWrite is gated, including Claude Code's PowerShell tool on Windows and MCP tools. E1 kill switch, E4 budget and L ledger apply to all of them. E2 checks every string in an MCP tool's input. E3 and E5 apply to PowerShell commands as well as Bash; PowerShell has no parser, so E5 denies any PowerShell command that names a session-written file (reads included) and E2 checks each token. PowerShell text is normalised first (smart quotes and dashes to ASCII, escape backticks removed) and E3 matches it case-insensitively.
- Templates carry a commented PowerShell deny pattern (`Remove-Item ... -Recurse`).
- `hooks/test/run_e5.sh` (111 cases) and a CI job that runs it with the existing smoke test.

### Changed

- The gate takes an exclusive lock (`.claude/state/field-gate.lock`) for each call and writes the call counter atomically. Without it, parallel tool calls raced on the counter and the ledger: in a 40-call test, 28 were falsely denied with `E0` and left no ledger record. This was latent in 1.1; gating every tool made it common.
- Hook input whose `tool_name` is not a string denies with `E0` (it exited 1, which Claude Code treats as non-blocking). `E0` reasons for I/O errors name the error, not the file.
- E4 now counts every gated tool, MCP tools included, so a budget is used up faster than in 1.1. Raise `max` if needed.
- E1 and E2 deny reasons no longer contain absolute paths: E1 names the sentinel by its ledger key, and E2 names the ledger and call counter by label. E0 reasons no longer echo the kill-switch endpoint.
- New ledger files are created owner-only (0600) on POSIX; existing ledgers keep their permissions; no effect on Windows.
- Fail-closed fix (all rules, not only E5): with a manifest present, hook input that is not a JSON object now denies with `E0`. In 1.1 it was treated as an empty call and allowed. Claude Code always sends valid JSON, so this only matters if something else invokes the hook.
- Fail-closed extended: with E5 enabled, an unreadable ledger, an invalid `session_written_exec` value, a non-list or invalid `session_written_exec_allow`, or a command that cannot be tokenised denies with `E0`. E0 reasons name the exception class only, not file paths.
- Paths are matched case-insensitively on Windows (keys are stored case-folded; exemption regexes match case-insensitively there). Git Bash `/c/...` paths map to `C:/...`. On POSIX, symlinked project roots are resolved.

### Why

- Write-then-execute got past E3: an agent writes `cleanup.sh`, then runs `bash ./cleanup.sh`, which matches no deny pattern. Raised in public review of the 1.1 launch by Ridzwan Gigih Herdyantha, who also proposed the approach used here: have the ledger record the write path so Enforcement can answer "did this session create this file" with no new state (L feeding E).
- A live test in Claude Code 2.1.220 on Windows found that the PowerShell tool was not gated at all (1.1 and the first 1.2 draft): a command denied through Bash ran through PowerShell, with no ledger record, and the kill switch did not stop it. The all-tools change closes that.
- A second adversarial review of the all-tools change found PowerShell evasions (backtick escapes, smart quotes, en-dashes, `-Param:value`, `$PWD/x.sh`, upper-case `RM -RF`), E2 misses on MCP strings that did not end in the protected path, the parallel-call race, and a non-string `tool_name` that did not fail closed. All are fixed and covered by tests.
- A pre-merge adversarial review found eight issues in the first E5 draft (flag arguments hiding the script, quoted names, pipes/redirects/subshells, path-key mismatches on Windows and symlinked roots, a string exemption that exempted everything, a path in an E0 reason, `~` handling, a test-script platform check). All are fixed and covered by tests.

### Known limitations

- E5 matches command text, not process execution. Indirection gets through: a variable holding the path (`F=x.sh; bash $F`), `eval`, encoded payloads.
- Implicit execution gets through: programs that load a written file without naming it (`make` with a written Makefile, `npm test`, `pytest` with no arguments, git hooks).
- Only files written with file tools are tracked. Files created by Bash itself (`echo > x.sh`, `curl -o x.sh`) are not. This is the next gap.
- E5 is deliberately strict: any command outside the read-only list that names a written file is denied, including `cp`, `mv`, `sed -i`, `pytest test_x.py` and `python3 tool.py x.sh`. Use `session_written_exec_allow` for intended workflows.
- Paths resolve against the project root, not the shell's working directory (`cd sub && ./x.sh` is not matched to `sub/x.sh`).
- On Windows, Git Bash mount paths other than `/<drive>/...` (for example `/tmp/...`, `/home/...`) are not mapped to Windows paths, so a command naming a written file in that form is not matched.
- PreToolUse records a permitted write, not a completed one, so E5 can deny a file whose write failed (the safe direction).
- Records written by field 1.1.x carry no path, so writes made before the upgrade are not tracked.
- `sha256:` keys are unsalted: they keep plaintext out of the ledger but a guessed path can be confirmed against them.
- Deleting ledger lines hides a write from E5; `/field verify` detects the broken chain.
- MCP tools that run commands (for example a desktop shell server) get E1, E2, E4 and L, not E3 or E5: the gate cannot tell which input is a command.
- PowerShell checks are token-based, not parsed: string building (`"x" + ".sh"`), wildcards (`x.s?`), `-EncodedCommand`, variables, aliases and parameter abbreviations (`rm -r -fo`) get past E3 and E5. E5 over-blocks reads such as `Get-Content x.sh`, and any PowerShell input string (the description included) is checked.
- E2 on MCP tools checks every token of every input string, so an MCP call whose text merely mentions a governance file name (`hooks.json`) is denied (the safe direction).
- Read, Glob and Grep remain ungated, including while the kill switch is set.
- The ledger is read on every Bash call while E5 is on (linear in ledger size).

### Measured

- `bash hooks/test/run_e5.sh`: 111/111 pass; `bash hooks/test/run.sh`: unchanged (allow / E3 / E2 / E1, ledger intact). With E5 off, 16 edge-case inputs give identical exit codes, output and ledger records to 1.1.1 apart from the new `path` field (malformed hook input aside, which now denies). Python 3.12 on Linux, and Python 3.13 under Git Bash on Windows 11. Live, headless Claude Code 2.1.220 on Windows 11 (`--plugin-dir`, `bypassPermissions` and `default` modes) on the pre-all-tools build: E3, E5 (7 commands), E2, exemption, ledger paths and verify all as expected; the PowerShell gap above was found there. The all-tools build has not yet been run live.

---

## force — 1.0.2 / field — 1.1.1 / force-field — 1.0.0 / marketplace — 1.3.0 — 2026-09-30

### Added

- **`force-field` plugin (1.0.0)** (`plugins/force-field/`): umbrella for the Force-Field Protocol. Declares `force` and `field` as dependencies (Claude Code installs both with it) and adds a `force-field` skill explaining how the two layers compose. Instructions only: no hooks, scripts, MCP servers or network calls. On claude.ai and Cowork, plugin dependencies are not installed automatically; install `force` and `field` separately there.
- Listing icons for the Anthropic plugin directory: `.claude-plugin/icon.png` (1024×1024 PNG) in `force`, `field` and `force-field`.

### Changed

- `force` 1.0.1 → 1.0.2 and `field` 1.1.0 → 1.1.1: icon only, no functional change. Versions raised so the directory and `claude plugin update` pick up the new commit.

---

## field — 1.1.0 / marketplace — 1.2.0 — 2026-09-12

### Added

- **Enforcement Gate** (`plugins/field/hooks/`): a Claude Code `PreToolUse` hook, auto-loaded from `hooks/hooks.json`, that reads `./field-manifest.yaml` and enforces it at runtime:
  - E1 kill switch — sentinel file (`enforcement.kill_switch.endpoint` when `method: file`, otherwise `.claude/state/KILL`); while it exists every gated tool call is denied.
  - E2 protected paths — built-in governance set (the manifest, `.claude/settings*.json`, `hooks.json`, the ledger, the call counter) plus `enforcement.protected_paths` regexes; Edit / Write / MultiEdit / NotebookEdit paths and Bash command text.
  - E3 irreversible actions — `enforcement.irreversible_actions.deny_patterns` regexes on Bash commands, denied outright regardless of `irreversible_action_policy`.
  - E4 call budget — the `enforcement.rate_limits` entry `{action: tool_call, period: session}`; a per-session tool-call ceiling that proxies the spend cap.
  - L ledger — every decision appended to `ledger.store` (when path-like) or `.claude/state/field-ledger.jsonl`, sha-256 hash-chained; `hooks/verify-ledger.py` checks the chain.
  - Fail-closed: an unreadable manifest, missing PyYAML, a misconfigured file kill switch, or an internal error denies with rule `E0` (exit 2). Without a manifest the hook does nothing.
- `/field kill`, `/field resume`, `/field verify`; `/field status` reports whether the gate is armed. `hooks/test/` ships a schema-valid fixture and a smoke test (`bash hooks/test/run.sh`).
- Schema (additive; `schema_version` unchanged, every v1 manifest stays valid): optional `enforcement.irreversible_actions.deny_patterns` and `enforcement.protected_paths`; `seal_algorithm` gains `sha-256-chain`; descriptions document the `file` kill-switch, `tool_call` rate-limit and path-like `ledger.store` conventions. All four templates carry a live `tool_call` budget, the `file` method hint, and commented gate examples.

### Changed

- Limitations rewritten (SKILL.md, README): Enforcement and Ledger are runtime-enforced in Claude Code (E1–E4, L); the spend cap remains a tool-call proxy; the ledger hash chain is tamper-evident, not tamper-proof. Federated, Identity and Delegation remain declared, not enforced.
- Once a manifest exists the gate treats it as a protected path, so `/field init` / `/field assess` write `field-manifest.draft.yaml` for the human to move into place; `/field resume` is out-of-band by design (the agent cannot remove its own sentinel).
- INSTALL.md: the gate ships only via the plugin install (Method A); `python3` + PyYAML required.

### Measured (Claude Code 2.1.269, headless `claude -p`, plugin loaded from source)

- In both `bypassPermissions` and `default` modes: Bash `rm -rf /tmp/x` denied (`[E3]`); Edit and Write of `.claude/settings.json` denied (`[E2]`); Edit of `field-manifest.yaml` denied (`[E2]`); every gated call denied while the sentinel exists (`[E1]`) and allowed again once removed. The hook's reason reached the model as the tool error, targets were untouched, and the ledger verified intact after every run.
- Caveat: Claude Code validates `.claude/settings.json` edits before hooks run — an edit producing invalid settings is rejected by Claude Code itself and never reaches the gate. Either way the file is not modified.
- E4 was exercised in the model-free layer only.

### Known limitations

- Regex matching is a tripwire, not a sandbox (`/bin/rm`, `python -c`, heredocs evade E3; Bash redirects evade E2's file-tool protection). Read, Glob and Grep are not gated.
- One `kill_switch` per manifest: an agent registered with an HTTP kill switch keeps it and gets the default local sentinel, not a manifest-chosen one.
- The per-session call counter is not locked against parallel tool calls.
- `hooks.json` invokes `python3`; on Windows make sure `python3` resolves, or the hook cannot start and nothing is enforced.

---

## field — 1.0.3 / marketplace — 1.1.3 — 2026-08-29

### Added

- `framework.md`: restored the "Full manifest example" (client-facing FP&A analyst agent), ported from the pre-merge apiVersion/kind dialect to the schema_version dialect and validated against `manifest-schema.json` (draft 2020-12). Notable translations: `federation` → `federated` with per-peer `trust_basis` and per-contract scopes; old `sha256-chained` seal → schema-enumerated `sha-256-merkle`; flat rate limits → per-action entries; `scope_forbidden` folded into comments (not a schema field).

### Fixed

- `marketplace.json`: the `field` catalog entry's per-plugin version had been left at 1.0.1 in the 1.1.2 release; now synchronized.

---

## field — 1.0.2 / marketplace — 1.1.2 — 2026-08-29

### Changed

- Version bump so `claude plugin update` delivers the reconciled content merged in ef17048: the Federated-dialect FIELD skill (schema_version manifests, `federated` key, updated templates and schema) replaced the pre-merge plugin content, and the obsolete apiVersion/kind-dialect `templates/` directory was removed. No functional change beyond what ef17048 already shipped — 1.0.1 installs predating the merge were stale.

---

## marketplace — 1.1.0 — 2026-06-25

### Added

- FIELD plugin (v1.0.0) added to catalog.
- Marketplace description updated to reflect both FORCE (runtime) and FIELD (governance) layers.

---

## field — 1.0.0 — 2026-07-29

### Added

- Initial release of the FIELD governance framework skill for agentic AI.
- Five governance letters: **F**ederated, **I**dentity, **E**nforcement, **L**edger, **D**elegation.
- `/field` slash command:
  - `/field` / `/field status` — skill state + working manifest
  - `/field on` / `/field off` — master toggle (proactive vs passive)
  - `/field init [template]` — bootstrap a `./field-manifest.yaml`
  - `/field validate` — check the manifest against `manifest-schema.json` + critical-gap rules
  - `/field assess` — walk the five letters interactively
  - `/field audit` — audit-ready summary for external review
  - `/field export [json|yaml]`, `/field template <name>`, `/field reset`
- JSON Schema (`manifest-schema.json`, draft 2020-12) enforcing the non-negotiables: a kill switch, a delegation grantor, an identity principal, and a cryptographically sealed ledger.
- Four bootstrap manifest templates: `default`, `financial-agent` (7-year sealed ledger, spend-cap-tied kill switch), `read-only-agent` (zero write scope), `client-facing-agent` (draft-only, no autonomous send).
- Stable skill state at `~/.claude/state/field.json` with a `./.claude/state/field.json` project override — same convention as FORCE.
- Composition with FORCE: manifests declare a `runtime_protocol` block; FIELD (design-time) wraps FORCE (runtime).
- Manual installers (`install.ps1`, `install.sh`) and `INSTALL.md` for air-gapped / pre-publish deployment.

### Known limitations

- FIELD v1.0 is a manifest tool, not a runtime enforcer. It generates and validates the governance spec; kill switches, ledger writes, and spend caps require infrastructure built around the manifest.
- Cryptographic sealing is declared in manifests but not implemented by this plugin — the configured ledger store must handle it.
- FORCE composition is asserted in v1.0 but not automatically wired — runtime application of FORCE alongside a FIELD-governed agent is separate infrastructure.
- `/field audit` produces an audit-ready report; independent certification is a separate service.

---

## force — 1.0.0 — 2026-06-25

### Added

- Initial release of the FORCE protocol skill.
- Five toggleable components: Forbid Flattery (F), Oppose Premise (O), Reference Sources (R), Chain-of-Thought (C), Express Uncertainty (E).
- `/force` slash command for state management:
  - `/force` / `/force status` — display current state
  - `/force on` / `/force off` — master toggle
  - `/force {F|O|R|C|E} {on|off}` — individual component toggle
  - `/force preset {analysis|brainstorm|draft|audit}` — apply preset configurations
  - `/force reset` — restore defaults
- Stable state file at `~/.claude/state/force.json` (survives plugin updates).
- Project-level state override via `./.claude/state/force.json` (takes precedence over user state when present).
- Auto-activation for analytical work when master is ON.

### Known limitations

- State management depends on the skill correctly reading/writing the state file. If the file path is inaccessible or permissions are wrong, toggles silently fail. The slash command confirms state after every change — verify the confirmation matches what was set.
- Claude.ai compatibility: this plugin is Claude Code only. For Claude.ai, use the system prompt template from [spinstatelabs.ca/force](https://spinstatelabs.ca/force).

---

[Unreleased]: https://github.com/SpinStateLabs/Force-Field/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/SpinStateLabs/Force-Field/releases/tag/v1.2.0
[1.1.0]: https://github.com/SpinStateLabs/Force-Field/releases/tag/v1.1.0
[1.0.0]: https://github.com/SpinStateLabs/Force-Field/releases/tag/v1.0.0
