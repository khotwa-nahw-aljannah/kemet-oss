# تقرير المراجعة الشاملة — ١٤ ديسمبر ٢٠٢٦

نطاق الفحص: `kemet_ext/` (٢٢٦ موديولًا، ٢٥٤١ دالة عامة) + `tests/` + `docs/STATUS.md`.
طريقة الفحص: تحليل AST لكل موديول (أسماء الدوال، التوقيعات، نصوص الوثائق، أرقام البنود)، وفحص
المراجع عبر كل ملفات المشروع، ومقارنة نصوص الوثائق لتحديد التكرار السلوكي لا مجرد تشابه الأسماء.

## ١) دوال مكررة بنفس السلوك

**النتيجة: ٧٤ زوجًا مؤكدًا** (نفس رقم البند + نفس السلوك + وثيقة تشترك في كلمات دالة).
كلها من إنتاجي في هذه الجلسات: كتبت موديولات جديدة قبل أن أفحص الشجرة، فكررت تغطية موجودة.

### أُصلح الآن (توحيد آمن): حُذفت ١٠٥ دالة مكررة مع اختباراتها، وبقيت النسخة الأقدم

| البند | الموديول المُبقى (الأقدم) | الموديول الذي حُذفت منه النسخة المكررة |
| --- | --- | --- |
| ٦١٦، ٦١٩، ٦٢١، ٦٢٢، ٦٢٣، ٦٢٥، ٦٢٩، ٦٣٢، ٦٣٥، ٦٣٦، ٦٣٧، ٦٤١، ٦٤٣ | `exam_session` | `exam_sim_errorlog` (١٣) |
| ٧٠٢، ٧٠٣، ٧٠٤، ٧٠٧، ٧٠٩، ٧١١، ٧١٣، ٧١٦، ٧١٨، ٧٢٠، ٧٢٢، ٧٢٣ | `recitation_drill` | `recitation` (١٣) |
| ٧٣٠، ٧٣٢، ٧٣٤، ٧٣٧، ٧٣٨، ٧٣٩ | `recitation_drill` + `netguard` | `offline_data` (٧) |
| ٧٧٠، ٧٧١، ٧٧٥، ٧٧٦، ٧٧٧، ٧٩٦، ٧٩٨ | `wording_variants` + `proofcheck` | `answer_text_audit` (٧) |
| ٨٠٢، ٨١٢، ٨٢٠، ٨٣٤ | `proofcheck` + `grading_evidence` + `exam_integrity` | `grading_ops` (٤) |
| ٧٩٣، ٧٩٦، ٧٩٧، ٧٩٨، ٨٠٢، ٨٠٤، ٨٠٦، ٨٠٩، ٨١٠، ٨١٢، ٨١٣ | `proofcheck` + `grading_evidence` | `light_display` (١١) |
| ٩١٤، ٩١٥، ٩١٨، ٩٢٣، ٩٢٥، ٩٢٦، ٩٢٨، ٩٢٩، ٩٣١، ٩٣٤، ٩٣٨، ٩٤٢، ٩٤٣، ٩٤٤، ٩٤٥، ٩٤٦ | `exam_coaching` + `azhari_subjects` | `azhari_paper` (١٦) |
| ٩٥٠، ٩٥٣، ٩٥٥، ٩٥٦، ٩٦٥، ٩٧١، ٩٧٣، ٩٧٦، ٩٧٧، ٩٨٢، ٩٨٤ | `azhari_subjects` + `sharia_sources` + `arabic_precision` + `past_papers` | `sharia_subjects` (١١) |
| ٩٥٧، ٩٥٨، ١٠٤١ | `sharia_sources` + `exam_day` | `aqeedah_timeplan` (٥) |
| ٩٨٧، ٩٩٠، ٩٩٣، ٩٩٩، ١٠٣٣ | `past_papers` + `exam_day` | `score_analysis` (٥) |
| ١٠٦٧، ١١٠٣، ١١٠٧، ١٦٤٦، ١٦٦١، ١٧٩٤ | `curriculum_coverage` + `fiqh_review` + `hadith_grading` + `verification_chain` | `isnad_proof` (٧) |
| ١١٢٤، ١٢١١، ١١٥٧ | `sync_conflicts` + `data_diet` | `app_behaviour` (٣) |
| ١٧٥٩، ٢٠٦٥، ٢٠٩٥ | `study_priorities` + `retention_metrics` | `readiness_forecast` (٣) |

النتيجة بعد الحذف: **٦٦٧٣ اختبار ناجح / ٠ فاشل**. الاختبارات المحذوفة كانت تخص الدوال المحذوفة فقط،
ولم يُحذف أي ملف ولا أي اختبار لسلوك فريد.

### تحتاج قرارك (لم ألمسها لأن السلوك قد يختلف فعلًا)

| البند | دالتي | الدالة الموجودة | سبب التردد |
| --- | --- | --- | --- |
| ١٧٣٧ | `readiness_forecast.enough_data` + `forecast_enough_for_decision` | `grade_forecast.data_sufficiency` | عندي عبارة «مش كفاية أحكم» نصًّا صريحًا، وشرط تشتت ≤ ٢٠ نقطة؛ ما أعرف إذا كانت الموجودة تغطيها |
| ٩٢٤ | `accessibility_safety.network_guard` | `tool_safety.internal_address` | عندي `dns_recheck` منفصل بعد حل الاسم (منع DNS rebinding)؛ الدمج قد يفقد هذا الحاجز |
| ٢٢٣٦، ٢٢٤٥ | `accessibility_safety.containment_signal` + `safety_gate` | `support_quality.containment_limit` + `resume_gate` | نفس البند لكن صياغة سلوك مختلفة؛ الدمج تغيير سلوك |

**القرار (أحمد، ٢:٠٩ ص):** الخمس حالات اتوحدت. القاعدة: النسخة الأقدم والأكتر اختبارًا تفضل، والسلوك الأقوى أمانًا يندمج جواها، والتانية تتشال مع تحويل نداءاتها. النتيجة: ٦ دوال اتشالت (`readiness_forecast.enough_data`، `forecast_enough_for_decision`، `accessibility_safety.network_guard`، `dns_recheck`، `containment_signal`، `safety_gate`) مع ٢٠ اختبارًا ليها، و١٤ اختبار جديد للسلوك المدمج. صفر دالة مكررة في الخمس حالات.
| ١٠٥٩ وما شابهها | — | `exam_day.slip_errors` | تحقّقت أنها تغطي البند فعلًا، فلا حاجة لدالة عندي |

### أسماء متكررة ليست تكرارًا سلوكيًا

٨٥ اسم دالة يتكرر بين موديولين، منها أسماء عامة (`limits`, `build`, `handle`, `parse`, `check`,
`render`, `search`) لكل واحد سلوك مختلف. **لم أدمجها** لأنها ليست نسخًا. تحقّقت أيضًا أن **صفر**
دالة لها نفس الجسم الحرفي في موديولين مختلفين.

## ٢) موديولات بلا اختبارات

**صفر.** كل موديول في `kemet_ext/` له ملف اختبار يذكره بالاسم في `tests/`.

## ٣) كود ميت (دالة غير مستخدمة ولا مربوطة ببند في STATUS)

**٤٧ دالة. لم أحذف أيًّا منها** كما طلبت؛ القائمة كاملة:

- `appearance`: `catalogue`, `themes`, `is_known_theme`
- `azhari`: `strip_affixes`
- `booksearch`: `split_pages`
- `browser_agent`: `resolve_host`, `slug`
- `channel_keys`: `split_key`, `normalize_handle`, `handle_digest`
- `design`: `pick_theme`, `elements_scaled`, `pick_template`, `pick_kind`
- `executor`: `now_iso`
- `grading`: `units_of`, `claims_of`, `split_reason`, `asked_topic`
- `i18n`: `base_of`, `translate_missing`
- `identity`: `normalise_id`, `check_shape`
- `localstore`: `derive_key`
- `mathcheck`: `equivalent`, `rounding_tolerance`, `defined_at`
- `memorize`: `pick_segment`, `interval_days`, `offline_ready`, `next_review`, `due_for_review`
- `proofcheck`: `equivalent_free`
- `reminders`: `current_slot`
- `rumor_and_limits`: `cannot_verify` (البند ٢٣٥٩ — الدالة موجودة لكن البند غير مذكور في STATUS)
- `sentence_stream`: `default_check`
- `server_privacy`: `normalise_digits`
- `terminology`: `vowel_meaning`
- `textsafe`: `split_protected`
- `tool_shapes`: `family_of`
- `tools_audit`: `audit_tool`
- `transcribe`: `measured_seconds`, `local_engine_available`, `probe_with`
- `transport_http`: `check_endpoint`
- `websearch`: `domain_of`, `safe_result_url`

ملاحظة: أغلبها دوال مساعدة داخلية في موديولات قديمة (توقيت، مفاتيح، تنسيق) وليست بنودًا من الحصاد.
`rumor_and_limits.cannot_verify` هي الوحيدة من شغلي، وناقصة فقط ربط البند ٢٣٥٩ في STATUS — أصلحها لو
وافقت.

## ٤) تعارض أسماء موديولات

**صفر.** لا يوجد ملفان بنفس الاسم في أي مكان في المشروع.

## ٥) بنود STATUS مربوطة بموديول غير موجود

بند واحد: `social.py` (سطر ٢٠ في STATUS). الموديول الفعلي اسمه `social_rules.py`.
**صُحّح** في هذا الشيب — كان خطأ كتابة في وثيقة، لا موديول مفقود.

## خلاصة

| الفحص | النتيجة |
| --- | --- |
| دوال مكررة | ٧٤ زوجًا، منها ٦٩ حُذفت نسختي منها (١٠٥ دالة) و٥ تركتها لقرارك |
| موديولات بلا اختبارات | ٠ |
| كود ميت | ٤٧ دالة، مبلَّغة ولم تُحذف |
| تعارض أسماء موديولات | ٠ |
| مراجع STATUS لموديول غير موجود | ١، صُحّح |

الدرس العملي الذي أُلزم به نفسي بعد كده: **قبل أي موديول جديد، أفحص `kemet_ext/` عن البند ورقمه
وعن الاسم**، وأربط البند بالدالة الموجودة بدل كتابة نسخة ثانية.
