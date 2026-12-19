# خريطة دمج رفيق → كيميت: البند في الجرد ↔ الموديول اللي موجود فعلًا

**الغاية:** منكتبش نفس السلوك مرتين. الجرد (`MERGE-TO-KEMET-db0544bb.md`) بيتكلم بأسماء ملفات رفيق، والبروتوتايب `kemet_ext/` فيه نفس الأفكار بأسماء تانية واختباراتها بتاعتنا. الجدول ده بيربط الاتنين، والحكم بيقول: مبني ✅ / محتاج ربط بالحيّ 🔌 / لسه ❌.

## 🟢 البنود اللي بتغيّر تجربة الرد

| بند الجرد | المكافئ عندنا | الحكم |
|---|---|---|
| `context/budget.py` — تقدير توكن عربي + تعبئة بأولوية + حماية الدور الحالي | `kemet_ext/context_budget.py` (٧ اختبارات) | ✅ مبني |
| `context/manager.py` — تجميع بلوكات السياق | `kemet_ext/context_budget.py` (نفس الموديول بيجمّع ويرتّب) | ✅ مبني |
| `providers/registry.py` — مسارات قدرات + سلاسل بدائل + تصنيف فشل | `kemet_ext/providers.py` (٩) | ✅ مبني |
| `providers/errors.py` — تصنيف ٤٢٩/مهلة/٥٠٠/مصادقة/تجاوز سياق | `kemet_ext/providers.py` (نفس التصنيف جواه) | ✅ مبني |
| `providers/quota.py` — حصص يومية لكل مزوّد | `app/quota.py` في الحيّ + `kemet_ext/providers.py` | 🔌 الحيّ عنده حصص؛ محتاج توحيد المفهومين |
| `core/textar.py` — تطبيع عربي + مطابقة على حدود الكلمة | `kemet_ext/arabic_precision.py` + `tests/test_arabic_precision.py` | ✅ مبني |
| `core/logging.py` — تنقية أي مفتاح قبل الكتابة | `app/redact.py` في الحيّ | ✅ مبني |
| `personality/mood.py` — مزاج ٤ أبعاد يتحلل لخط أساس | `kemet_ext/personality.py` (١٣) + `kemet_ext/relationship.py` (١١) | ✅ مبني |
| `personal/emotions.py` — ٦ أبعاد بشدّة وسبب وتحلل | `kemet_ext/relationship.py` (أبعاد المزاج والحالة) | ✅ مبني |
| `personal/social.py` — قراءة نية (هزار/نقد/غضب/ثناء) | `kemet_ext/social_rules.py` (٩) + `kemet_ext/social_support.py` | ✅ مبني |
| `personal/decisions.py` — سجل قرارات | `kemet_ext/durable_memory.py` + `kemet_ext/memory.py` | 🔌 محتاج نوع سجل صريح للقرارات |
| `personal/relationship.py` — عدّادات علاقة ومواضيع | `kemet_ext/relationship.py` | ✅ مبني |
| `memory/retrieve.py` — استرجاع بالكلمات + تشابه حروف | `kemet_ext/memory.py` (١١) + `kemet_ext/companion_memory.py` (١٠) | ✅ مبني |
| `memory/projects.py` — ربط سياق المشروع بالكلام | `kemet_ext/companion_memory.py` (طبقة الحقائق بمصدرها) | 🔌 محتاج نوع «مشروع» |
| `style.py` — تقسيم الردود + تأخير + وسم تعبير | `kemet_ext/voice.py` (١٠) | ✅ مبني |
| `tools/contract.py` + `permissions.py` + `registry.py` | `kemet_ext/tool_contract.py` + `tool_guard.py` + `tool_execution.py` + `tool_safety.py` | ✅ مبني |
| `skills.py` | `kemet_ext/tool_api.py` + `tools_audit.py` | 🔌 محتاج مراجعة تغطية |
| `vision/errors.py` — تحليل رسائل الخطأ بأنماط | `kemet_ext/exam_sim_errorlog.py` + `honesty.py` | 🔌 جزئي |
| `orchestrator/router.py` | `kemet_ext/router.py` | ✅ مبني |
| `orchestrator/council.py` | `kemet_ext/providers.py` (سلاسل البدائل) — مفيش مجلس آراء متعدد | ❌ لسه |
| `orchestrator/agent.py` | `kemet_ext/browser_agent.py` + `tool_execution.py` | 🔌 جزئي |
| `initiative.py` — مبادرة بسقف يومي وساعات هدوء | `kemet_ext/webhook_guard.py` + منطق المبادرة في `assemble` | 🔌 محتاج worker/cron على السيرفر |

## اللي خلص فعلًا في الحيّ (متحقق باختبارات)

- `app/companion.py` (٣١٣ سطر) مربوط في `app/brain/drafting.py` — `apply` + `observe` + `state_block`، والمفتاح `KEMET_COMPANION` مقفول افتراضيًا.
- **١١٢ اختبار ناجح / ٠ فاشل** على ٩ ملفات (drafting, companion wiring/memory, context budget, honesty ×2, personality, prompting, voice) على Postgres حقيقي.
- **١٣ ناجح / ٠ فاشل** في `tests/test_companion_wiring.py` لوحده.

## اللي لسه بجد (بالترتيب)

1. 🔌 **الربط**: الـ`kemet_ext` عنده السلوك، والحيّ عنده `app/` بمسمّيات تانية. الناقص جسر واحد يوصّل `context_budget` و`personality` و`voice` في `drafting.py` بدل نسخة تانية.
2. ❌ **المجلس** (`council.py`) — مش موجود بأي صورة.
3. 🔌 **المبادرة** على السيرفر محتاجة worker/cron مش موجود.
4. 🔴 **مش هينقل خالص**: النافذة (`gui/`)، التقاط الشاشة (`vision/screen.py`)، نطق SAPI (`voice/tts.py`)، أدوات الجهاز (`run_command`/`open_app`/`write_file`/`read_file`/`list_dir`/`capture_screen`)، سكربتات ويندوز.
