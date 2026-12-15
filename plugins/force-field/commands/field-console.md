---
description: Open the read-only FIELD ops console for this project: a portable HTML snapshot (default) or a live page on 127.0.0.1 (`/field-console live`).
---

# /field-console — slash command

Shows this project's Force-Field state on one page: plugin version, FORCE and FIELD state, FIELD mode, the governing
manifest, the kill switch, the session call counter, and the ledger (record count, counts by decision and rule, the
last 50 decisions, and the hash-chain check). The console only reads. It never writes state, ledger, kill switch,
settings or manifest, and it redacts anything that looks like a secret.

The script is `console/field_console.py` in this plugin (`${CLAUDE_PLUGIN_ROOT}/console/field_console.py`). Python 3.8+,
standard library only. On Windows use `python`; elsewhere `python3`.

## `/field-console` (snapshot, the default)

1. Pick an output file **outside the project tree and outside `.claude/state/`** (the Enforcement Gate protects that
   directory, and the script refuses it): the system temp directory, e.g. `<tempdir>/field-console-<project-name>.html`
   (`python -c "import tempfile;print(tempfile.gettempdir())"`).
2. Run: `python "${CLAUDE_PLUGIN_ROOT}/console/field_console.py" --html "<that file>" --project "<project directory>"`
   The project directory is the current project root (`$CLAUDE_PROJECT_DIR`, else the working directory).
3. Tell the user the full path of the file. The file is one self-contained page (inline CSS, no scripts, no network),
   so it can be opened in any browser, copied, or attached. Do not paste its contents into the chat; summarise only
   what the user asks about.

## `/field-console live`

1. Run in the background: `python "${CLAUDE_PLUGIN_ROOT}/console/field_console.py" --serve --project "<project directory>" [--port 8765]`
2. Tell the user to open `http://127.0.0.1:8765/`. The page refreshes itself every 10 seconds.
3. The server accepts requests from this machine only (it refuses any other bind address). Stop it, when the user is
   done, by stopping that one background process (Ctrl-C in its terminal, or stop the task you started). Stop only the
   process you started.

## Rules

- Never pass `--html` a path inside the repository, `.claude/state/`, or any governance file; never "fix" a refusal by
  changing the target to one of those.
- If the script reports `not present` for a panel, that is the answer: the source file does not exist. Do not create
  it to make the panel fill in.
- A ledger line `CHAIN BROKEN` means the ledger was edited or damaged after it was written. Report it as found;
  `hooks/verify-ledger.py` gives the same verdict from a shell.
