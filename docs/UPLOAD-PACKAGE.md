# باقة الرفع — جاهزة، مستنية كلمة واحدة

**مفيش حاجة اترفعت.** الملف ده بيوصف اللي هيحصل لما صاحب الحساب يقول «ارفع».

## اللي بيتشحن

| الجزء | الملفات |
| --- | --- |
| الويب | `web/tasks.js`، `web/tasks-view.js`، `web/tasks.test.js`، `web/styles.css`، `web/delivery.js`، `web/app.js`، `web/intro.js`، `web/sw.js`، `web/index.html` |
| التطبيق | `app/local_stt.py` (جديد)، `app/transcribe.py`، `app/whatsapp_webhook.py`، `app/api.py`، `app/user_tasks.py` (جديد)، `app/unified.py`، `app/config.py`، `app/initiative_worker.py` |
| النواة | `kemet_ext/transcribe.py`، `kemet_ext/proactive.py`، `kemet_ext/speech.py`، `kemet_ext/browser_agent.py`، `kemet_ext/assemble.py` |
| الميجريشن | `0334_initiative_state.sql`، `0335_app_conversations.sql`، `0336_unified_app_surface.sql`، `0337_user_tasks.sql` + `migrations/digests.json` |
| الاختبارات | `tests/test_local_stt_server.py`، `tests/test_review_medium.py`، `tests/test_user_tasks.py`، `tests/test_voice_privacy_gate.py`، وتحديثات على `test_browser_agent.py` و`test_proactive_wiring.py` |

كل الملفات دي متآرشفة في `/downloads/kemet-ext/` ومطابقة حرفيًا لنسخة الشغل.

## الميجريشن
الـDockerfile بيشغّل `python -m scripts.apply_migrations` مع كل بداية، فالميجريشن بتيجي لوحدها.
قبل الرفع، اختبر الترتيب على قاعدة تجريبية:
```
KEMET_DATABASE_URL=... python -m scripts.apply_migrations --dry-run
```

## إعدادات التفعيل بتاعة أحمد (متغيرات بيئة، مش كود)
```
# الأسطح الموحّدة: مفتوحة لحسابه بس، مش للكل
KEMET_UNIFIED_APP_OWNERS=<owner_id بتاع أحمد>

# التحويل المحلي (اختياري: لو السيرفر مش محمّل عليه الموديل، سيبها فاضية
# وسيب KEMET_LOCAL_STT_SERVER فاضي — التطبيق هيقول «ابعت كتابة» بأدب)
KEMET_LOCAL_STT_SERVER=
KEMET_LOCAL_STT_BIN=
KEMET_LOCAL_STT_MODEL=

# نص الفويس مايتخزنش (الافتراضي) — سيبها فاضية
KEMET_TRANSCRIPT_KEEP=

# مفيش إرسال سحابي للصوت — سيبها فاضية
KEMET_VOICE_REMOTE_CONSENT=

# ردود الشات الخاص بيه بتتوافق تلقائي (سلوك موجود، مش جديد)
KEMET_AUTO_REPLY_WHATSAPP_NUMBER=<رقمه>
KEMET_AUTO_REPLY_CHAT_ID=<chat id لو بيستخدم تليجرام>
```

## الخطوة الواحدة
```
cd /tmp/khd
python -m scripts.apply_migrations --dry-run          # لازم يعدي
/tmp/w_venv/bin/python -m pytest -q tests            # الاختبارات كلها
node web/tasks.test.js && node web/delivery.test.js  # اختبارات الشاشة
git add -A && git commit -m "unified channels + tasks screen + local STT + review fixes"
git push                                             # Railway بيبني وينشر لوحده
```
بعد النشر: `GET /health` لازم يرجّع 200، و`python -m scripts.apply_migrations --dry-run` على قاعدة الإنتاج يقول «مفيش حاجة متبقية».

## الرجوع
- الكود: `git revert` للكوميت، والنشر بيرجع في دقيقة.
- الميجريشن: كلها إضافية (جداول جديدة)، مفيش عمود قديم اتغير — فالرجوع مش محتاج دروب.
- الميزة الجديدة كلها مقفولة بمتغير بيئة: `KEMET_UNIFIED_APP_OWNERS` فاضي = مفيش حد بيشوف السطح الجديد.

## حاجات متقفلة عمدًا
- **رفع**: محتاج كلمة صاحب الحساب.
- **small model**: مش متشحن، بند على الديسكتوب.
- **d14-7**: خطر مقبول، مفيش تغيير.
- **Hindsight**: فكرة في الباك لوج بس، مفيش كود.
