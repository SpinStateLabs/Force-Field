#!/usr/bin/env bash
# FIELD ops console tests (console/field_console.py): missing sources, ledger panel (valid and tampered chain),
# HTML escaping of a hostile reason, secret redaction, loopback-only bind, and a before/after comparison proving the
# console writes nothing under the project or the home directory. Standard library only.
#   bash hooks/test/run_console.sh
set -u
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python)
[ -n "$PY" ] || { echo "FAIL  no Python 3 on this machine"; exit 1; }
out=$("$PY" -B -m unittest -v test_field_console 2>&1); rc=$?
echo "$out" | awk '
  / \.\.\. ok$/             { sub(/ \.\.\. .*/, ""); print "PASS " $0; next }
  / \.\.\. skipped /        { sub(/ \.\.\. .*/, ""); print "N/A  " $0 " (dependency not available here)"; next }
  / \.\.\. (FAIL|ERROR)$/   { sub(/ \.\.\. .*/, ""); print "FAIL " $0; next }'
[ "$rc" != 0 ] && { echo "--- unittest output ---"; echo "$out" | tail -n 40; }
exit "$rc"
