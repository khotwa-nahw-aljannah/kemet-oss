#!/usr/bin/env bash
# بتقسّم حزمة الاختبارات لمجموعات صغيرة، كل مجموعة في subprocess لوحدها
# وبسقف زمني — عشان حزمة واحدة كبيرة ماتعدّي دقيقتين وتتقطع في نصها.
#
#   scripts/test_groups.sh                    # كل الملفات، ٢٥ ملف للمجموعة
#   scripts/test_groups.sh --group-size 10
#   scripts/test_groups.sh --timeout 110
#   scripts/test_groups.sh --only-slow        # الملفات البطيئة لوحدها
#   scripts/test_groups.sh --files tests/test_a.py tests/test_b.py
#
# بيطبع سطر لكل مجموعة: العدد + الثواني، وآخر سطر ملخص. بيرجع كود غير صفر
# لو أي مجموعة فشلت أو عدّت السقف.
set -uo pipefail

cd "$(dirname "$0")/.." || exit 1

# لازم نفس المفسّر اللي عليه الحزم — بايثون النظام بيرجّع فشل مضلّل.
if [ -z "${PYTHON:-}" ]; then
  if [ -x /tmp/w_venv/bin/python ]; then
    PYTHON=/tmp/w_venv/bin/python
  else
    PYTHON=python3
  fi
fi
GROUP_SIZE=25
LIMIT=110
MODE="all"
FILES=()

while [ $# -gt 0 ]; do
  case "$1" in
    --group-size) GROUP_SIZE="$2"; shift 2 ;;
    --timeout) LIMIT="$2"; shift 2 ;;
    --only-slow) MODE="slow"; shift ;;
    --files) shift; while [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; do FILES+=("$1"); shift; done ;;
    *) echo "خيار مش معروف: $1" >&2; exit 2 ;;
  esac
done

if [ ${#FILES[@]} -eq 0 ]; then
  if [ "$MODE" = "slow" ] && [ -f tests/SLOW.txt ]; then
    while IFS= read -r line; do
      [ -n "$line" ] && [ "${line#\#}" = "$line" ] && FILES+=("$line")
    done < tests/SLOW.txt
  else
    while IFS= read -r line; do FILES+=("$line"); done < <(ls tests/test_*.py)
  fi
fi

total=${#FILES[@]}
echo "مفسّر: $PYTHON · ملفات: $total · حجم المجموعة: $GROUP_SIZE · السقف: ${LIMIT}s"
failed=0
group=0
index=0
while [ $index -lt $total ]; do
  group=$((group + 1))
  chunk=("${FILES[@]:index:GROUP_SIZE}")
  index=$((index + GROUP_SIZE))
  start=$SECONDS
  out=$(timeout "$LIMIT" "$PYTHON" -m pytest "${chunk[@]}" -q -p no:randomly 2>&1)
  code=$?
  took=$((SECONDS - start))
  line=$(printf '%s\n' "$out" | grep -E "passed|failed|error" | tail -1)
  if [ $code -eq 124 ]; then
    echo "مجموعة $group: ⏱ عدّت ${LIMIT}s (${#chunk[@]} ملف) — قسّمها أصغر"
    failed=$((failed + 1))
  elif [ $code -ne 0 ]; then
    echo "مجموعة $group: ✗ ${took}s · $line"
    printf '%s\n' "$out" | grep -E "^(FAILED|ERROR)" | head -5
    failed=$((failed + 1))
  else
    echo "مجموعة $group: ✓ ${took}s · $line"
  fi
done

echo "—"
if [ $failed -gt 0 ]; then
  echo "مجموعات فشلت أو عدّت السقف: $failed من $group"
  exit 1
fi
echo "كل المجموعات نجحت: $group مجموعة"
