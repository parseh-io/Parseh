#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Sign the Parseh link extension with Mozilla, for self-distribution (unlisted: it is not put in Mozilla's
# store), and put the signed file where Parseh serves it from: extensions/parseh-link/signed/parseh-link.xpi.
#
#   WEB_EXT_API_KEY=user:... WEB_EXT_API_SECRET=... extensions/parseh-link/sign.sh
#
# The two values are the owner's API credentials from https://addons.mozilla.org/developers/addon/api/key/ ;
# they are read from the environment and never written anywhere.  web-ext is Mozilla's tool: `npx web-ext`
# by default, or any other command in WEB_EXT (for example WEB_EXT="deno run -A npm:web-ext@10.9.0").
#
# Mozilla signs a version once: raise "version" in manifest.json before every new signed build.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
: "${WEB_EXT_API_KEY:?set WEB_EXT_API_KEY (the JWT issuer of your addons.mozilla.org API key)}"
: "${WEB_EXT_API_SECRET:?set WEB_EXT_API_SECRET (the JWT secret of your addons.mozilla.org API key)}"
WEB_EXT=${WEB_EXT:-"npx --yes web-ext@10.9.0"}
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
# what is not the extension stays out of it
ignore="signed signed/* sign.sh README.md"
# shellcheck disable=SC2086
$WEB_EXT lint --source-dir "$here" --ignore-files $ignore
# shellcheck disable=SC2086
$WEB_EXT sign --source-dir "$here" --artifacts-dir "$out" --channel unlisted --approval-timeout 900000 \
  --ignore-files $ignore
xpi=$(ls "$out"/*.xpi 2>/dev/null | head -n 1)
[ -n "$xpi" ] || { echo "sign.sh: web-ext wrote no signed file" >&2; exit 1; }
# never a file without Mozilla's signature in the place Parseh serves from
unzip -l "$xpi" | grep -Eq 'META-INF/(mozilla\.rsa|cose\.sig)' || { echo "sign.sh: $xpi is not signed" >&2; exit 1; }
mkdir -p "$here/signed"
cp "$xpi" "$here/signed/parseh-link.xpi"
echo "signed: $here/signed/parseh-link.xpi (version $(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$here/manifest.json" | head -n 1))"
