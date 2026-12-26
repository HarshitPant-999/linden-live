#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p out
image=debian:bookworm-slim@sha256:89752e4ca018819124905ecbc6990f385c0e2aab3b7cf7ccb104d7ad3fc5ab5b
docker run --rm --platform linux/amd64 \
  --mount type=bind,source="$PWD",target=/src,readonly \
  --mount type=bind,source="$PWD/out",target=/src/out \
  --mount type=bind,source=/etc/ssl/certs/ca-certificates.crt,target=/run/ca.crt,readonly \
  -e PYTHONDONTWRITEBYTECODE=1 -e SOURCE_DATE_EPOCH=1796083200 "$image" bash /src/ci/debian.sh
