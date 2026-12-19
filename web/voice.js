// صوت في المتصفح: مجاني، بلا مفتاح ولا سيرفر. كل حاجة بتتكشف الأول (feature detection).
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.KemetVoice = factory();
})(typeof self !== "undefined" ? self : this, function () {
  function canSpeak(w) { w = w || (typeof window !== "undefined" ? window : {}); return !!(w.speechSynthesis && w.SpeechSynthesisUtterance); }
  function recognitionCtor(w) { w = w || (typeof window !== "undefined" ? window : {}); return w.SpeechRecognition || w.webkitSpeechRecognition || null; }
  function canListen(w) { return !!recognitionCtor(w); }
  function plain(text) { return String(text || "").replace(/[`*#_>]/g, "").replace(/https?:\/\/\S+/g, "").trim(); }
  function speak(text, w, onEnd) {
    w = w || window;
    if (!canSpeak(w)) return false;
    var t = plain(text); if (!t) return false;
    w.speechSynthesis.cancel();
    var u = new w.SpeechSynthesisUtterance(t); u.lang = "ar-EG";
    if (onEnd) { u.onend = function () { onEnd(); }; u.onerror = function () { onEnd(); }; }
    w.speechSynthesis.speak(u); return true;
  }
  function listen(onText, onEnd, w) {
    w = w || window;
    var C = recognitionCtor(w); if (!C) return null;
    var r = new C(); r.lang = "ar-EG"; r.interimResults = false; r.maxAlternatives = 1;
    r.onresult = function (e) { var s = e.results && e.results[0] && e.results[0][0]; if (s) onText(s.transcript); };
    r.onend = r.onerror = function () { if (onEnd) onEnd(); };
    r.start(); return r;
  }
  return { canSpeak: canSpeak, canListen: canListen, speak: speak, listen: listen, plain: plain };
});
