#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
here=$PWD
still=$(realpath "${STILL_SRC:-inputs/still}")
warren=$(realpath "${WARREN_SRC:-inputs/warren}")
check(){
  test "$(git -C "$1" rev-parse HEAD)" = "$2"
  git -C "$1" diff --quiet HEAD --
}
check "$still" 951ac9094dd418997457fe0d27ab8f7ce17d290b
check "$warren" 1094543ff20d314ed111e68d8f3b100126700810
mkdir -p out
# Rebuild from empty directories so an old app bundle cannot leak into the image.
if [[ -e out/web || -e out/warren-build ]]; then
  prior=$(mktemp -d out/old.XXXXXXXX)
  for path in out/web out/warren-build; do
    test ! -e "$path" || mv "$path" "$prior/"
  done
fi
mkdir out/web
(cd "$still" && node scripts/build.mjs "$here/out/web/still")
node integrations/warren.cjs "$warren" out/web/warren
sha256sum -c integrations/model.sha256
(cd out/web && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum) > out/apps.sha256
