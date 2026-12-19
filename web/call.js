/* وضع المكالمة: مايك مفتوح، والكلام بيتقطع لوحده (VAD)، والرد بيتقال بصوت.
 *
 * كله في المتصفح: التسجيل بـMediaRecorder، وقياس الصوت بـAnalyserNode،
 * والنطق بـspeechSynthesis. التحويل والرد على السيرفر في /api/voice/turn،
 * واللي بيحكم لو الصوت يطلع برّه هو بوابة الخصوصية هناك — مش هنا.
 */
(function () {
  "use strict";

  var SILENCE_MS = 900;        // سكات بعد الكلام = الدور خلص
  var MIN_SPEECH_MS = 400;     // أقل من كده = صوت عابر، مش كلام
  var MAX_TURN_MS = 12000;
  var THRESHOLD = 0.035;       // عتبة الصوت (RMS)

  function CallMode(options) {
    var api = options || {};
    var stream = null;
    var recorder = null;
    var chunks = [];
    var running = false;
    var spoke = false;
    var startedAt = 0;
    var lastVoiceAt = 0;
    var audioCtx = null;
    var analyser = null;
    var raf = 0;
    var epoch = 0;
    var pending = null;
    var speech = null;

    function status(text) {
      if (api.onStatus) api.onStatus(text);
    }

    function stopAll() {
      running = false;
      epoch += 1;
      if (pending) pending.abort();
      pending = null;
      if (speech && window.speechSynthesis) window.speechSynthesis.cancel();
      speech = null;
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
      if (recorder && recorder.state === "recording") {
        recorder.onstop = null;
        recorder.ondataavailable = null;
        recorder.stop();
      }
      recorder = null;
      if (stream) {
        stream.getTracks().forEach(function (track) { track.stop(); });
        stream = null;
      }
      if (audioCtx) {
        audioCtx.close().catch(function () {});
        audioCtx = null;
      }
      analyser = null;
      if (api.onEnd) api.onEnd();
    }

    function level() {
      if (!analyser) return 0;
      var data = new Uint8Array(analyser.fftSize);
      analyser.getByteTimeDomainData(data);
      var sum = 0;
      for (var i = 0; i < data.length; i += 1) {
        var value = (data[i] - 128) / 128;
        sum += value * value;
      }
      return Math.sqrt(sum / data.length);
    }

    function speak(text, turn) {
      if (!running || turn !== epoch) return;
      var engine = window.speechSynthesis;
      var arabic = engine && engine.getVoices().filter(function (voice) {
        return voice.localService && /^ar(?:-|$)/i.test(voice.lang);
      });
      var local = arabic && (arabic.find(function (voice) { return voice.lang === "ar-EG"; }) || arabic[0]);
      if (!text || !local) {
        status("الرد مكتوب. مفيش صوت عربي محلي متاح.");
        stopAll();
        return;
      }
      var utterance = new SpeechSynthesisUtterance(text);
      speech = utterance;
      utterance.voice = local;
      utterance.lang = local.lang;
      utterance.onend = function () {
        if (turn !== epoch || speech !== utterance) return;
        speech = null;
        startTurn();
      };
      utterance.onerror = function () {
        if (turn !== epoch || speech !== utterance) return;
        speech = null;
        status("الرد مكتوب، بس مقدرتش أشغّل الصوت.");
        stopAll();
      };
      engine.speak(utterance);
    }

    function sendTurn(blob, turn) {
      if (!running || turn !== epoch) return;
      status("بحوّل التسجيل…");
      var form = new FormData();
      var extension = /ogg/i.test(blob.type) ? "ogg" : /mp4/i.test(blob.type) ? "m4a" : "webm";
      form.append("file", blob, "turn." + extension);
      form.append("personal", "true");
      var controller = new AbortController();
      pending = controller;
      fetch("/api/voice/turn", { method: "POST", body: form, credentials: "same-origin", signal: controller.signal })
        .then(function (response) {
          if (!response.ok) throw new Error("voice_transcription");
          return response.json();
        })
        .then(function (body) {
          if (!running || turn !== epoch) return;
          if (api.onTurn) api.onTurn(body);
          if (body.reply) speak(body.reply, turn);
          else {
            status(body.note || "مفيش رد.");
            stopAll();
          }
        })
        .catch(function () {
          if (!running || turn !== epoch) return;
          status("مقدرتش أحوّل التسجيل. جرّب مكالمة جديدة أو اكتب.");
          stopAll();
        })
        .finally(function () { if (pending === controller) pending = null; });
    }

    function startTurn() {
      if (!running || !stream) return;
      var turn = epoch;
      chunks = [];
      spoke = false;
      startedAt = Date.now();
      lastVoiceAt = 0;
      recorder = new MediaRecorder(stream);
      recorder.ondataavailable = function (event) {
        if (event.data && event.data.size) chunks.push(event.data);
      };
      recorder.onstop = function () {
        if (!running || turn !== epoch) return;
        var mime = recorder.mimeType || (chunks[0] && chunks[0].type) || "audio/webm";
        var blob = new Blob(chunks, { type: mime });
        if (spoke && blob.size > 400 && Date.now() - startedAt >= MIN_SPEECH_MS) {
          sendTurn(blob, turn);
        } else {
          status("ماسمعتش كلام — المايك مفتوح.");
          startTurn();
        }
      };
      recorder.start();
      status("المايك مفتوح… اتكلم عادي.");
      watch();
    }

    function watch() {
      if (raf) cancelAnimationFrame(raf);
      var loop = function () {
        if (!running || !analyser) return;
        var value = level();
        if (value > THRESHOLD) {
          spoke = true;
          lastVoiceAt = Date.now();
        }
        var quiet = spoke && lastVoiceAt && (Date.now() - lastVoiceAt) > SILENCE_MS;
        if ((quiet || Date.now() - startedAt >= MAX_TURN_MS) && recorder && recorder.state === "recording") {
          recorder.stop();
          return;
        }
        raf = requestAnimationFrame(loop);
      };
      raf = requestAnimationFrame(loop);
    }

    return {
      start: function () {
        if (running) return;
        if (!navigator.mediaDevices || !window.MediaRecorder) {
          status("المتصفح ده مش بيدعم التسجيل.");
          return;
        }
        running = true;
        var turn = ++epoch;
        var controller = new AbortController();
        pending = controller;
        status("بشوف إذا كان تحويل الصوت متاح…");
        fetch("/api/voice/status", { credentials: "same-origin", cache: "no-store", signal: controller.signal })
        .then(function (response) {
          if (!response.ok) {
            if (running && turn === epoch) {
              status(response.status === 401 ? "سجّل دخولك عشان تبدأ المكالمة." : "مقدرتش أتأكد إن تحويل الصوت متاح.");
              stopAll();
            }
            return null;
          }
          return response.json();
        })
        .then(function (ready) {
          if (!running || turn !== epoch || !ready) return null;
          if (!ready.available) {
            status(ready.note || "تحويل الصوت مش متاح دلوقتي. اكتب وأنا أرد.");
            stopAll();
            return null;
          }
          status("بفتح المايك…");
          return navigator.mediaDevices.getUserMedia({ audio: true });
        })
        .then(function (got) {
          if (!got) return;
          if (!running || turn !== epoch) {
            got.getTracks().forEach(function (track) { track.stop(); });
            return;
          }
          stream = got;
          audioCtx = new (window.AudioContext || window.webkitAudioContext)();
          analyser = audioCtx.createAnalyser();
          analyser.fftSize = 1024;
          audioCtx.createMediaStreamSource(stream).connect(analyser);
          if (api.onStart) api.onStart();
          startTurn();
        }).catch(function () {
          if (!running || turn !== epoch) return;
          status("مقدرتش أبدأ المكالمة. اكتب أو جرّب تاني.");
          stopAll();
        }).finally(function () { if (pending === controller) pending = null; });
      },
      stop: stopAll,
      isRunning: function () { return running; }
    };
  }

  window.KemetCall = { create: CallMode };
})();
