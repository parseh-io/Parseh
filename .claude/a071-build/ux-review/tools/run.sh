#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# run a review script under the suite lock with the toolchain
cd "${PARSEH_WT:-/run/media/bruno/Data/allCoding/HelperSoftware/Parseh/.claude/worktrees/a071-ux}"
export PATH=/home/bruno/miniconda3/envs/ilya-frank/bin:$PATH CHROME_BIN=/home/bruno/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome PARSEH_PYTHON=/home/bruno/miniconda3/envs/ilya-frank/bin/python3 TMPDIR=$HOME/.cache/parseh-tests-tmp
s=$1; shift
timeout 3600 flock -w 3000 ~/.cache/parseh-suite.lock deno run --allow-all "$(dirname "$0")/$s" "$@" 2>&1 | grep -v '^  · ParsehApp\|^  · starting\|^  · paired with'
