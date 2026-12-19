# الدوال اللي كانت مكتوبة ومش موصولة — الحكم والدليل

**المصدر:** `scripts/check_audit_rows.py` على `docs/AUDIT-49.md` (٤١ صف) طلّع ١٢ صف
فيهم دالة مكتوبة ومش موصولة. كل صف هنا ليه حكم واحد: **موصولة** (اتوصلت الجولة دي
باختبار بيثبت إنها بتتنادى) · **مكررة** (فيه بديل شغال في التطبيق الحيّ، ومثبت
باختبار إنه بيعمل نفس الشغل) · **مش مستحقة الآن** (مفيش مسار في التطبيق الحيّ
محتاجها، والسبب مكتوب).

| # | الدالة | الملف | الحكم | الدليل / السبب | شرط إعادة الفتح |
|---|---|---|---|---|---|
| ٥٩ | `confidence_flag` | `kemet_ext/archive_export.py` | **موصولة** | بقت جزء من بلوك الذاكرة في `app/brain/assistant_memory.prompt_block`: كل حقيقة بتتوسم «مؤكدة» (≥٠.٧٥) أو «تحتاج مراجعة». اختبار بـspy بيثبت النداء + اختبارين للحالتين. | — |
| ٨٢ | `strip_internal_errors` | `kemet_ext/archive_export.py` | **مكررة** | `app/brain/reply_guard.sanitize` بيعمل نفس الشغل ومتوصل على كل رد. اختبار بيقيس الاتنين على نفس النص: الدالة بتكشف، والـsanitize بيشيل. | لو `reply_guard` اتشال أو بقى مايغطّيش `Traceback`/`sqlalchemy`/`0x…` — ساعتها تترجع للدالة. |
| ٦١ | `clear_spoken_question` | `kemet_ext/transcript_quality.py` | **مكررة** | `app/question_guard.clarifying_question` متوصل في `chat_stream`. اختبار بيقارن الحكمين على سؤال ناقص وكامل: نفس النتيجة. | لو مسار الصوت بقى بياخد تفريغ خام قبل `question_guard` — ساعتها تتحط قبل الموديل في مسار الصوت. |
| ٥٦ | `quarantine_tool_data` | `kemet_ext/memory_display_control.py` | **مش مستحقة الآن** | التطبيق الحيّ مابيدمجش نتائج الأدوات في سجل عام: الحقائق بتتسجل من كلام المستخدم بس (`fact_extract` على `text`). | لو اتفتح مسار بيكتب ذاكرة من نتيجة أداة (زي «احفظ نتيجة البحث») — القرار ده يتحط قبل الكتابة. |
| ٨٨ | `kill_switch` | `kemet_ext/rollout_isolation.py` | **مش مستحقة الآن** | مفتاح الإيقاف في التطبيق الحيّ **عام للتسليم** (`kemet_delivery_kill_switch`). إيقاف حساب واحد محتاج عمود حالة لكل مستخدم. | لو كيميت اتفتح لأكتر من طالب واتطلب إيقاف واحد بس — محتاج عمود `suspended_at` في `kemet_users` وساعتها تتحط. |
| ١٠٢ | `headings_without_training` | `kemet_ext/curriculum_coverage.py` | **موصولة** | `app/brain/curriculum_state.uncovered` بتبني الشجرة من `kemet_curriculum` والأسئلة من `kemet_curriculum_log`، ومتوصلين على `GET /api/curriculum/uncovered`. اختبار HTTP + spy بيثبت النداء. | — |
| ١٤٠ | `post_deploy_integrity` | `kemet_ext/storage_safety.py` | **مكررة** | `scripts/post_deploy_smoke.py` + `scripts/verify_live.py` بيعملوا فحص ما بعد النشر فعليًا (٨/٨ كل جولة). | لو الفحص بقى في مكان واحد مشترك ومحتاج قرار «نستأنف الترافيك ولا لأ» — الدالة دي هي القرار. |
| ١٤٦ | `final_review_pack` | `kemet_ext/archive_export.py` | **مش مستحقة الآن** | التطبيق الحيّ ماعندهوش مسار تصدير حزمة أصلًا؛ الحاجة الحقيقية تصدير Markdown/PDF وده بند لوحده. | لو اتعمل مسار تصدير (Markdown/PDF) — الحزمة تتحط جوه التصدير كملف واحد. |
| ٤٦ | `stale` (`stale_lessons`) | `kemet_ext/exam_session.py` | **موصولة** | `app/brain/curriculum_state.stale` بتحسب آخر لمسة لكل فصل من `kemet_curriculum_log`، ومتوصل على `GET /api/curriculum/stale`. اختبار بيحط درس قديم (٤٠ يوم) وحديث (يومين) وبيتأكد إن القديم بس اللي بيطلع. | — |
| ١١ | `main` | — | **إيجاب كاذب** | بتتنادى فعليًا في `kemet_ext/selfcheck.py:185`. | — |
| ١٤٧ | `stop` | — | **إيجاب كاذب** | بتتنادى في `kemet_ext/browser_agent.py:435` (إيقاف طارئ للمتصفح). | — |
| ١٩ | `source_line` | `app/brain/source_line.py` | **إيجاب كاذب** | بتتنادى كـ`source_line.payload(...)` في `app/api.py` (نداء بالخاصية، الأداة مش شايفاه). | — |

## `language_correction`
الجرد قال إنها موجودة في الكود؛ **مش موجودة** (بحث في `app/` و`kemet_ext/` = صفر).
**الحكم: مش مستحقة.** السبب: كيميت بيرد بلهجة الطالب نفسها (`identity` + رسالة واحدة
لكل القنوات)، وأي «تصحيح لغة» قسري بيغيّر صوته من غير طلب. اللي محتاجينه فعليًا
موجود: `reply_guard` بينضّف، و`language` بيتحدد من كلام الطالب.

## الخلاصة
١٢ صف: **٣ موصولة** (`confidence_flag` · `stale_lessons` · `headings_without_training`) ·
**٣ مكررة (باختبار)** · **٣ مش مستحقة الآن (بسبب + شرط إعادة فتح)** · **٣ إيجاب كاذب**.

## حالة المناهج اللي الموصولية دي اتبنت عليها
`app/brain/curriculum_state.py`: الشجرة من `kemet_curriculum` (مادة ← فرع ← بنك)،
وآخر لمسة لكل فصل من `kemet_curriculum_log`. مفيش جدول جديد — الحالة بتتجمّع من
اللي بيتكتب أصلًا. المسارين: `GET /api/curriculum/stale` و`GET /api/curriculum/uncovered`.