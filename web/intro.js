"use strict";

// شاشة الإنترو: فيديو ثانيتين بيتعرض مرة واحدة في أول فتح للتطبيق.
//
// القواعد:
// - الفيديو هو المشهد المعتمد من Google Flow، مقصوص على ١٫٨٣ ثانية —
//   طلب أحمد: «الإنترو ثانيتين بس مش أكتر».
// - صورة البوستر تظهر فورًا، والفيديو ميتحمّلش غير لو الإنترو هيتعرض فعلًا.
// - سقف زمني صارم: الشاشة بتقفل عند ٢ ثانية مهما حصل، حتى لو الفيديو اتأخر.
// - لو الفيديو مشتغلش في ١٫٢ ثانية، بنقفل الإنترو ونكمّل عادي (مفيش تعليق).
// - زرار «تخطّي» ظاهر من أول لحظة.
// - مفيش صوت بيوقف التطبيق: لو المتصفح رفض التشغيل بالصوت، بنشغّل من غير صوت.
// - بيتسجّل إنه اتشاف بمجرد ما يبدأ، فمش بيتكرر في كل فتح.

const INTRO_KEY = "kemet-intro-seen-v1";
const INTRO_VIDEO = "/media/intro.mp4";
const INTRO_POSTER = "/media/intro-poster.jpg";
const START_TIMEOUT_MS = 1200;
const HARD_LIMIT_MS = 1850;

function shouldShowIntro(options = {}) {
  const { search = "", storage = null, reducedMotion = false } = options;
  const params = new URLSearchParams(search);
  if (params.get("intro") === "1") return true;
  if (params.get("intro") === "0") return false;
  if (reducedMotion) return false;
  if (!storage) return false;
  try {
    return storage.getItem(INTRO_KEY) !== "1";
  } catch (error) {
    return false;
  }
}

function markIntroSeen(storage) {
  if (!storage) return false;
  try {
    storage.setItem(INTRO_KEY, "1");
    return true;
  } catch (error) {
    return false;
  }
}

function resetIntroSeen(storage) {
  try {
    storage.removeItem(INTRO_KEY);
    return true;
  } catch (error) {
    return false;
  }
}

function buildOverlay(doc, onSkip) {
  const overlay = doc.createElement("div");
  overlay.className = "intro-overlay";
  overlay.id = "introOverlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-label", "مقدمة كيميت");
  overlay.setAttribute("aria-modal", "true");

  const video = doc.createElement("video");
  video.className = "intro-video";
  video.playsInline = true;
  video.setAttribute("playsinline", "");
  video.setAttribute("webkit-playsinline", "");
  video.preload = "none";
  video.poster = INTRO_POSTER;
  video.src = INTRO_VIDEO;
  video.setAttribute("aria-hidden", "true");

  const skip = doc.createElement("button");
  skip.type = "button";
  skip.className = "intro-skip";
  skip.textContent = "تخطّي";
  skip.setAttribute("aria-label", "تخطّي المقدمة");
  skip.addEventListener("click", (event) => {
    event.preventDefault();
    onSkip("skip");
  });

  overlay.appendChild(video);
  overlay.appendChild(skip);
  return { overlay, video, skip };
}

function mountIntro(doc, win, options = {}) {
  const storage = options.storage || win.localStorage;
  const timeoutMs = options.startTimeoutMs ?? START_TIMEOUT_MS;
  const hardLimitMs = options.hardLimitMs ?? HARD_LIMIT_MS;

  if (
    !shouldShowIntro({
      search: win.location ? win.location.search : "",
      storage,
      reducedMotion: Boolean(
        win.matchMedia && win.matchMedia("(prefers-reduced-motion: reduce)").matches
      ),
    })
  ) {
    return null;
  }

  let closed = false;
  let startTimer = null;
  let hardTimer = null;
  let parts = null;

  function cleanup(reason) {
    if (closed) return;
    closed = true;
    if (startTimer) win.clearTimeout(startTimer);
    if (hardTimer) win.clearTimeout(hardTimer);
    if (parts && parts.video) {
      try {
        parts.video.pause();
      } catch (error) {
        /* الفيديو ممكن يكون اتشال من الشاشة خلاص */
      }
      parts.video.removeAttribute("src");
      try {
        parts.video.load();
      } catch (error) {
        /* مش مشكلة لو المتصفح مش عايز يعيد التحميل */
      }
    }
    const overlay = parts && parts.overlay;
    if (overlay) {
      overlay.classList.add("intro-closing");
      const remove = () => overlay.remove();
      win.setTimeout(remove, 220);
      if (overlay.remove && options.instantClose) remove();
    }
    if (typeof options.onClose === "function") options.onClose(reason);
  }

  parts = buildOverlay(doc, cleanup);
  doc.body.appendChild(parts.overlay);
  markIntroSeen(storage);

  startTimer = win.setTimeout(() => cleanup("timeout"), timeoutMs);
  hardTimer = win.setTimeout(() => cleanup("hard-limit"), hardLimitMs);

  const reveal = () => parts.overlay.classList.add("intro-playing");
  parts.video.addEventListener("loadeddata", reveal);
  parts.video.addEventListener("canplay", reveal);
  parts.video.addEventListener("playing", () => {
    reveal();
    if (startTimer) win.clearTimeout(startTimer);
    startTimer = null;
    parts.overlay.classList.add("intro-playing");
  });
  parts.video.addEventListener("ended", () => cleanup("ended"));
  parts.video.addEventListener("error", () => cleanup("error"));

  const play = parts.video.play();
  if (play && typeof play.catch === "function") {
    play.catch(() => {
      // المتصفح رفض الصوت التلقائي: بنشغّل من غير صوت بدل ما نعلّق المستخدم.
      parts.video.muted = true;
      const mutedPlay = parts.video.play();
      if (mutedPlay && typeof mutedPlay.catch === "function") {
        mutedPlay.catch(() => cleanup("blocked"));
      }
    });
  }

  return {
    close: cleanup,
    overlay: parts.overlay,
    video: parts.video,
  };
}

function autoMount() {
  if (typeof document === "undefined" || typeof window === "undefined") return;
  const start = () => {
    try {
      mountIntro(document, window);
    } catch (error) {
      // الإنترو رفاهية: أي خطأ فيه مايوقفش التطبيق.
      const overlay = document.getElementById("introOverlay");
      if (overlay) overlay.remove();
    }
  };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  } else {
    start();
  }
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    INTRO_KEY,
    INTRO_VIDEO,
    INTRO_POSTER,
    START_TIMEOUT_MS,
    HARD_LIMIT_MS,
    shouldShowIntro,
    markIntroSeen,
    resetIntroSeen,
    mountIntro,
  };
}

autoMount();
