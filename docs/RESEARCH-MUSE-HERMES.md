# بحث: مميزات Muse وHermes، بمصدرين لكل ميزة، وبديل مجاني قبل أي «بفلوس»

تاريخ القراءة: ١٤ ديسمبر ٢٠٢٦. كل سطر تحته مصدرين اتفتحوا في نفس اليوم.

## Muse (Meta)

**إيه هو**: عائلة Muse Wonder (وMuse Wonder Full)، اتعلنت ١٢ أكتوبر ٢٠٢٦، ومتاحة عبر Meta Model API وMuse Code.
المصادر: https://research.meta.ai/blog/muse-wonder · https://dev.meta.ai/models/muse-wonder

| الميزة | المصدر الأول | المصدر الثاني | بفلوس؟ | البديل المجاني |
| --- | --- | --- | --- | --- |
| كود على مستوى المستودعات (تعديل ومراجعة ملفات كتير بالتوازي) | dev.meta.ai/models/muse-wonder («Coding at the frontier… multiple files in parallel») | research.meta.ai/blog/muse-wonder («state-of-the-art… agentic tasks») | آه: Model API بسعر $4.00 إدخال / $0.20 كاش / $20.00 خروج | Hermes Agent مفتوح المصدر ومجاني (github.com/NousResearch/hermes-agent) + موديل مفتوح الأوزان محليًا |
| وكلاء شغالين ساعات (تخطيط، وكلاء فرعيين، أدوات بالتوازي، استرجاع من الخطأ) | dev.meta.ai/models/muse-wonder («Long-running agents… run for hours») | research.meta.ai/blog/muse-wonder («Active Focus… work diligently») | آه: نفس سعر الـAPI، وMuse Wonder Full محتاج اشتراك Muse Code | تيليجرام/التطبيق بتاع كيميت نفسه + موديل مجاني بمفتاح مجاني (Gemini free tier، مسجل عندنا في `competitors.py` بمصدره) |
| استخدام الكمبيوتر (متصفح، ديسكتوب، موبايل) | dev.meta.ai/models/muse-wonder («Advanced computer use… browsers, desktop, and mobile apps») | research.meta.ai/blog/muse-wonder | آه (جزء من الموديل المدفوع) | `browser-use` و`Playwright` مفتوحين المصدر وشغالين عندنا في جرد المشاريع (رخصة MIT وApache-2.0) |
| ذاكرة نشطة عبر المحادثات + تركيز نشط | dev.meta.ai/models/muse-wonder («Active memory… Active Focus») | https://www.androidauthority.com/meta-muse-wonder-ai-models-3722247/ | آه | كيميت عنده `memory_across_channels` أصلاً في `MINE`، والتخزين محلي بلا فلوس |
| سياق ١ مليون توكن | dev.meta.ai/models/muse-wonder («Context 1M») | research.meta.ai/blog/muse-wonder | آه | مش محتاجينه: `history_budget.py` بيقصّ التاريخ على سقف توكنز، والاسترجاع من الذاكرة بدل تحميل كل حاجة |

**اللي لسه محتاج مصدر تالت قبل ما نكتب رقم**: هل فيه نسخة مجانية من منتج Muse نفسه (مش الـAPI). صفحة Meta بتقول Muse Wonder «هيروح لمنتج Muse وهيتطرح للمشتركين الأول»، ومفيش سعر منتج معلن على الصفحتين.

## Hermes (Nous Research)

**إيه هو**: اسم لحاجتين منفصلتين: **Hermes Agent** (وكيل مفتوح المصدر بتشغّله على جهازك أو سيرفر، مجاني) و**موديلات Hermes** (أوزان مفتوحة: Hermes 3 و4 و4.3).
المصادر: https://nousresearch.com/hermes.md (صفحة رسمية محدثة ٢٠٢٦-١٢-٠٧) · https://huggingface.co/NousResearch/Hermes-4-70B

| الميزة | المصدر الأول | المصدر الثاني | بفلوس؟ | البديل المجاني |
| --- | --- | --- | --- | --- |
| أوزان مفتوحة تنزّلها وتشغّلها بنفسك | huggingface.co/NousResearch/Hermes-4-70B (الموديل كارت) | nousresearch.com/hermes.md («open-weight language models») | **مجاني**: التنزيل مفتوح | هو نفسه البديل: تشغيل محلي بـllama.cpp أو Ollama |
| وضع تفكير هجين (يفكر أو يرد على طول) | huggingface.co/NousResearch/Hermes-4-70B («hybrid-mode reasoning model») | https://openrouter.ai/nousresearch/hermes-4-405b («hybrid reasoning mode… choose») | المجاني محلي؛ المدفوع عبر مستضيف | تشغيل محلي، أو موديل أصغر (14B) بنفس العيلة |
| وكيل جاهز (Hermes Agent) | nousresearch.com/hermes.md («free, open-source AI agent») | https://github.com/NousResearch/hermes-agent | **مجاني ومفتوح المصدر** | هو نفسه |
| API سحابي (Nous Portal، ٣٢٥ موديل عبر OpenRouter) | https://portal.nousresearch.com/info («access 325 models via the Nous API… powered by OpenRouter») | nousresearch.com/hermes.md (الروابط الرسمية) | آه: تسعير لكل أداة ولكل موديل | الـAPI المجاني اللي عندنا (Gemini free tier) أو تشغيل محلي |
| ترخيص الموديل | huggingface.co/NousResearch/Hermes-4-70B | https://jacar.es/en/nous-hermes-4-model/ («weights open… licence depends on size») | — | **قيد مهم**: ٧٠B و٤٠٥B مبنيين على Llama 3.1 وبيورثوا شروط ترخيص Llama |

## الخلاصة العملية لكيميت
1. **مفيش حاجة في الاتنين محتاجة فلوس عندنا**: الوكيل والذاكرة والسياق كلهم عندنا بالفعل، والبدائل المجانية مذكورة فوق لكل ميزة.
2. **اللي يستاهل نقل**: فكرة «وكلاء فرعيين بالتوازي + استرجاع من الخطأ» من Muse، و«الوضع الهجين» من Hermes (يفكر لما يحتاج، يرد على طول لما مايحتاجش). الاتنين يتعملوا فوق الموديل المجاني اللي عندنا.
3. **قيد ترخيص**: لو دخلنا Hermes 70B/405B، ترخيص Llama 3.1 بيورث. مفيش داعي، 14B أخف وأرخص ومحلي.
