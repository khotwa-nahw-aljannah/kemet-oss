# كيميت على ويندوز

نافذة صغيرة فيها شات مع كيميت، وشاشة جهازك بتظهر جنبه، وزرار إيقاف فوري.

## التشغيل من المصدر
```powershell
cd kemet_desktop
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:KEMET_SERVER = "https://<عنوان-كيميت>"
python app.py
```

## المفاتيح
- **Esc** — إيقاف فوري في أي لحظة.
- **F5** — صورة للشاشة الآن.

## الأمان
- كل خطوة بتتسجل في قايمة الخطوات، ومعاها مسار الصورة.
- أي خطوة فيها دفع/إرسال/حذف/كلمة سر بتسألك **قبل** التنفيذ، ولو قلت لأ بتتخطى.
- سقف ١٠ خطوات للمهمة الواحدة.
- pyautogui بيقف لوحده لو حرّكت الماوس للكورنر الأعلى شمال (failsafe).

## البناء لملف exe
```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```
الناتج: `dist\KemetDesktop.exe`. مفيش أي دفع ولا ترخيص مدفوع: PySide6 (LGPL)، pyautogui، mss، pillow.

## السيرفر
التطبيق بيبعت الطلب على `POST {KEMET_SERVER}/api/desktop/plan` وبيستقبل:
```json
{"reply": "تمام، هعمل كذا", "steps": [{"kind": "click", "x": 100, "y": 200, "note": "افتح البرنامج"}]}
```
ولو المسار مش موجود على السيرفر، التطبيق بيقول كده بصراحة بدل ما يدّعي إنه نفّذ.
