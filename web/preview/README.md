# أدوات معاينة الواجهة (للمطوّرين فقط)

مش جزء من التطبيق اللي بيتخدم للمستخدم — ملفات مساعدة عشان أي حد يعدّل
`web/` يشوف النتيجة بالعين قبل ما يقول خلص.

| الملف | بيعمل إيه |
|---|---|
| `build_assets.py` | بيبني أصول هوية كليوباترا في `web/media` و`web/icons` من الصورة المعتمدة `design/cleopatra-pharaonic-v1-night-screen-glow.png`. شغّله من جذر الشجرة: `python3 web/preview/build_assets.py` |
| `mock_server.py` | سيرفر وهمي بيرد على `/api` ببيانات معاينة، عشان `index.html` + `app.js` يشتغلوا من غير الباك-إند: `python3 web/preview/mock_server.py 8765 web` |
| `shoot.mjs` | بيصوّر الـrender من كروم headless (CDP من غير مكتبات): `node web/preview/shoot.mjs http://127.0.0.1:8765 /downloads/shots after` |

فيديو الإنترو بيتقص من الفيديو المعتمد على ثانيتين بالأمر:

```bash
ffmpeg -y -ss 0 -t 1.8 -i design/cleopatra-flow/kemet-flow-video.mp4 -an \
  -c:v libx264 -preset slow -crf 19 -profile:v high -pix_fmt yuv420p \
  -movflags +faststart web/media/intro.mp4
```
