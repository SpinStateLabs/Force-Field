#!/usr/bin/env bash
# Working-directory tests. Run from anywhere:  bash hooks/test/run_working_dir.sh
# The shell keeps its directory between calls, and a command can change it. The gate must judge relative paths from
# there (hook input `cwd`, then every literal `cd`) in E2, in the rm / mv directory check and in E5, for Bash and
# PowerShell, inside and outside the project. Prints PASS/FAIL per case; exits non-zero on a FAIL.
set -u
cd "$(dirname "$0")"
# first interpreter that can import PyYAML (a Windows Store python3 stub exists but cannot run anything)
PY=""; for c in python3 python; do command -v "$c" >/dev/null 2>&1 && "$c" -c 'import yaml' >/dev/null 2>&1 && { PY=$c; break; }; done
[ -n "$PY" ] || { echo "FAIL  no Python 3 with PyYAML on this machine"; exit 1; }
"$PY" test_working_dir.py
