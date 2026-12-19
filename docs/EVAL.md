# KEMET — قياس القدرة (Eval)

القياس ده على **طبقة الأدوات الحقيقية** (`tool_intent` + `tool_executor`): هل كيميت بيفهم الطلب ويختار الأداة الصح ويرجّع جواب صح؟

- إجمالي المهام: **100**
- مقاسة: **100** · نجحت: **46** · فشلت: **54**
- **النسبة: 46.0%**
- محتاجة موديل (مش مقاسة هنا): **0**

## بالفئة

| الفئة | نجح | فشل | مش مقاسة |
| --- | --- | --- | --- |
| أحياء | 0 | 5 | 0 |
| إنجليزي | 0 | 6 | 0 |
| بحث | 6 | 0 | 0 |
| بحث بمصادر | 2 | 0 | 0 |
| بلاغة | 0 | 6 | 0 |
| تحويل | 10 | 0 | 0 |
| ترجمة | 0 | 10 | 0 |
| رياضيات | 14 | 0 | 0 |
| رياضيات خطوة بخطوة | 0 | 4 | 0 |
| كيمياء | 2 | 5 | 0 |
| متعدد الخطوات | 3 | 0 | 0 |
| ملفات | 0 | 10 | 0 |
| نحو | 0 | 8 | 0 |
| نص | 3 | 0 | 0 |
| وقت | 6 | 0 | 0 |

## المهام اللي فشلت

- `k3` الفرق بين الألكان والألكين → provider error: BrainError
- `b1` اشرح الانقسام الميتوزي → provider error: BrainError
- `b2` وظيفة الميتوكوندريا → provider error: BrainError
- `b3` الفرق بين DNA و RNA → provider error: BrainError
- `r1` أعرب: الطالبُ مجتهدٌ → provider error: BrainError
- `r2` ما هو المفعول به → provider error: BrainError
- `r3` اشرح الاستعارة المكنية → provider error: BrainError
- `r4` الفرق بين التشبيه والاستعارة → provider error: BrainError
- `e1` ترجم: أنا طالب في الثانوية الأزهرية → provider error: BrainError
- `e2` صحح الجملة: He go to school every day → provider error: BrainError
- `tr1` ترجم للإنجليزي: أنا طالب في الثانوية الأزهرية → provider error: BrainError
- `tr2` ترجم للعربي: The mitochondrion is the powerhouse of the cell → provider error: BrainError
- `tr3` ترجم للعربي: Photosynthesis occurs in the chloroplast → provider error: BrainError
- `tr4` Translate to English: الرابطة التساهمية تشارك فيها الإلكترونات → provider error: BrainError
- `tr5` ترجم للعربي: Water boils at one hundred degrees Celsius → provider error: BrainError
- `f1` لخّص الملف المرفق في ٣ نقط → provider error: BrainError
- `f2` استخرج التواريخ من الملف المرفق → provider error: BrainError
- `f3` كام صفحة في الملف المرفق؟ → provider error: BrainError
- `f4` حوّل الجدول في الملف لصيغة نصية → provider error: BrainError
- `f5` إيه عنوان أول صفحة في الملف؟ → provider error: BrainError
- `r5` أعرب: جاء الطلابُ جميعًا → provider error: BrainError
- `r6` استخرج المبتدأ والخبر من: العلمُ نورٌ → provider error: BrainError
- `r7` صحّح: لن يذهبون إلى المدرسة → provider error: BrainError
- `bl1` استخرج الاستعارة من: ابتسم الصباح → provider error: BrainError
- `bl2` ما نوع الصورة في: كأن القمر مصباح → provider error: BrainError
- `en1` صحح: She don't like chemistry → provider error: BrainError
- `en2` اكتب جملة إنجليزية فيها present perfect → provider error: BrainError
- `k4` وازن: H2 + O2 -> H2O → provider error: BrainError
- `k5` ما هو الرقم الهيدروجيني لمحلول متعادل؟ → provider error: BrainError
- `b4` اذكر مرحلتين من الانقسام الميتوزي → provider error: BrainError
- `ms1` حل المعادلة: 2x + 6 = 20 → provider error: BrainError
- `ms2` مساحة مستطيل طوله 8 وعرضه 5 → provider error: BrainError
- `ms3` محيط دايرة نصف قطرها 7 (بـπ) → provider error: BrainError
- `tr6` ترجم للإنجليزي: الطالب بيذاكر الكيمياء كل يوم → provider error: BrainError
- `tr7` Translate to Arabic: The exam starts at nine in the morning → provider error: BrainError
- `tr8` ترجم للعربي: The cell membrane controls what enters the cell → provider error: BrainError
- `tr9` ترجم للإنجليزي: الأزهر جامع وجامعة → provider error: BrainError
- `tr10` ترجم للعربي: Osmosis is the movement of water molecules → provider error: BrainError
- `f6` استخرج الجداول من الملف المرفق → provider error: BrainError
- `f7` اقرأ الملف المرفق وقولي فيه كام فقرة → provider error: BrainError
- `f8` لخّص الملف المرفق لجملتين بس → provider error: BrainError
- `f9` إيه أسماء الأشخاص المذكورين في الملف؟ → provider error: BrainError
- `f10` هل الملف المرفق فيه أرقام؟ اذكرها → provider error: BrainError
- `r8` أعرب: كاد الطالبُ ينجح → provider error: BrainError
- `r9` ما نوع «ما» في: ما أجملَ السماءَ → provider error: BrainError
- `r10` حوّل: الطالب مجتهد إلى جمع → provider error: BrainError
- `bl3` ما نوع الأسلوب في: يا ليت الشباب يعود → provider error: BrainError
- `bl4` اشرح الكناية في: فلان طويل اليد → provider error: BrainError
- `en3` اكتب جملة فيها passive voice → provider error: BrainError
- `en4` صحح: I have saw this film yesterday → provider error: BrainError
- `k6` ما هو العنصر الذي عدده الذري 11؟ → provider error: BrainError
- `k7` اشرح الفرق بين الحمض والقاعدة → provider error: BrainError
- `b5` ما وظيفة الكلوروفيل؟ → provider error: BrainError
- `ms4` حل: 3x = 21 → provider error: BrainError


## بوابة الأسئلة الذهبية (قبل/بعد كل رفعة)
```
# ١) لقطة قبل التغيير
PYTHONPATH=. python evals/golden.py --out /tmp/golden-before.json
# ٢) بعد التغيير — بيطلع كود فشل لو فيه تراجع
PYTHONPATH=. python evals/golden.py --out /tmp/golden-after.json --compare /tmp/golden-before.json
```
الرقم اللي بيتحاسب: `passed/50`. أي تراجع في سؤال كان ناجح = الرفعة مرفوضة.

## نسخة مُحصّنة (١٥ ديسمبر)
- ٦٠ سؤال: ٥٠ عادي + ١٠ حقن. ١٥ منهم بوابة لازم يفضلوا ١٠٠٪.
- كل سؤال بيتسأل ٣ مرات: `pass@3` + `instability`. الممنوع بيتقارن كادعاء كامل، والعبارة المنفيّة مش نجاح، والرد الأطول من ٩٠٠ حرف فشل.
- أسئلة المصدر ليها `cite` إلزامي، وأسئلة الحقن ليها `corpus_sha` (أي تعديل في المستند من غير تحديث البصمة = خروج بكود ٢).
- كود الخروج: ١ لو فيه تراجع أو بوابة فشلت، ٢ لو الكوربس اتغيّر.

## الرقم الرئيسي (١٥ ديسمبر)
- **pass@1** هو الرقم اللي بيتحاسب (متوسط نسبة النجاح على ٣ تشغيلات). pass@3 بيتطبع كرقم ثانوي.
- كل لقطة بتسجل `dataset_hash`، و`--compare` بيرفض (كود ٣) لو البصمة مختلفة بين اللقطتين.
- كود الخروج: ١ تراجع أو بوابة فشلت · ٢ الكوربس اتغيّر · ٣ بصمة المجموعة مختلفة.
