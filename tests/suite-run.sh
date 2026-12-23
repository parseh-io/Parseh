#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# (Brought into the repository from ~/.cache/parseh-tests-tmp/suite-run.sh on 2026-12-23, a0.8.7 tests rework B4: the
#  same script, the same lock files, so both copies share the four slots while the other lanes still call that one.
#  tests/run_browser.py takes the same locks for its tiers.)
# Run one Parseh test suite under the shared suite lock.
#
#   suite-run.sh <command...>          one of FOUR parallel slots (PARSEH_SUITE_SLOTS): building, each agent in
#                                      its own worktree (docs/releasing.md, "Running suites while building")
#   suite-run.sh --alone <command...>  alone on the computer: a suite that measures time, tests/repeat.py,
#                                      a rerun of a red seen in a parallel run, the full run before a release
#
# Old-style `flock ~/.cache/parseh-suite.lock <cmd>` callers stay correct: they count as --alone.
# Every command gets two hours (PARSEH_SUITE_TIMEOUT, 7200 s: the whole unit suite alone takes ~55 min since a0.8.0);
# waiting for the lock or a slot gets an hour.
set -u
D=${PARSEH_LOCK_DIR:-$HOME/.cache}
alone=0
if [ "${1:-}" = --alone ]; then alone=1; shift; fi
[ $# -gt 0 ] || { echo "usage: suite-run.sh [--alone] <command...>" >&2; exit 64; }

exec 8>"$D/parseh-suite.lock"
if [ $alone = 1 ]; then
  flock -x -w 3600 8 || { echo "suite-run: waited an hour for the lock" >&2; exit 75; }
else
  end=$((SECONDS + 3600)); got=
  while :; do
    for s in $(seq 1 "${PARSEH_SUITE_SLOTS:-4}"); do
      exec 9>"$D/parseh-suite-slot$s.lock"
      if flock -n 9; then got=$s; break; fi
      exec 9>&-
    done
    [ -n "$got" ] && break
    [ $SECONDS -ge $end ] && { echo "suite-run: no free slot in an hour" >&2; exit 75; }
    sleep 5
  done
  flock -s -w 3600 8 || { echo "suite-run: waited an hour for the lock" >&2; exit 75; }
fi
exec timeout "${PARSEH_SUITE_TIMEOUT:-7200}" "$@"
