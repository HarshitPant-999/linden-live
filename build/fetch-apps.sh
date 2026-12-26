#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p inputs
checkout() {
  local dir=inputs/$1 rev=$3
  if [[ ! -d "$dir/.git" ]]; then
    git init -q "$dir"
    git -C "$dir" remote add origin "https://github.com/HarshitPant-999/$2.git"
  fi
  if ! git -C "$dir" cat-file -e "$rev^{commit}" 2>/dev/null; then
    git -C "$dir" fetch --no-tags --depth=1 "https://github.com/HarshitPant-999/$2.git" "$rev"
  fi
  git -C "$dir" checkout --detach "$rev"
  (cd "$dir" && npm ci --ignore-scripts --no-audit --no-fund --omit=optional)
}
checkout still Still-Reader 951ac9094dd418997457fe0d27ab8f7ce17d290b
checkout warren Warren-MCP 1094543ff20d314ed111e68d8f3b100126700810
