# خطة إرجاع كيميت مجانًا — Postgres على Neon

## الحالة (١٦ ديسمبر ٢٠٢٦، ٢:٥٥م)
- Railway Trial: **`$4.11 · 20 days left`** — الحساب سليم، مش موقوف.
- حجم الـvolume على Trial **مسقوف ٠٫٥ جيجا**، وتكبير الـvolume **متاح على الخطط المدفوعة بس** (Hobby/Pro) — مش متاح على Trial.
- Postgres وقع بـ`FATAL: could not write to file "pg_wal/xlogtemp.169": No space left on device`، وبعدها بيفشل في الـcrash recovery ويرجع يقع.
- تطبيق kemet بيفشل لأنه بيعمل migrations قبل الإقلاع: `apply_migrations.py` → `asyncpg.connect` → `TimeoutError`.

## السبب المرجّح (استنتاج من الأرقام)
محتوى المنهج اللي التطبيق بيحمّله من الريبو = **٦٫٢ ميجا** (دروس ٤٫٧ · بنك شرعي ٠٫٧ · مقاطع فقهية ٠٫٥ · فهرس ٠٫٦) = **١٫٢٪ من ٥٠٠ ميجا**. يعني المحتوى مش هو اللي ملى القرص. اللي ملى القرص هو **WAL**: إعدادات Postgres الافتراضية بتسمح بـ`max_wal_size` لحد جيجا، والـvolume نص جيجا — فأي دفعة كتابة كبيرة (زي ٩٣٢٠ صف في استعلام) بتولّد WAL أكبر من المساحة المتاحة.

## الخطة المجانية (بدون أي فلوس)
1. **قاعدة البيانات → Neon Free**: ١ جيجا تخزين للمشروع، ١٠٠ مشروع، بدون كارت. (`https://neon.com/pricing`)
2. **التطبيق يفضل على Railway** لحد ما الـTrial يخلص (٢٠ يوم)، وبعدها **Render Free web**.
   - Render Free: بيقف بعد ١٥ دقيقة بدون زيارات، وبيرجع في ~دقيقة، **٧٥٠ ساعة/شهر** لكل workspace.
   - **Render Postgres المجاني بينتهي بعد ٣٠ يوم** — عشان كده قاعدة البيانات على Neon مش Render.
3. **UptimeRobot Free** بينبعت ping كل ٥ دقايق على Render → الخدمة تفضل صاحية وما تدخلش في الـsleep.

## اللي محتاج حساب أحمد (٣ دقايق شغل)
- حساب Neon (إيميل أو GitHub) → ينسخ `DATABASE_URL` (بصيغة `postgresql://...?sslmode=require`).
- (اختياري، بعد ٢٠ يوم) حساب Render + UptimeRobot.

## اللي بيتعمل بكود بس (مش محتاج حساب)
- `railway variables --set DATABASE_URL=...` أو من اللوحة: Variables → `DATABASE_URL`.
- التطبيق بيعمل migrations + تحميل المحتوى **أوتوماتيك عند الإقلاع** من ملفات الريبو، فمفيش خطوة يدوية لبناء المحتوى.
- بعد ما الداتابيز الجديدة تشتغل: `GET /health` و`GET /` لازم ٢٠٠، وبعدها `/api/search/documents?q=…` للتأكد إن المقاطع اتحمّلت.

## لو عايزين نحافظ على بيانات الطلبة القديمة
- الـvolume ممكن يتنزّل كملفات من غير ما تشتري خطة: `railway volume files download` (محتاج تثبيت Railway CLI وتسجيل دخول بحساب أحمد).
- بعد التنزيل: نشغّل Postgres محليًا على نسخة من مجلد البيانات، `pg_dump`، وبعدين restore على Neon.
- **مفيش داعي** لتكبير الـvolume ولا لخطة مدفوعة عشان نعمل ده.

## ⚠️ مستحقّات لسه مفتوحة (١٦ ديسمبر ٢٠٢٦، ٢:١٨م)
- **الداتابيز القديمة لسه محتاجة استرجاع بيانات الطلبة:** خدمة Postgres القديمة `7d017444-1d76-4fbd-82a7-260ac49cceee` · volume **`31d40be0-6d6e-4c0f-9043-e1c9eeaa2c99`** (`postgres-volume`) — واقفة Crashed (القرص مليان) ومالمستش. الاسترجاع: `railway volume files download` بعدين Postgres محلي + `pg_dump`.
- **الداتابيز الحالية:** خدمة `Postgres-1gRM` (`25537e77-4f26-45f5-9a26-bd76f54294a5`) · volume `0c4cd117-5478-4ddf-afaa-75851a78e0f3`. `KEMET_DATABASE_URL` على خدمة kemet بيشاور عليها بمرجع متغير.
- **محتوى المنهج المحمّل:** ٣٤٬١٩٨ مقطع (سؤال-بسؤال) من ٢٧ مادة، ملف `data/curriculum-lesson-chunks.json` (٢٥٫٨ ميجا) في الريبو. التحميل بدُفعات ٥٠٠ صف — **ممنوع** إدخال أكتر من ١٠٠٠ صف في استعلام واحد (سقف asyncpg ٣٢٬٧٦٧ باراميتر).

# redeploy trigger 16 Dec 15:25 — fresh empty volume

- redeploy 15:41 (volume wiped, trgm index dropped)

- redeploy 15:44
