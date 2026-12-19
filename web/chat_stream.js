/* قراءة الرد المتدفّق (SSE) في الواجهة: النص بيظهر وهو بينزل، وفيه وقف.
   منطق صافي بلا DOM: بياخد reader ويرجّع النص، عشان يتختبر بـnode. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.KemetChatStream = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  function parseFrame(line) {
    // إطار واحد: "data: {...}" أو "data: [DONE]" أو تعليق ": ping"
    if (!line || line.charAt(0) === ":") return null;
    if (line.indexOf("data:") !== 0) return null;
    var body = line.slice(5).trim();
    if (!body) return null;
    if (body === "[DONE]") return { done: true };
    try {
      var parsed = JSON.parse(body);
      if (parsed && typeof parsed.delta === "string") return { delta: parsed.delta };
      if (parsed && typeof parsed.attachment_note === "string") return { attachmentNote: parsed.attachment_note };
      // تصحيح بعد الستريم: الرقم اللي مالوش مصدر بيتشطب.
      if (parsed && parsed.correction && typeof parsed.correction === "object") {
        return { correction: parsed.correction };
      }
      // إطارات الحالة (drafting / drafted / disabled / failed) بتوصل للواجهة
      // عشان تعرف تعمل إيه بعد ما الستريم يقفل.
      if (parsed && typeof parsed.status === "string") {
        return { status: parsed.status, done: parsed.done === true, frame: parsed };
      }
      return null;
    } catch (err) {
      return null;
    }
  }

  async function read(reader, handlers) {
    var api = handlers || {};
    var decoder = new TextDecoder("utf-8");
    var buffer = "";
    var text = "";
    var stopped = false;
    var lastStatus = "";
    var lastFrame = null;
    var lastCorrection = null;
    var lastSource = null;

    function push(delta) {
      text += delta;
      if (api.onDelta) api.onDelta(delta, text);
    }

    while (true) {
      var step = await reader.read();
      if (step.done) break;
      buffer += decoder.decode(step.value, { stream: true });
      var index = buffer.indexOf("\n\n");
      while (index >= 0) {
        var frame = buffer.slice(0, index);
        buffer = buffer.slice(index + 2);
        var parsed = parseFrame(frame.trim());
        // الحالة الأول: إطار زي {"status":"disabled","done":true} لازم
        // يتسجّل قبل ما نرجع، وإلا الواجهة ماتعرفش إن مفيش مسودة.
        if (parsed && parsed.status) {
          lastStatus = parsed.status;
          lastFrame = parsed.frame || null;
          if (api.onStatus) api.onStatus(parsed.status, parsed.frame || null);
        }
        if (parsed && parsed.correction) {
          lastCorrection = parsed.correction;
          if (api.onCorrection) api.onCorrection(parsed.correction, text);
        }
        // سطر المصدر: بييجي مع إطار الحالة في الآخر، وبيتعرض تحت الرد.
        if (parsed && parsed.source) {
          lastSource = parsed.source;
          if (api.onSource) api.onSource(parsed.source, text);
        }
        if (parsed && parsed.attachmentNote && api.onAttachmentNote) api.onAttachmentNote(parsed.attachmentNote);
        if (parsed && parsed.delta) push(parsed.delta);
        if (parsed && parsed.done) {
          return { text: text, stopped: stopped, done: true,
                   status: lastStatus, frame: lastFrame,
                   correction: lastCorrection, source: lastSource };
        }
        index = buffer.indexOf("\n\n");
      }
    }
    return { text: text, stopped: stopped, done: false,
             status: lastStatus, frame: lastFrame,
             correction: lastCorrection, source: lastSource };
  }

  async function send(url, options) {
    var api = options || {};
    var response = await fetch(url, {
      method: "POST",
      headers: Object.assign({ "content-type": "application/json" }, api.headers || {}),
      body: JSON.stringify(api.body || {}),
      credentials: "same-origin",
      signal: api.signal
    });
    if (!response.ok || !response.body) {
      return { ok: false, status: response.status, text: "", stopped: false };
    }
    var reader = response.body.getReader();
    var result = await read(reader, api);
    return Object.assign({ ok: true, status: response.status }, result);
  }

  return { parseFrame: parseFrame, read: read, send: send };
});
