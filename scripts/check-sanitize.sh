#!/bin/bash
# Scan the skill package for accidental secrets. Run from repo root or scripts/.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "Sanitize scan in $ROOT"
echo "======================"

# Skip .git
GREP=(grep -RInE --binary-files=without-match --exclude-dir=.git)

patterns=(
  '849[0-9]{8}'
  '843[0-9]{8}'
  '84[0-9]{9}'
  '\+84[0-9]{8,}'
  '0[0-9]{9}'
  'AIza'
  'sk-'
  'ghp_'
  'xox[baprs]-'
  'BEGIN [A-Z ]*PRIVATE KEY'
  'token'
  'key='
  '@g\.us'
)

fail=0
for pat in "${patterns[@]}"; do
  echo
  echo "### pattern: $pat"
  if "${GREP[@]}" "$pat" . ; then
    echo "(hits listed above)"
  else
    echo "(no matches)"
  fi
done

echo
echo "Done. Review every hit: placeholders and documentation are OK; real numbers, JIDs, or keys are not."
