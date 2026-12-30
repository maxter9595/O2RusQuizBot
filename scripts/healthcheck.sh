#!/usr/bin/env sh
# Health check: hit the Django /healthz/ endpoint (liveness + DB readiness).
set -e

python - <<'PY'
import sys
import urllib.request

try:
    with urllib.request.urlopen("http://localhost:8000/healthz/", timeout=5) as resp:
        sys.exit(0 if resp.status == 200 else 1)
except Exception:
    sys.exit(1)
PY
