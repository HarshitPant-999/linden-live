#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
node tests/warren.mjs
tools=$(mktemp -d)
npm install --prefix "$tools" --no-fund --no-audit agent-browser@0.45.1
browser="$tools/node_modules/.bin/agent-browser"
export AGENT_BROWSER_EXECUTABLE_PATH="$(command -v google-chrome)"
python3 ci/serve.py &
server=$!
trap 'kill "$server" 2>/dev/null || true; "$browser" close || true' EXIT
for i in {1..30}; do
  curl -fsS http://127.0.0.1:8412/ -o /dev/null && break
  sleep 1
done
curl -fsS http://127.0.0.1:8412/search -H 'Content-Type: application/json' -H 'Origin: http://127.0.0.1:8412' -d '{"q":"trees"}' | grep -q 'Field-notes'
test "$(curl --silent -o /dev/null -w '%{http_code}' http://127.0.0.1:8412/search -H 'Origin: https://example.org' -d '{}')" = 403
"$browser" batch --bail <<'JSON'
[
  ["set","viewport","1280","900"],
  ["open","http://127.0.0.1:8411/#demo"],
  ["wait","#passages .passage"],
  ["eval","if(!document.querySelector('#book-title').textContent.includes('The Last Ferry')) throw Error('Still example missing')"],
  ["click","#next"],
  ["wait","400"],
  ["eval","if(!document.querySelector('#passage-position').textContent.includes('2 of 2')) throw Error('No next page')"],
  ["screenshot","out/still-browser.png"],
  ["open","http://127.0.0.1:8412/"],
  ["wait",".lead-list button"],
  ["eval","if(document.querySelectorAll('.lead-list button').length!==10) throw Error('No Warren leads')"],
  ["click",".lead-list li:nth-child(3) button"],
  ["wait",".step:nth-child(2) .note-card"],
  ["wait","600"],
  ["screenshot","out/warren-browser.png"],
  ["errors"]
]
JSON
