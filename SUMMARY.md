# تسليم: ذاكرة كيميت وهويته (١٦ ديسمبر ٢٠٢٦)

الحزمة دي فيها كل الملفات اللي اتلمست، بنفس المسارات في الشجرة. فكّها فوق
نسخة من `kemet-tree` وكل حاجة في مكانها.

## ملفات جديدة
- `migrations/0353_memory_identity.sql` — ١١ جدول: حقائق/ملخصات/هويات، كيانات وعلاقات
  ورصيد ثقة، ربط القنوات (`kemet_person_links` + أكوادها)، صندوق الخزنة، طابور الجهاز.
- `app/person_identity.py` — ربط قناة بشخص بكود موثّق، ومفتاح ذاكرة واحد للشخص.
- `app/vault_sync.py` — تخزين/استرجاع صندوق الخزنة المقفول. مفيش مسار فك.
- `app/routes/vault_routes.py` — `POST/GET /api/vault/box`.
- `kemet_ext/private_memory.py` — ذاكرة خاصة على الجهاز جوه الخزنة.
- `kemet_ext/device_queue.py` — طابور اللي محتاج الجهاز والجهاز مقفول.
- `tests/test_memory_persistence.py` (٥)، `tests/test_person_memory_links.py` (١١)،
  `tests/test_private_memory_blind_server.py` (١٠)، `tests/test_device_off_queue.py` (٦).
- `docs/memory-identity-architecture.md` — كل بند بحالته والحد اللي فيه.

## ملفات اتعدلت
- `app/main.py` — إنشاء جداول الذاكرة في try لوحده (كان جوه try تحميل المنهج)،
  وتركيب مسارات الخزنة.
- `app/brain/assistant_memory.py` — الحقائق بترجع بمصدرها، والبلوك بيقول «من كلامك: ...».
- `app/brain/entity_memory.py` — `known_entity_named`: اسم محفوظ في الرسالة بيفتح الذاكرة.
- `app/api.py` — البوابة الشخصية بقت تفتح على اسم كيان معروف كمان.
- `app/student_memory.py` — مفتاح الذاكرة بيقبل شخص (`person_id`) بدل قناة.
- `app/search_followup.py` — `person_scope_for` بيوصل الشخص الموثّق بالذاكرة.
- `app/unified.py` — التكرار بين القنوات بقى بيبص على الباكت اللي قبله (حافة النافذة).
- `scripts/apply_migrations.py` + `migrations/digests.json` — تسجيل وتثبيت 0353.
- `tests/test_entity_memory.py` — الرد الستريم بقى يتقفل صح (كان بيسيب اتصال يقفل TRUNCATE).

## تشغيل الاختبارات
```
KEMET_TEST_DATABASE_URL=postgresql+asyncpg://<user>@<host>/<testdb> \
python3 -m pytest tests/test_memory_persistence.py tests/test_person_memory_links.py \
  tests/test_private_memory_blind_server.py tests/test_device_off_queue.py -q
```
٣٢ اختبار، كلهم خضرا (اتأكدت في آخر تشغيل).
