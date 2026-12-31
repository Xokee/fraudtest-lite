#!/usr/bin/env bash
# Clone-and-review helper: fetch this repo's public Release assets, verify, unzip, review, and optionally open preview.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
REPO_SLUG="$(git remote get-url origin 2>/dev/null | sed -E 's#https://github.com/([^/]+)/([^/.]+)(\.git)?#\1/\2#' || true)"
[ -n "${REPO_SLUG:-}" ] || REPO_SLUG="Xokee/fraudtest"
TAG="v1.0-full"; PREFIX="fraudtest_part_"
if grep -q 'fraudtest-lite-package' PACKAGE_INDEX.json; then TAG="v1.0-lite"; PREFIX="fraudtest_lite_part_"; fi
DATA="$ROOT/.data"; PARTS="$DATA/parts"
mkdir -p "$PARTS"
python3 - <<'PY' > "$DATA/parts.txt"
import json
from pathlib import Path
idx=json.loads(Path('PACKAGE_INDEX.json').read_text())
print('\n'.join(p['part'] for p in idx['parts']))
PY
while IFS= read -r part; do
  [ -f "$PARTS/$part" ] || curl -L --fail -o "$PARTS/$part" "https://github.com/$REPO_SLUG/releases/download/$TAG/$part"
done < "$DATA/parts.txt"
python3 - <<'PY'
import hashlib,json,sys
from pathlib import Path
data=Path('.data'); parts=data/'parts'; idx=json.loads(Path('PACKAGE_INDEX.json').read_text())
for p in idx['parts']:
    f=parts/p['part']; got=hashlib.sha256(f.read_bytes()).hexdigest()
    if got!=p['sha256']: print('SHA mismatch',p['part']); sys.exit(1)
print('SHA256 OK',len(idx['parts']),'parts')
PY
mkdir -p "$DATA/root"
for part in "$PARTS"/*.zip; do unzip -q -o "$part" -d "$DATA/root"; done
python3 tools/review.py "$DATA/root/fraudtest" --out "$DATA/REVIEW_REPORT.md" || true
echo "Review report: $DATA/REVIEW_REPORT.md"
echo "Preview: $DATA/root/fraudtest/preview.html"
if [ "${1:-}" = "--preview" ] && command -v open >/dev/null 2>&1; then open "$DATA/root/fraudtest/preview.html"; fi
