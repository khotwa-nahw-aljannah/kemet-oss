/* واجهة كيميت: اللغة (عربي/إنجليزي) · الوضع الفاتح والغامق · درج السايدبار ·
   اقتراحات شاشة الترحيب.

   الترتيب: الملف ده بيحمّل قبل app.js. بيشتغل على النصوص الموجودة في
   index.html، وبيترجم أي نص جديد app.js بيضيفه بعد كده من نفس القاموس،
   فمفيش نصوص عربي بتفضل معلّقة في الواجهة الإنجليزية. */
(function () {
  "use strict";

  var LANG_KEY = "kemet.lang";
  var MODE_KEY = "kemet.mode";
  var DEFAULT_LANG = "ar";

  /* ------------------------------------------------------------------ اللغة */

  // عربي → إنجليزي. المفاتيح مطبّعة (مسافات متعددة = مسافة واحدة).
  var EN = {
    "متصل بالخادم": "Connected",
    "غير متصل": "Offline",
    "كليوباترا · مساعدك الشخصي": "Cleopatra · your assistant",
    "إغلاق القائمة": "Close menu",
    "القائمة": "Menu",
    "رجوع": "Back",
    "تحديث": "Refresh",
    "خروج": "Sign out",
    "محادثة جديدة": "New chat",
    "ابحث في المحادثات": "Search conversations",
    "جاري تحميل المحادثات...": "Loading conversations...",
    "لا توجد محادثات حتى الآن.": "No conversations yet.",
    "اليوم": "Today",
    "التذكيرات": "Reminders",
    "الإعدادات": "Settings",
    "تثبيت التطبيق": "Install app",
    "الوضع": "Theme",
    "أهلاً يا أحمد": "Welcome, Ahmed",
    "كيميت · KEMET": "KEMET",
    "إعراب جملة": "Parse a sentence",
    "الحال والتمييز": "Ḥāl vs. tamyīz",
    "خطة مراجعة": "Study plan",
    "تلخيص قواعد": "Summarise rules",
    "تسجيل الدخول": "Sign in",
    "إنشاء حساب": "Create account",
    "ادخل إلى حسابك في KEMET": "Sign in to your KEMET account",
    "أنشئ حسابك في KEMET": "Create your KEMET account",
    "البريد الإلكتروني": "Email",
    "الاسم": "Name",
    "كلمة المرور": "Password",
    "ليس لديك حساب؟ إنشاء حساب": "No account? Create one",
    "لديك حساب؟ تسجيل الدخول": "Already have an account? Sign in",
    "إنشاء الحساب": "Create account",
    "كلمة المرور ١٢ حرفًا على الأقل.": "Password must be at least 12 characters.",
    "المحادثات": "Conversations",
    "رسائلك واتصالاتك": "Your messages and calls",
    "مفتاح الذكاء الاصطناعي اللي بيكتب مسودات الردود.":
      "The AI key that writes reply drafts.",
    "جهات منتظرة تأكيدك": "Waiting for your confirmation",
    'دي أرقام أو شاتات بعتتلك ومحدش رد عليها. اضغط "ده أنا" لو تعرفها.':
      'Numbers or chats that messaged you with no reply. Tap "That\'s me" if you know them.',
    "المزوّد": "Provider",
    "رابط المزوّد (Base URL)": "Provider base URL",
    "الموديل": "Model",
    "مفتاح API:": "API key:",
    "محفوظ ✓": "Saved ✓",
    "تغيير": "Change",
    "مفتاح API": "API key",
    "حفظ": "Save",
    "جرّب المفتاح": "Test the key",
    "المزوّدون": "Providers",
    "القايمة دي من سجل المزوّدين في السيرفر نفسه: عشرة مزوّدين، مرتّبين. «شغال» = ده اللي الطلب بيروحله الأول دلوقتي.":
      "This list comes from the server's own provider registry: ten providers, in order. “Live” means it is where the request goes first right now.",
    "مجاني إزاي": "Free how",
    "مفتاح": "Key",
    "الحالة": "Status",
    "الأساسي": "Primary",
    "خلّيه الأساسي": "Make it primary",
    "تحذير خصوصية: الطبقة المجانية من ⁦Gemini⁩ بتستخدم المحادثات لتحسين منتجات جوجل، ومراجعين بشريين ممكن يقرأوها — فمينفعش نبعت عليها بيانات شخصية أو أسئلة طلبة حساسة.":
      "Privacy warning: Gemini's free tier uses conversations to improve Google products, and human reviewers may read them — so no personal data or sensitive student questions go there.",
    "اللي كيميت فاكره": "What KEMET remembers",
    "كل بند هنا كيميت فاكره عنك من كلامك. راجعه، وامسح أي بند مش صح.":
      "Each line is something KEMET remembers from what you said. Review it and delete anything wrong.",
    "دوّر في اللي فاكره": "Search what it remembers",
    "كلمة أو جملة": "A word or phrase",
    "تليجرام": "Telegram",
    "توكن البوت:": "Bot token:",
    "توكن البوت (من BotFather)": "Bot token (from BotFather)",
    "جرّب": "Test",
    "عنوان السيرفر العام (https://...)": "Public server URL (https://...)",
    "اربط تليجرام بالسيرفر": "Connect Telegram to the server",
    "واتساب": "WhatsApp",
    "جاري التحميل...": "Loading...",
    "تذكيرات الـ ٢٤ ساعة الجاية": "Reminders in the next 24 hours",
    "ردود مستنية موافقتك": "Replies waiting for your approval",
    "ملخص الصبح على تليجرام": "Morning summary on Telegram",
    "مقفول لحد ما تفتحه. بيتبعت مرة واحدة في اليوم، والشغّال لازم يكون شغال.":
      "Off until you turn it on. Sent once a day, and the worker has to be running.",
    "ابعتلي ملخص كل يوم": "Send me a summary every day",
    "يوصل لمين": "Send it to",
    "الساعة (بتوقيت القاهرة)": "Time (Cairo time)",
    "الشكل": "Appearance",
    "كل الثيمات متاحة. الافتراضي كليوباترا الملكي، والاختيار بيتحفظ لحسابك.":
      "All themes are available. Cleopatra Royal is the default, and your choice is saved to your account.",
    "اللغة": "Language",
    "لغة الواجهة. كيميت بيرد بلغة سؤالك مهما كانت لغة الواجهة.":
      "Interface language. KEMET replies in the language you ask in, whatever the interface language is.",
    "العربية": "Arabic",
    "الأسلوب": "Reply style",
    "إزاي كيميت يرد عليك. الافتراضي هو أسلوبه العادي.":
      "How KEMET answers you. The default is its normal style.",
    "تصدير كل المحادثات في ملف، واستيرادها تاني على أي جهاز.":
      "Export every conversation to a file, and import it again on any device.",
    "تصدير المحادثة": "Export conversations",
    "استيراد المحادثة": "Import conversations",
    "بتوقيت القاهرة. كل تذكير بيظهر كمسودة تستنى موافقتك.":
      "Cairo time. Every reminder appears as a draft waiting for your approval.",
    "المحادثة": "Conversation",
    "نص التذكير": "Reminder text",
    "الموعد (توقيت القاهرة)": "When (Cairo time)",
    "التكرار": "Repeat",
    "مرة واحدة": "Once",
    "كل يوم": "Every day",
    "كل أسبوع": "Every week",
    "كل فترة (بالدقايق)": "Every interval (minutes)",
    "كل كام دقيقة (٥ على الأقل)": "Every how many minutes (5 minimum)",
    "حفظ التذكير": "Save reminder",
    "إلغاء التعديل": "Cancel edit",
    "لا توجد تذكيرات.": "No reminders.",
    "اختر محادثة للبدء": "Pick a conversation to start",
    "إرفاق ملف": "Attach a file",
    "نغمة": "Ring",
    "إرسال قالب واتساب": "Send a WhatsApp template",
    "النغمة تُقرأ بصوت عالٍ وتتبعت كرسالة صوتية، وتتكرر لحد ما يرد عليك أو تخلص مراتها. الموافقة هنا واحدة لكل التكرارات.":
      "The ring is read out loud and sent as a voice note, repeating until you answer or it runs out of turns. One approval here covers every repeat.",
    "الرسالة": "Message",
    "كل كام دقيقة (٢ إلى ٦٠)": "Every how many minutes (2 to 60)",
    "أقصى عدد مرات (١ إلى ١٠)": "Maximum repeats (1 to 10)",
    "شغّل النغمة": "Start the ring",
    "اسم القالب": "Template name",
    "المتغيرات (افصل بفاصلة، اتركها فارغة إن لم توجد)":
      "Variables (comma separated, leave empty if none)",
    "إرسال القالب": "Send template",
    "↻ رد جديد": "↻ New reply",
    "تُرسل الرسائل عبر خادم KEMET.": "Messages are sent through the KEMET server.",
    "اكتب رسالتك...": "Write your message...",
    "إرسال": "Send",
    "تحدّث بدل الكتابة": "Speak instead of typing",
    "إعادة توليد الرد": "Regenerate the reply",
    "تصدير المحادثة Markdown": "Export conversation as Markdown",
    "إعراب جملة": "Parse a sentence",
    "مستني موافقتك": "Waiting for your approval",
    "موافقة": "Approve",
    "لا توجد رسائل صادرة في هذه المحادثة.": "No outgoing messages in this conversation.",
    "تطابق في العنوان": "Title match",
    "اسم المحادثة": "Conversation name",
    "ابدأ الكتابة، والرد هيجيلك هنا كمسودة للموافقة.":
      "Start typing — the reply lands here as a draft for approval.",
    "كيميت": "KEMET",
    "كليوباترا": "Cleopatra",
    "أنا كليوباترا، شخصية كيميت. اسألني في النحو أو الكيمياء أو الفقه، أو اطلب خطة مراجعة — وبجيب مع كل رد المصدر اللي جبته منه.":
      "I'm Cleopatra, KEMET's persona. Ask me about Arabic grammar, chemistry or fiqh, or ask for a revision plan — every reply comes with the source I used.",
    "المحادثة المشتركة": "Shared conversation",
    "النهاردة": "Today",
    "أمس": "Yesterday",
    "آخر ٧ أيام": "Last 7 days",
    "أقدم": "Older",
    "محادثة فاضية": "Empty conversation",
    "تيليجرام + واتساب + التطبيق": "Telegram + WhatsApp + app",
    "لا توجد رسائل صادرة في هذه المحادثة.": "No outgoing messages in this conversation.",
    "مفيش محادثة فيها «": "No conversation contains «",
    "تطابق في العنوان": "Title match",
    "رسالة فيها الكلمة": "messages contain the word",
    "تم": "Done"
  };

  var TO_EN = {};
  var TO_AR = {};
  Object.keys(EN).forEach(function (ar) {
    TO_EN[norm(ar)] = EN[ar];
  });

  function norm(text) {
    return String(text == null ? "" : text).replace(/\s+/g, " ").trim();
  }

  // خريطة عكسية: إنجليزي → عربي، عشان الرجوع للعربي يشتغل على نفس النصوص.
  Object.keys(EN).forEach(function (ar) {
    var en = norm(EN[ar]);
    if (en && !TO_AR[en]) TO_AR[en] = ar;
  });

  var ATTRS = ["placeholder", "aria-label", "title", "alt"];
  var SKIP = { SCRIPT: 1, STYLE: 1, CODE: 1, PRE: 1, TEXTAREA: 1 };

  function mapFor(lang) {
    return lang === "en" ? TO_EN : TO_AR;
  }

  function translateNode(node, map) {
    var parent = node.parentNode;
    if (!parent || SKIP[parent.nodeName]) return;
    var raw = node.nodeValue;
    var trimmed = norm(raw);
    if (!trimmed) return;
    var hit = map[trimmed];
    if (!hit) return;
    var lead = /^\s/.test(raw) ? " " : "";
    var trail = /\s$/.test(raw) ? " " : "";
    node.nodeValue = lead + hit + trail;
  }

  function translateTree(root, lang) {
    var map = mapFor(lang);
    if (!map) return;
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var node = walker.nextNode();
    while (node) {
      translateNode(node, map);
      node = walker.nextNode();
    }
    var elements = root.querySelectorAll ? root.querySelectorAll("*") : [];
    for (var i = 0; i < elements.length; i++) {
      var el = elements[i];
      for (var a = 0; a < ATTRS.length; a++) {
        var name = ATTRS[a];
        var value = el.getAttribute(name);
        if (!value) continue;
        var hit = map[norm(value)];
        if (hit) el.setAttribute(name, hit);
      }
    }
  }

  var currentLang = DEFAULT_LANG;
  var observer = null;

  function applyLang(lang, persist) {
    currentLang = lang === "en" ? "en" : "ar";
    document.documentElement.setAttribute("lang", currentLang);
    document.documentElement.setAttribute("dir", currentLang === "en" ? "ltr" : "rtl");
    if (persist) {
      try {
        localStorage.setItem(LANG_KEY, currentLang);
      } catch (error) {
        /* التخزين مقفول: اللغة بتفضل للجلسة دي بس. */
      }
    }
    translateTree(document.body, currentLang);
    document.querySelectorAll("[data-prompt-en]").forEach(function (chip) {
      var ar = chip.getAttribute("data-prompt");
      var en = chip.getAttribute("data-prompt-en");
      if (currentLang === "en" && en) {
        chip.setAttribute("data-prompt", en);
        chip.setAttribute("data-prompt-ar", ar);
      } else {
        var back = chip.getAttribute("data-prompt-ar");
        if (back) chip.setAttribute("data-prompt", back);
      }
    });
    renderLanguageButtons();
    var label = document.querySelector("#langToggle .chip-label");
    if (label) label.textContent = currentLang === "en" ? "عربي" : "English";
    var result = document.getElementById("languageResult");
    if (result) {
      result.textContent = currentLang === "en"
        ? "Interface language: English."
        : "لغة الواجهة: العربية.";
    }
  }

  function watchDom() {
    if (observer || !window.MutationObserver) return;
    var queued = false;
    observer = new MutationObserver(function (records) {
      if (currentLang !== "en") return;
      if (queued) return;
      queued = true;
      window.requestAnimationFrame(function () {
        queued = false;
        records.forEach(function (record) {
          if (record.type === "characterData") {
            translateNode(record.target, TO_EN);
          } else {
            record.addedNodes.forEach(function (node) {
              if (node.nodeType === 3) translateNode(node, TO_EN);
              else if (node.nodeType === 1) translateTree(node, currentLang);
            });
          }
        });
      });
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
    });
  }

  function renderLanguageButtons() {
    var box = document.getElementById("languageOptions");
    if (!box) return;
    var options = [
      { key: "ar", label: currentLang === "en" ? "Arabic" : "العربية" },
      { key: "en", label: "English" },
    ];
    box.textContent = "";
    options.forEach(function (option) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "style-option" + (option.key === currentLang ? " is-active" : "");
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", option.key === currentLang ? "true" : "false");
      button.textContent = option.label;
      button.addEventListener("click", function () {
        applyLang(option.key, true);
      });
      box.appendChild(button);
    });
  }

  /* ------------------------------------------------------- الوضع والثيمات */

  var themesPromise = null;

  function loadThemes() {
    if (themesPromise) return themesPromise;
    themesPromise = fetch("/api/appearance", { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) throw new Error("no session");
        return response.json();
      })
      .catch(function () {
        return fetch("/themes.fixture.json", { cache: "no-store" })
          .then(function (response) { return response.json(); })
          .catch(function () { return { themes: [] }; });
      });
    return themesPromise;
  }

  function currentThemeKey() {
    var key = document.documentElement.getAttribute("data-theme");
    return key || "cleopatra_royal-dark";
  }

  function toggleMode() {
    var lib = window.KemetTheme;
    if (!lib) return;
    loadThemes().then(function (data) {
      var parsed = lib.parseKey(currentThemeKey()) || { palette: "cleopatra_royal", mode: "dark" };
      var mode = parsed.mode === "light" ? "dark" : "light";
      var theme = lib.find(data.themes || [], parsed.palette, mode);
      if (!theme) theme = lib.pick(data.themes || [], null, { palette: parsed.palette, mode: mode });
      if (!theme) return;
      lib.apply(document, theme);
      try {
        localStorage.setItem("kemet.theme", JSON.stringify({ palette: theme.palette, mode: theme.mode }));
      } catch (error) {
        /* بدون تخزين: الوضع بيتغير للجلسة بس. */
      }
      var chip = document.querySelector("#themeToggle .chip-icon");
      if (chip) chip.textContent = theme.mode === "light" ? "☀" : "◐";
      fetch("/api/appearance", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ palette: theme.palette, mode: theme.mode }),
      }).catch(function () { /* الحفظ على الحساب رفاهية */ });
    });
  }

  /* ----------------------------------------------------------- درج الموبايل */

  function sidebar() {
    return document.getElementById("conversationPanel");
  }

  function scrim() {
    return document.getElementById("drawerScrim");
  }

  var drawerRestoresHidden = false;

  function openDrawer() {
    var panel = sidebar();
    if (!panel) return;
    // app.js بيخفي السايدبار لما محادثة تتفتح. الدرج بيرجّعه يبان فوق
    // المحادثة، ولما يتقفل بيرجّعه مخفي زي ما كان.
    drawerRestoresHidden = panel.classList.contains("hidden");
    panel.classList.remove("hidden");
    document.body.classList.add("drawer-open");
    var cover = scrim();
    if (cover) cover.hidden = false;
    var close = document.getElementById("sidebarClose");
    if (close) close.focus({ preventScroll: true });
  }

  function closeDrawer() {
    document.body.classList.remove("drawer-open");
    var cover = scrim();
    if (cover) cover.hidden = true;
    var panel = sidebar();
    if (panel && drawerRestoresHidden) panel.classList.add("hidden");
    drawerRestoresHidden = false;
  }

  function drawerOpen() {
    return document.body.classList.contains("drawer-open");
  }

  /* -------------------------------------------------------- اقتراحات الترحيب */

  function fillComposer(text) {
    var box = document.getElementById("messageInput");
    if (!box) return false;
    box.value = text;
    box.focus({ preventScroll: true });
    try {
      box.setSelectionRange(text.length, text.length);
    } catch (error) {
      /* بعض المتصفحات بترفض setSelectionRange على textarea مقفول */
    }
    return true;
  }

  function usePrompt(text) {
    closeDrawer();
    var panel = document.getElementById("chatPanel");
    if (panel && !panel.classList.contains("hidden") && fillComposer(text)) return;
    var button = document.getElementById("newChatButton");
    if (!button) return;
    button.click();
    var tries = 0;
    (function wait() {
      var chat = document.getElementById("chatPanel");
      if (chat && !chat.classList.contains("hidden") && fillComposer(text)) return;
      if (++tries > 80) return;
      window.setTimeout(wait, 100);
    })();
  }

  /* ------------------------------------------------------------------ ربط */

  function boot() {
    var savedLang = null;
    try {
      savedLang = localStorage.getItem(LANG_KEY);
    } catch (error) {
      savedLang = null;
    }
    applyLang(savedLang === "en" ? "en" : "ar", false);
    watchDom();

    var menu = document.getElementById("menuButton");
    if (menu) menu.addEventListener("click", openDrawer);
    var close = document.getElementById("sidebarClose");
    if (close) close.addEventListener("click", closeDrawer);
    var cover = scrim();
    if (cover) cover.addEventListener("click", closeDrawer);
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && drawerOpen()) closeDrawer();
    });
    window.addEventListener("resize", function () {
      if (window.innerWidth >= 900 && drawerOpen()) closeDrawer();
    });

    var themeToggle = document.getElementById("themeToggle");
    if (themeToggle) themeToggle.addEventListener("click", toggleMode);
    var langToggle = document.getElementById("langToggle");
    if (langToggle) {
      langToggle.addEventListener("click", function () {
        applyLang(currentLang === "en" ? "ar" : "en", true);
      });
    }

    var chips = document.getElementById("welcomeChips");
    if (chips) {
      chips.addEventListener("click", function (event) {
        var chip = event.target.closest("[data-prompt]");
        if (!chip) return;
        usePrompt(chip.getAttribute("data-prompt") || "");
      });
    }

    renderLanguageButtons();
    // الشكل بيتطبّق من app.js؛ بعد ما يخلص بنحدّث أيقونة زرار الوضع.
    window.setTimeout(function () {
      var key = currentThemeKey();
      var chip = document.querySelector("#themeToggle .chip-icon");
      if (chip && /-light$/.test(key)) chip.textContent = "☀";
    }, 600);
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", boot, { once: true });
    } else {
      boot();
    }
  }

  window.KemetUi = {
    applyLang: applyLang,
    currentLang: function () { return currentLang; },
    toggleMode: toggleMode,
    openDrawer: openDrawer,
    closeDrawer: closeDrawer,
    translateTree: translateTree,
    dictionary: EN,
  };
})();
