#!/bin/bash
# run a review script under the suite lock with the toolchain
cd /run/media/bruno/Data/allCoding/HelperSoftware/Parseh/.claude/worktrees/a071-ux
export PATH=/home/bruno/miniconda3/envs/ilya-frank/bin:$PATH CHROME_BIN=/home/bruno/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome PARSEH_PYTHON=/home/bruno/miniconda3/envs/ilya-frank/bin/python3 TMPDIR=$HOME/.cache/parseh-tests-tmp
s=$1; shift
timeout 900 flock ~/.cache/parseh-suite.lock deno run --allow-all /run/media/bruno/Data/allCoding/HelperSoftware/Parseh/.claude/a071-build/ux-review/tools/$s "$@" 2>&1 | grep -v '^  · ParsehApp\|^  · starting\|^  · paired with'
