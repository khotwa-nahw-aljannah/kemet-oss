/* شاشة «اسأل كيميت»: شات متدفّق حقيقي على /api/chat/stream.
   الرد بينزل وهو بيتكتب، وفيه زرار وقف بيختفي أول ما الـstream يقفل. */
(function () {
  "use strict";

  var thread = document.getElementById("thread");
  var input = document.getElementById("input");
  var sendButton = document.getElementById("send");
  var stopButton = document.getElementById("stop");
  var hint = document.getElementById("hint");
  var controller = null;
  var tier = "standard";

  // درجة الرد: اختيار لكل طلب، والافتراضي «عادي».
  var tierRow = document.getElementById("tierRow");
  if (tierRow) {
    tierRow.addEventListener("click", function (event) {
      var chip = event.target.closest(".tier-chip");
      if (!chip) return;
      tier = chip.getAttribute("data-tier") || "standard";
      Array.prototype.forEach.call(tierRow.querySelectorAll(".tier-chip"), function (item) {
        item.classList.toggle("is-active", item === chip);
      });
    });
  }

  function escapeHtml(text) {
    return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  // markdown خفيف: كود، عريض، لينكات. كفاية على اللي الأدوات بترجّعه.
  function render(text) {
    var safe = escapeHtml(text);
    safe = safe.replace(/`([^`]+)`/g, "<code>$1</code>");
    safe = safe.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    safe = safe.replace(/(https?:\/\/[^\s<]+)/g,
      '<a href="$1" target="_blank" rel="noopener">$1</a>');
    return safe;
  }

  function bubble(kind, text) {
    var node = document.createElement("div");
    node.className = "msg " + kind;
    node.textContent = text || "";
    thread.appendChild(node);
    return node;
  }

  function scrollToEnd() {
    window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
  }

  function setBusy(busy) {
    sendButton.disabled = busy;
    input.disabled = false;
    // زرار الوقف بيظهر بس وقت ما فيه stream مفتوح
    stopButton.classList.toggle("on", busy);
    if (!busy) controller = null;
  }

  // صورة مرفقة: بتترفع الأول، وبعدها الـid بيتبعت مع الرسالة عشان الموديل
  // يشوفها هي نفسها (مش بس نص مستخرج منها).
  var photoInput = document.getElementById("photo");
  var photoBtn = document.getElementById("photoBtn");
  var photoNote = document.getElementById("photoNote");
  var photoId = "";
  if (photoBtn && photoInput) {
    photoBtn.hidden = false;
    photoBtn.addEventListener("click", function () { photoInput.click(); });
    photoInput.addEventListener("change", function () {
      var file = photoInput.files && photoInput.files[0];
      if (!file) return;
      photoNote.textContent = "بترفع الصورة…";
      var form = new FormData();
      form.append("kind", "image");
      form.append("file", file);
      fetch("/api/media", { method: "POST", body: form, credentials: "same-origin" })
        .then(function (response) {
          if (!response.ok) throw new Error("upload");
          return response.json();
        })
        .then(function (body) {
          photoId = body.id || "";
          photoNote.textContent = photoId ? "صورة جاهزة: " + (file.name || "صورة") : "الرفع مارجعش معرّف.";
        })
        .catch(function () { photoNote.textContent = "الرفع فشل — جرّب صورة تانية."; });
    });
  }

  // تسجيل صوت ورفعه للسيرفر: التحويل بيحصل عندنا، وبوابة الخصوصية على السيرفر
  // هي اللي بتقرر. لو التحويل السحابي مقفول، السيرفر بيرجع السبب وبنكتبه.
  var recBtn = document.getElementById("recBtn");
  var voiceNote = document.getElementById("voiceNote");
  var recorder = null;
  var recChunks = [];
  if (recBtn && window.MediaRecorder && navigator.mediaDevices) {
    recBtn.hidden = false;
    recBtn.addEventListener("click", function () {
      if (recorder && recorder.state === "recording") { recorder.stop(); return; }
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
        recChunks = [];
        recorder = new MediaRecorder(stream);
        recorder.ondataavailable = function (event) {
          if (event.data && event.data.size) recChunks.push(event.data);
        };
        recorder.onstop = function () {
          stream.getTracks().forEach(function (track) { track.stop(); });
          recBtn.classList.remove("on");
          var blob = new Blob(recChunks, { type: recorder.mimeType || "audio/webm" });
          voiceNote.textContent = "بترفع التسجيل…";
          var form = new FormData();
          form.append("kind", "voice");
          form.append("file", blob, "recording.webm");
          fetch("/api/media", { method: "POST", body: form, credentials: "same-origin" })
            .then(function (response) {
              if (!response.ok) throw new Error("upload");
              return response.json();
            })
            .then(function (body) {
              voiceNote.textContent = "بحوّل التسجيل…";
              return fetch("/api/transcribe", {
                method: "POST",
                credentials: "same-origin",
                headers: { "content-type": "application/json" },
                body: JSON.stringify({ media_id: body.id, personal: true })
              });
            })
            .then(function (response) { return response.json(); })
            .then(function (body) {
              if (body.text) {
                input.value = (input.value + " " + body.text).trim();
              }
              voiceNote.textContent = body.note || "";
            })
            .catch(function () { voiceNote.textContent = "التسجيل أو الرفع فشل."; });
        };
        recorder.start();
        recBtn.classList.add("on");
        voiceNote.textContent = "بسجّل… دوس تاني عشان توقف.";
      }).catch(function () { voiceNote.textContent = "الميكروفون مش متاح."; });
    });
  }

  // وضع المكالمة: زرار واحد، والمايك بيفضل مفتوح والدور بيتقطع لوحده.
  var callBtn = document.getElementById("callBtn");
  var callNote = document.getElementById("callNote");
  var call = null;
  if (callBtn && window.KemetCall && window.MediaRecorder) {
    callBtn.hidden = false;
    call = window.KemetCall.create({
      onStatus: function (text) { callNote.textContent = text; },
      onStart: function () { callBtn.classList.add("on"); callBtn.textContent = "⏹ اقفل المكالمة"; },
      onEnd: function () { callBtn.classList.remove("on"); callBtn.textContent = "📞 مكالمة مع كيميت"; },
      onTurn: function (body) {
        if (body.transcript) bubble("user", body.transcript);
        if (body.reply) bubble("bot", body.reply);
        scrollToEnd();
      }
    });
    callBtn.addEventListener("click", function () {
      if (call.isRunning()) { call.stop(); callNote.textContent = "المكالمة قفلت."; }
      else { callNote.textContent = "بفتح المايك…"; call.start(); }
    });
  }

  var micBtn = document.getElementById("mic");
  if (micBtn && window.KemetVoice && KemetVoice.canListen()) {
    micBtn.hidden = false;
    micBtn.addEventListener("click", function () {
      micBtn.classList.add("on");
      KemetVoice.listen(function (t) { input.value = (input.value + " " + t).trim(); },
        function () { micBtn.classList.remove("on"); });
    });
  }

  var recentAsks = [];

  // آخر ٣ رسايل من المستخدم بتروح مع الطلب، عشان «آخر كلمة» يعرف إن ده تكرار.
  function sentBody(text) {
    var body = { message: text, tier: tier, history: recentAsks.slice(-3) };
    if (photoId) body.media_ids = [photoId];
    recentAsks.push(text);
    if (recentAsks.length > 6) recentAsks = recentAsks.slice(-6);
    return body;
  }

  async function send(text) {
    bubble("user", text);
    var reply = bubble("bot", "");
    reply.classList.add("streaming");
    controller = new AbortController();
    setBusy(true);
    hint.textContent = "";
    var result = { ok: false, text: "" };
    try {
      result = await window.KemetChatStream.send("/api/chat/stream", {
        body: sentBody(text),
        signal: controller.signal,
        onAttachmentNote: function (note) { hint.textContent = note; },
        onDelta: function (delta, all) {
          reply.innerHTML = render(all);
          scrollToEnd();
        },
        // تصحيح بعد الستريم: بنعلّم الرقم اللي مالوش مصدر بشطب، وبنكتب
        // سطر صغير تحته. الرد اللي في التاريخ هو النسخة المصححة.
        // سطر المصدر تحت الرد: بالكلام، من غير لينك.
        onSource: function (source, all) {
          if (!source || !source.text) return;
          var line = document.createElement("div");
          line.className = "source-line" +
            (source.certainty === "unsourced" ? " is-unsourced" : "");
          line.textContent = source.text;
          reply.appendChild(line);
          scrollToEnd();
        },
        onCorrection: function (correction, all) {
          if (!correction || !correction.struck || !correction.struck.length) return;
          // الشطب بيتحط بعد الـrender: لو حطيناه قبل، الـescape بيحوّله نص ظاهر.
          var html = render(all);
          correction.struck.forEach(function (figure) {
            var safe = escapeHtml(String(figure));
            if (!safe) return;
            html = html.split(safe).join("<s>" + safe + "</s>");
          });
          reply.innerHTML = html;
          if (correction.note) {
            var note = document.createElement("div");
            note.className = "correction-note";
            note.textContent = correction.note;
            reply.appendChild(note);
          }
          scrollToEnd();
        }
      });
      if (!result.text) reply.textContent = result.ok ? "مفيش رد." : "مش قادر أوصل للسيرفر.";
      if (result.stopped) hint.textContent = "وقفت الرد.";
    } catch (error) {
      reply.textContent = error && error.name === "AbortError" ? "وقفت الرد." : "حصلت مشكلة في الاتصال.";
    } finally {
      // مهما حصل: المؤشر بيقف والزرار بيختفي
      reply.classList.remove("streaming");
      if (window.KemetVoice && KemetVoice.canSpeak() && result.text) {
        var ear = document.createElement("button");
        ear.type = "button"; ear.className = "listen-btn";
        ear.setAttribute("aria-label", "اسمع الرد بصوت عالي");
        ear.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg><span>اسمع الرد</span>';
        ear.addEventListener("click", function () {
          var ok = KemetVoice.speak(result.text, window, function () { ear.classList.remove("on"); });
          if (ok) ear.classList.add("on"); else ear.classList.remove("on");
        });
        var tools = document.createElement("div");
        tools.className = "reply-tools";
        tools.appendChild(ear);
        reply.parentNode.insertBefore(tools, reply.nextSibling);
      }
      setBusy(false);
      scrollToEnd();
      // إشارة إن الرد خلص — الاختبارات والفحص الآلي بيستنوها بدل ما يعملوا polling
      document.dispatchEvent(new CustomEvent("kemet:reply-done", {
        detail: { text: result.text || "", stopped: !!result.stopped, ok: !!result.ok }
      }));
    }
  }

  document.getElementById("composer").addEventListener("submit", function (event) {
    event.preventDefault();
    if (sendButton.disabled) return;
    var text = input.value.trim();
    if (!text) return;
    input.value = "";          // مربع الكتابة بيتفضّى فورًا زي أي شات
    input.style.height = "auto";
    send(text);
  });

  input.addEventListener("input", function () {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 120) + "px";
  });

  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      document.getElementById("composer").requestSubmit();
    }
  });

  stopButton.addEventListener("click", function () {
    if (controller) controller.abort();
  });

  // الثيم الحالي من نفس مصدر التطبيق
  fetch("/api/appearance", { credentials: "same-origin" })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (appearance) {
      if (appearance && window.KemetTheme) {
        window.KemetTheme.apply(document,
          window.KemetTheme.pick(appearance.themes, appearance.current, appearance.default));
      }
    })
    .catch(function () {});
})();
