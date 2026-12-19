#!/usr/bin/env bash
# رفع كيميت خطوة واحدة: يبني الباكدج، يقسّمه، يرفع كل جزء على GitHub، ويتحقق من /health.
# الاستخدام:
#   GITHUB_TOKEN=ghp_xxx bash scripts/deploy_one_step.sh            # رفع فعلي
#   bash scripts/deploy_one_step.sh --dry-run                        # عرض اللي هيتغير بس
set -euo pipefail

REPO="khotwa-nahw-aljannah/kemet"
BASE="https://<your-deployment>"
PY="${PY:-/tmp/w_venv/bin/python}"
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

echo "== 1) بناء الباكدج =="
"$PY" /tmp/mkpkg.py | tail -3

echo "== 2) تقسيم الأجزاء =="
"$PY" /tmp/split_parts.py | tail -3

PARTS=$(ls -1 /tmp/up12/kemet-*.b64 2>/dev/null | sort)
COUNT=$(echo "$PARTS" | wc -l)
echo "أجزاء: $COUNT"

if [ "$DRY" = "1" ]; then
  echo "== dry-run: الأجزاء اللي هتترفع =="
  for part in $PARTS; do
    echo "  chunks2/$(basename "$part")  $(wc -c < "$part") bytes"
  done
  echo "== الحالة الحالية لايف =="
  curl -s --max-time 20 "$BASE/health" | head -c 200; echo
  echo "مفيش رفع في dry-run."
  exit 0
fi

: "${GITHUB_TOKEN:?لازم GITHUB_TOKEN}"
BEFORE=$(curl -s --max-time 20 "$BASE/health" | "$PY" -c "import json,sys; print(json.load(sys.stdin).get('commit',''))")
echo "commit قبل: $BEFORE"

echo "== 3) رفع الأجزاء =="
for part in $PARTS; do
  name="chunks2/$(basename "$part")"
  api="https://api.github.com/repos/$REPO/contents/$name"
  sha=$(curl -s -H "Authorization: Bearer $GITHUB_TOKEN" "$api" | "$PY" -c "import json,sys; d=json.load(sys.stdin); print(d.get('sha',''))" 2>/dev/null || true)
  body=$("$PY" - "$part" "$name" "$sha" <<'PY'
import base64, json, sys, pathlib
# GitHub بيستقبل content مشفّر بـbase64، والملف نفسه نص base64 —
# فبنشفّر بايتاته (ترميز مزدوج) عشان الملف يتحفظ كنص base64 زي ما
# الـDockerfile بيتوقّع (cat *.b64 | base64 -d).
content = base64.b64encode(pathlib.Path(sys.argv[1]).read_bytes()).decode()
payload = {"message": f"deploy: {sys.argv[2]}", "content": content}
if sys.argv[3]:
    payload["sha"] = sys.argv[3]
print(json.dumps(payload))
PY
)
  # الجسم بيعدي حجم الوسائط، فبينكتب في ملف وبيتبعت بـ--data-binary.
  printf '%s' "$body" > /tmp/gh_put_body.json
  code=$(curl -s -o /tmp/gh_put.json -w "%{http_code}" -X PUT \
    -H "Authorization: Bearer $GITHUB_TOKEN" -H "Content-Type: application/json" \
    --data-binary @/tmp/gh_put_body.json "$api")
  echo "  $name -> HTTP $code"
  [ "$code" = "200" ] || [ "$code" = "201" ] || { echo "فشل الرفع: $(head -c 300 /tmp/gh_put.json)"; exit 1; }
done

echo "== 4) التحقق من الرفع =="
for _ in $(seq 1 30); do
  sleep 10
  NOW=$(curl -s --max-time 20 "$BASE/health" | "$PY" -c "import json,sys; d=json.load(sys.stdin); print(d.get('commit',''), d.get('code',''))" 2>/dev/null || echo "? ?")
  echo "  health: $NOW"
  case "$NOW" in
    "$BEFORE"*) ;;
    *) echo "الكوميت اتغيّر ✅"; break;;
  esac
done
curl -s --max-time 20 "$BASE/health" | head -c 300; echo
