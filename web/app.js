"use strict";

const API = "/api";
const $ = (id) => document.getElementById(id);

const state = {
  conversations: [],
  localConversations: null,
  current: null,
  appAttachment: null,
  busy: false,
  installPrompt: null,
  authMode: "login",
};

const PROVIDER_NAMES = {
  telegram: "تيليجرام",
  whatsapp: "واتساب",
  app: "التطبيق",
};

function providerLabel(provider) {
  return PROVIDER_NAMES[provider] || provider || "";
}

// A unified conversation carries every channel the person can be reached
// on; a per-channel conversation carries one.
function channelLabel(conversation) {
  const channels = (conversation && conversation.channels) || [];
  if (!channels.length) return providerLabel(conversation?.provider);
  return channels.map((item) => providerLabel(item.provider)).join(" + ");
}

function showNotice(message) {
  const node = $("notice");
  node.textContent = message;
  node.classList.remove("hidden");
  window.clearTimeout(showNotice.timer);
  showNotice.timer = window.setTimeout(
    () => node.classList.add("hidden"),
    3500
  );
}

function errorMessage(data, fallback) {
  // The API answers with {detail: {error: {code, message}}}, while the auth
  // routes answer with a plain {detail: "..."} string. Read both, so a real
  // reason reaches the screen instead of a bare status code.
  const detail = data && data.detail;

  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }

  if (detail && detail.error && detail.error.message) {
    return detail.error.message;
  }

  if (data && data.error && data.error.message) {
    return data.error.message;
  }

  return fallback;
}

async function request(path, options = {}) {
  // A FormData body must set its own multipart boundary, so only JSON
  // requests get the JSON content type.
  const isForm = typeof FormData !== "undefined" && options.body instanceof FormData;
  const response = await fetch(path, {
    credentials: "same-origin",
    ...options,
    headers: {
      ...(isForm ? {} : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    },
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : {};

  if (!response.ok) {
    const error = new Error(
      errorMessage(data, `تعذر تنفيذ الطلب (${response.status})`)
    );
    error.status = response.status;
    throw error;
  }

  return data;
}

function api(path, options) {
  return request(`${API}${path}`, options);
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)kemet_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

function setConnection(online) {
  $("connectionState").textContent = online
    ? "متصل بالخادم"
    : "غير متصل";
  $("connectionState").classList.toggle("offline", !online);
}

function statusPresentation(message) {
  const outcome = message.delivery_outcome;
  const status = message.status;

  if (outcome === "read" || status === "read") {
    return { symbol: "✓✓", className: "read", label: "مقروءة" };
  }

  if (outcome === "delivered" || status === "delivered") {
    return { symbol: "✓✓", className: "delivered", label: "تم التسليم" };
  }

  if (outcome === "failed" || outcome === "rejected" || status === "failed") {
    return { symbol: "!", className: "failed", label: "فشل الإرسال" };
  }

  if (status === "cancelled") {
    return { symbol: "⊘", className: "failed", label: "أُلغيت" };
  }

  if (outcome === "uncertain" || status === "uncertain") {
    return { symbol: "…", className: "uncertain", label: "قيد التحقق" };
  }

  if (status === "manual_review") {
    return { symbol: "!", className: "uncertain", label: "مراجعة مطلوبة" };
  }

  if (
    outcome === "sent" ||
    outcome === "confirmed" ||
    status === "sent" ||
    status === "terminal_sent"
  ) {
    return { symbol: "✓", className: "sent", label: "تم الإرسال" };
  }

  return { symbol: "◷", className: "pending", label: "قيد الإرسال" };
}

function localStore() {
  if (!window.KemetConversations) return null;
  if (!state.localConversations) {
    const today = new Date().toISOString();
    state.localConversations = KemetConversations.load(window.localStorage, today);
  }
  return state.localConversations;
}

function saveLocal() {
  const store = localStore();
  if (store) KemetConversations.save(window.localStorage, store);
}

function renderGroupedConversations(container, store, query) {
  const rows = query ? KemetConversations.search(store, query) : null;
  if (rows) {
    if (!rows.length) {
      container.innerHTML = '<div class="empty-state">مفيش محادثة فيها «' +
        query.replace(/[<>&]/g, "") + '».</div>';
      return true;
    }
    for (const hit of rows) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "conversation-item";
      const strong = document.createElement("strong");
      strong.textContent = hit.title;
      const preview = document.createElement("span");
      preview.className = "conversation-preview";
      preview.textContent = hit.in_title ? "تطابق في العنوان" : hit.matches + " رسالة فيها الكلمة";
      button.append(strong, preview);
      button.addEventListener("click", () => {
        store.current = hit.id;
        saveLocal();
        renderConversations();
      });
      container.append(button);
    }
    return true;
  }

  for (const group of KemetConversations.sidebar(store)) {
    const heading = document.createElement("div");
    heading.className = "conversation-group-title";
    heading.textContent = group.group;
    container.append(heading);

    for (const row of group.items) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "conversation-item" + (row.active ? " active" : "") +
        (row.shared ? " shared-thread" : "");

      const content = document.createElement("span");
      content.className = "conversation-content";
      const title = document.createElement("strong");
      title.textContent = row.title;
      const preview = document.createElement("span");
      preview.className = "conversation-preview";
      preview.textContent = row.last || (row.shared ? "تيليجرام + واتساب + التطبيق" : "محادثة فاضية");
      content.append(title, preview);

      const meta = document.createElement("span");
      meta.className = "conversation-meta";
      meta.textContent = row.time;

      button.append(content, meta);

      if (!row.shared) {
        const actions = document.createElement("span");
        actions.className = "conversation-actions";
        const renameBtn = document.createElement("button");
        renameBtn.type = "button";
        renameBtn.title = "تعديل الاسم";
        renameBtn.textContent = "✎";
        renameBtn.addEventListener("click", (event) => {
          event.stopPropagation();
          const next = window.prompt("اسم المحادثة", row.title);
          if (next === null) return;
          const out = KemetConversations.rename(store, row.id, next);
          if (!out.ok) window.alert(out.verdict);
          saveLocal();
          renderConversations();
        });
        const deleteBtn = document.createElement("button");
        deleteBtn.type = "button";
        deleteBtn.title = "مسح المحادثة";
        deleteBtn.textContent = "🗑";
        deleteBtn.addEventListener("click", (event) => {
          event.stopPropagation();
          if (!window.confirm("تمسح «" + row.title + "»؟")) return;
          KemetConversations.remove(store, row.id);
          saveLocal();
          renderConversations();
        });
        actions.append(renameBtn, deleteBtn);
        button.append(actions);
      }

      button.addEventListener("click", () => {
        store.current = row.id;
        saveLocal();
        renderConversations();
      });
      container.append(button);
    }
  }
  return true;
}

function renderConversations() {
  const container = $("conversationList");
  container.replaceChildren();

  const store = localStore();
  const searchBox = $("chatSearch");
  const query = (searchBox?.value || "").trim();
  const grouped = store && renderGroupedConversations(container, store, query);
  const displayed = grouped
    ? state.conversations.filter(item => item.kind === "app" && (!query || item.title.includes(query)))
    : state.conversations;
  if (!displayed.length) {
    if (!grouped) container.innerHTML = '<div class="empty-state">لا توجد محادثات حتى الآن.</div>';
    return;
  }
  if (grouped) {
    const heading = document.createElement("div");
    heading.className = "conversation-group-title";
    heading.textContent = "محادثات التطبيق";
    container.append(heading);
  }
  for (const conversation of displayed) {
    const button = document.createElement("button");
    button.className = "conversation-item";
    button.type = "button";

    const avatar = document.createElement("span");
    avatar.className = "contact-avatar";
    avatar.textContent = (conversation.title || "؟").slice(0, 1);

    const content = document.createElement("span");
    content.className = "conversation-content";

    const title = document.createElement("strong");
    title.textContent = conversation.title || "محادثة";

    const preview = document.createElement("span");
    preview.className = "conversation-preview";
    // صورة من غير نص كانت بتطلع «لا توجد رسالة نصية» في القايمة.
    const last = conversation.last_message;
    const lastText = last?.text || "";
    preview.textContent =
      (last?.kind === "image"
        ? lastText
          ? `صورة: ${lastText}`
          : "صورة"
        : lastText) ||
      last?.message_kind ||
      "لا توجد رسالة نصية";

    content.append(title, preview);

    const meta = document.createElement("span");
    meta.className = "conversation-meta";
    meta.textContent = conversation.unified
      ? channelLabel(conversation)
      : conversation.provider || "";

    button.append(avatar, content, meta);
    button.addEventListener("click", () => openConversation(conversation));
    container.append(button);
  }
}

const MEDIA_NAMES = {
  image: "صورة",
  document: "مستند",
  audio: "تسجيل صوتي",
  voice: "رسالة صوتية",
};

function mediaSize(media) {
  const size = Number(media.byte_size);
  if (!Number.isFinite(size) || size <= 0) return "";
  if (size < 1024) return `${size} بايت`;
  if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} ك.ب`;
  return `${(size / (1024 * 1024)).toFixed(1)} م.ب`;
}

function createMediaChip(media) {
  // Separate spans, each with its own direction, so an Arabic file name
  // with a Latin extension keeps its dot in place.
  const chip = document.createElement("div");
  chip.className = "media-chip";

  const kind = document.createElement("span");
  kind.textContent = MEDIA_NAMES[media.kind] || "ملف";
  chip.append(kind);

  if (media.filename) {
    const name = document.createElement("span");
    name.className = "media-name";
    name.dir = "ltr";
    name.textContent = media.filename;
    chip.append(name);
  }

  const size = mediaSize(media);
  if (size) {
    const sizeNode = document.createElement("span");
    sizeNode.className = "media-size";
    sizeNode.dir = "ltr";
    sizeNode.textContent = size;
    chip.append(sizeNode);
  }

  return chip;
}

// زرار «اسمع الرد»: بيظهر على ردود كيميت بس، ولو المتصفح بيدعم النطق.
// الصوت كله في المتصفح (Web Speech API) — مجاني وبلا مفتاح ولا سيرفر.
function addListenButton(container, getText) {
  if (!window.KemetVoice || !KemetVoice.canSpeak()) return null;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "listen-btn";
  btn.setAttribute("aria-label", "اسمع الرد بصوت عالي");
  btn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg><span>اسمع الرد</span>';
  btn.addEventListener("click", () => {
    const ok = KemetVoice.speak(getText(), window, () => btn.classList.remove("on"));
    btn.classList.toggle("on", !!ok);
  });
  container.append(btn);
  return btn;
}

function createMessageBubble(message) {
  const inbound = message.direction === "inbound";
  const article = document.createElement("article");
  article.className = inbound
    ? "message-row incoming"
    : "message-row outgoing";

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";

  const media = message.media || null;
  const content = document.createElement("p");
  const parts = [];
  if (media) {
    // The caption, when there is one. The file itself is named in the chip.
    content.textContent = message.text || "";
    if (content.textContent) parts.push(content);
  } else {
    content.textContent =
      message.text ||
      (message.message_kind === "template"
        ? `قالب: ${message.template_name || "بدون اسم"}`
        : "[رسالة غير نصية]");
    parts.push(content);
  }

  if (media) {
    parts.push(createMediaChip(media));
  }

  const footer = document.createElement("div");
  footer.className = "message-footer";

  if (message.provider) {
    const channel = document.createElement("span");
    channel.className = "message-channel";
    channel.textContent = providerLabel(message.provider);
    footer.append(channel);
  }

  const time = document.createElement("time");
  if (message.created_at) {
    const date = new Date(message.created_at);
    time.textContent = Number.isNaN(date.getTime())
      ? ""
      : date.toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        });
  }

  footer.append(time);

  if (!inbound) {
    const delivery = statusPresentation(message);
    const tick = document.createElement("span");
    tick.className = `delivery ${delivery.className}`;
    tick.textContent = delivery.symbol;
    tick.title = delivery.label;
    tick.setAttribute("aria-label", delivery.label);
    footer.append(tick);
  }
  bubble.append(...parts, footer);
  article.append(bubble);

  return article;
}

async function loadMessages(conversationId) {
  if (state.current && state.current.kind === "app") {
    return loadAppMessages(conversationId);
  }
  const data = await api(
    `/conversations/${encodeURIComponent(conversationId)}/messages?limit=100`
  );

  const list = $("messageList");
  list.replaceChildren();

  if (!data.items?.length) {
    list.innerHTML =
      '<div class="empty-state">لا توجد رسائل صادرة في هذه المحادثة.</div>';
    return;
  }

  for (const message of data.items) {
    list.append(createMessageBubble(message));
  }

  scrollListToBottom(list);
  updateWindowHint(data.items || []);
}

function updateWindowHint(items) {
  const hint = $("sendHint");
  const inbound = items.filter((item) => item.direction === "inbound");

  if (!inbound.length) {
    hint.textContent = "تُرسل الرسائل عبر خادم KEMET.";
    return;
  }

  const newest = new Date(inbound[inbound.length - 1].created_at);
  const closes = new Date(newest.getTime() + 24 * 60 * 60 * 1000);

  if (Number.isNaN(closes.getTime())) return;

  const hoursLeft = Math.max(
    0,
    Math.round((closes.getTime() - Date.now()) / 3600000)
  );

  hint.textContent =
    closes > new Date()
      ? `نافذة الرد مفتوحة، وتُغلق بعد ${hoursLeft} ساعة.`
      : "انتهت نافذة الـ24 ساعة، أرسل قالبًا للبدء من جديد.";
}

// An app conversation lives on the server with its own thread. A reply the
// owner has not approved yet is shown as a draft with an approve button.
function createAppMessageRow(message) {
  const inbound = message.direction === "inbound";
  const article = document.createElement("article");
  article.className = inbound ? "message-row incoming" : "message-row outgoing";
  article.dataset.messageId = message.id;

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";

  const text = document.createElement("p");
  if (message.delivery_note?.kind === "search_answer") {
    for (const [index, line] of (message.body || "").split("\n").entries()) {
      if (index) text.appendChild(document.createElement("br"));
      if (/^https:\/\/[^\s<>"']+$/.test(line)) {
        const link = document.createElement("a");
        link.href = line;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "افتح المصدر";
        text.appendChild(link);
      } else {
        text.appendChild(document.createTextNode(line));
      }
    }
  } else {
    text.textContent = message.body || "";
  }
  bubble.appendChild(text);
  // صورة رسمها كيميت: بتتعرض من مخزن الوسائط لصاحبها بس.
  const drawn = message.delivery_note?.kind === "image" ? message.delivery_note?.media_id : "";
  if (drawn) {
    const picture = document.createElement("img");
    picture.className = "message-image";
    picture.alt = message.body || "صورة من كيميت";
    picture.loading = "lazy";
    picture.src = `${API}/media/${encodeURIComponent(drawn)}`;
    // الصورة قبل الكابشن: الصورة الطويلة كانت بتزقّ الكلام لفوق بره الشاشة،
    // فبقى الكلام تحتها وقافل الفقاعة. (١٨ ديسمبر ٢٠٢٦)
    bubble.insertBefore(picture, text);
    // الصورة بتوصل بعد ما الفقاعة تترسم، فالقايمة مكانتش بتنزل لآخر
    // رسالة والكابشن يفضل تحت الشاشة. (١٨ ديسمبر ٢٠٢٦)
    const listNow = $("messageList");
    picture.addEventListener("load", () => {
      if (listNow && Date.now() < stickToBottomUntil) {
        listNow.scrollTop = listNow.scrollHeight;
      }
    });
  }
  const files = message.delivery_note?.attachments;
  const attachmentNote = message.delivery_note?.attachment_note;
  if (files?.length || attachmentNote) {
    const note = document.createElement("p");
    note.className = "delivery-line";
    note.textContent = files?.length ? "المرفقات: " + files.join("، ") : attachmentNote;
    bubble.appendChild(note);
  }

  if (message.status === "draft") {
    const badge = document.createElement("span");
    badge.className = "draft-badge";
    badge.textContent = "مستني موافقتك";
    const approve = document.createElement("button");
    approve.type = "button";
    approve.className = "ghost-button draft-approve";
    approve.textContent = "موافقة";
    approve.addEventListener("click", async () => {
      approve.disabled = true;
      try {
        await api(`/app-messages/${encodeURIComponent(message.id)}/approve`, {
          method: "POST",
          headers: { "x-kemet-csrf": csrfToken() },
        });
        await loadMessages(state.current.id);
      } catch (error) {
        $("sendHint").textContent = error.message;
        approve.disabled = false;
      }
    });
    bubble.append(badge, approve);
  }

  // سطر التسليم: بيقول الرد وصل على أنهي سطح، وأنهي واحد مستني.
  const deliveryLine = window.KemetDelivery
    ? window.KemetDelivery.line(message.delivery_note)
    : "";
  if (deliveryLine) {
    const line = document.createElement("p");
    line.className = "delivery-line";
    line.textContent = deliveryLine;
    bubble.appendChild(line);
  }

  if (!inbound) addListenButton(bubble, () => message.body || "");
  article.appendChild(bubble);
  return article;
}

async function loadAppMessages(conversationId) {
  const data = await api(
    `/app-conversations/${encodeURIComponent(conversationId)}/messages`
  );
  const list = $("messageList");
  list.replaceChildren();
  const items = data.items || [];
  if (!items.length) {
    list.innerHTML = '<div class="empty-state">ابدأ الكتابة، والرد هيجيلك هنا كمسودة للموافقة.</div>';
    return;
  }
  for (const message of items) {
    list.append(createAppMessageRow(message));
  }
  scrollListToBottom(list);
}

let checkingAppReminders = false;
// الصورة بترسم بعد ما الفقاعة تتحط، فالقايمة كانت بتفضل مرفوعة والكابشن
// يفضل تحت الشاشة. بنسيب نافذة قصيرة ننزل فيها لتحت لما الصورة توصل.
// (١٨ ديسمبر ٢٠٢٦)
let stickToBottomUntil = 0;

function scrollListToBottom(list) {
  if (!list) return;
  list.scrollTop = list.scrollHeight;
  stickToBottomUntil = Date.now() + 5000;
}
async function checkAppReminders() {
  const current = state.current;
  if (!current || current.kind !== "app" || state.busy || document.hidden || checkingAppReminders) return;
  checkingAppReminders = true;
  try {
    const data = await api(`/app-conversations/${encodeURIComponent(current.id)}/messages?reminders_only=true`);
    if (state.current?.id !== current.id || state.busy) return;
    const list = $("messageList");
    const known = new Set(Array.from(list.querySelectorAll("[data-message-id]"), row => row.dataset.messageId));
    for (const message of data.items || []) {
      if (known.has(message.id)) continue;
      list.querySelector(".empty-state")?.remove();
      list.append(createAppMessageRow(message));
      scrollListToBottom(list);
    }
  } catch (error) {
    // The stored chat message is still available on the next successful read.
  } finally {
    checkingAppReminders = false;
  }
}
window.setInterval(checkAppReminders, 60000);
document.addEventListener("visibilitychange", checkAppReminders);

async function openConversation(conversation) {
  state.current = conversation;
  renderAppAttachment();
  $("conversationPanel").classList.add("hidden");
  $("chatPanel").classList.remove("hidden");
  $("backButton").classList.remove("hidden");

  $("chatTitle").textContent = conversation.title || "محادثة";
  $("chatSubtitle").textContent = conversation.unified
    ? channelLabel(conversation)
    : conversation.provider || "";

  // محادثة التطبيق معناها إن الطرف التاني هو كيميت نفسه، فبيبان وش
  // كليوباترا المعتمد في الهيدر وجنب كل رد. محادثة شخص تاني بتفضل بالحرف.
  const kemetChat = conversation.kind === "app";
  $("contactAvatar").classList.toggle("is-kemet", kemetChat);
  if (kemetChat) {
    const face = document.createElement("img");
    face.src = "/media/cleopatra-avatar-128.webp";
    face.alt = "كليوباترا";
    face.width = 40;
    face.height = 40;
    $("contactAvatar").replaceChildren(face);
  } else {
    $("contactAvatar").textContent = (conversation.title || "ك").slice(0, 1);
  }
  $("messageList").dataset.kind = kemetChat ? "app" : "";

  $("messageInput").focus();

  // إشارة إن المحادثة اتفتحت فعلاً — الفحص الآلي بيستناها قبل ما يبعت
  document.dispatchEvent(new CustomEvent("kemet:conversation-open", {
    detail: { id: conversation.id, kind: conversation.kind || "" },
  }));

  try {
    await loadMessages(conversation.id);
    await loadRings();
  } catch (error) {
    showNotice(error.message);
  }
}

function showConversationList() {
  hideToday();
  hideReminders();
  hideSettings();
  state.current = null;
  $("chatPanel").classList.add("hidden");
  $("conversationPanel").classList.remove("hidden");
  $("backButton").classList.add("hidden");
}

function showAuth(mode) {
  state.authMode = mode || "login";
  const register = state.authMode === "register";

  $("authPanel").classList.remove("hidden");
  $("conversationPanel").classList.add("hidden");
  $("chatPanel").classList.add("hidden");
  $("backButton").classList.add("hidden");
  $("logoutButton").classList.add("hidden");
  $("refreshButton").classList.add("hidden");

  $("authTitle").textContent = register ? "إنشاء حساب" : "تسجيل الدخول";
  $("authSubtitle").textContent = register
    ? "أنشئ حسابك في KEMET"
    : "ادخل إلى حسابك في KEMET";
  $("authSubmit").textContent = register ? "إنشاء الحساب" : "تسجيل الدخول";
  $("authToggle").textContent = register
    ? "لديك حساب؟ تسجيل الدخول"
    : "ليس لديك حساب؟ إنشاء حساب";
  $("displayNameField").classList.toggle("hidden", !register);
  $("authPassword").setAttribute(
    "autocomplete",
    register ? "new-password" : "current-password"
  );
}

function showApp() {
  $("authPanel").classList.add("hidden");
  $("conversationPanel").classList.remove("hidden");
  $("logoutButton").classList.remove("hidden");
  $("refreshButton").classList.remove("hidden");
}

async function submitAuth(event) {
  event.preventDefault();

  const register = state.authMode === "register";
  const email = $("authEmail").value.trim();
  const password = $("authPassword").value;
  const displayName = $("authDisplayName").value.trim();

  if (!email || !password) {
    showNotice("اكتب البريد وكلمة المرور.");
    return;
  }

  if (register && !displayName) {
    showNotice("اكتب اسمك أولًا.");
    return;
  }

  $("authSubmit").disabled = true;

  try {
    await request(register ? "/auth/register" : "/auth/login", {
      method: "POST",
      body: JSON.stringify(
        register
          ? { email, password, display_name: displayName }
          : { email, password }
      ),
    });

    $("authPassword").value = "";
    showApp();
    await loadConversations();
    showNotice(register ? "تم إنشاء الحساب." : "تم تسجيل الدخول.");
  } catch (error) {
    showNotice(error.message);
  } finally {
    $("authSubmit").disabled = false;
  }
}

async function logout() {
  try {
    await request("/auth/logout", {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
    });
  } catch (error) {
    // A session that is already gone is the outcome we wanted anyway.
  }

  state.conversations = [];
  state.current = null;
  state.appAttachment = null;
  renderAppAttachment();
  $("conversationList").replaceChildren();
  setConnection(true);
  showAuth("login");
}

async function loadConversations() {
  try {
    const [data, app] = await Promise.all([
      api("/conversations?limit=100"),
      api("/app-conversations?limit=100"),
    ]);
    state.conversations = [
      ...(data.items || []).filter(item => item.kind !== "app"),
      ...(app.items || []).map(item => ({ ...item, kind: "app", provider: "app", title: item.title || "محادثة جديدة" })),
    ];
    renderConversations();
    setConnection(true);

    if (state.current) {
      const updated = state.conversations.find(
        (item) => item.id === state.current.id
      );
      if (updated) {
        state.current = updated;
        await loadMessages(updated.id);
      }
    }
  } catch (error) {
    setConnection(false);

    if (error.status === 401) {
      showAuth("login");
      return;
    }

    if (!state.conversations.length) {
      $("conversationList").innerHTML =
        '<div class="empty-state">تعذر تحميل المحادثات. تحقق من الاتصال.</div>';
    }
    showNotice(error.message);
  }
}

// الرد المتدفّق داخل محادثة التطبيق. بيرجّع true لو اتعامل مع الطلب
// (نجح أو بدأ ينزّل)، وfalse يعني «جرّب المسار القديم».
async function streamAskInApp(conversationId, text, mediaIds = []) {
  if (!window.KemetChatStream) return false;
  const list = $("messageList");
  if (!list) return false;

  // الحالة الفاضية بتتشال أول ما يبقى فيه رسالة فعلية في القايمة
  const empty = list.querySelector(".empty-state");
  if (empty) empty.remove();

  // سؤال المستخدم نفسه بيتعرض زي أي شات، مش بس الرد
  const asked = document.createElement("article");
  asked.className = "message-row incoming";
  const askedBubble = document.createElement("div");
  askedBubble.className = "message-bubble";
  const askedText = document.createElement("p");
  askedText.textContent = text;
  askedBubble.append(askedText);
  asked.append(askedBubble);
  list.append(asked);
  scrollListToBottom(list);

  const row = document.createElement("article");
  row.className = "message-row outgoing";
  const bubble = document.createElement("div");
  bubble.className = "message-bubble streaming";
  const content = document.createElement("p");
  content.textContent = "";
  bubble.append(content);
  row.append(bubble);
  list.append(row);
  scrollListToBottom(list);

  let started = false;
  let lastStatus = "";
  try {
    const result = await window.KemetChatStream.send(
      `${API}/app-conversations/${encodeURIComponent(conversationId)}/ask/stream`,
      {
        body: { text, media_ids: mediaIds },
        headers: { "x-kemet-csrf": csrfToken() },
        onDelta: (delta, all) => {
          started = true;
          content.textContent = all;
          scrollListToBottom(list);
        },
        onStatus: (status) => { lastStatus = status; },
        onAttachmentNote: (note) => { $("sendHint").textContent = note; },
        onCorrection: (correction) => {
          if (typeof correction.text === "string") content.textContent = correction.text;
        },
      }
    );
    // مفيش إطار واحد نزل والمخرج مش سليم؟ المسار القديم هو اللي يتجرّب.
    if (!result.ok && !started) {
      row.remove();
      asked.remove();
      return false;
    }
    const status = (result && result.status) || lastStatus;
    if (["drafted", "reminder_receipt", "search_answer", "attachment_result"].includes(status)) {
      // الرد اتخزن كمسودة: الفقاعات المؤقتة بتتشال والمسودة بتظهر من السيرفر
      row.remove();
      asked.remove();
      await loadMessages(conversationId);
      $("sendHint").textContent = status === "drafted" ? "الرد الجديد مستني موافقتك." : "";
    } else {
      // مفيش مسودة (مثلاً الموديل مش مضبوط): النص اللي نزل بيفضل ظاهر،
      // مايتشالش — رسالة اختفاء الرد أسوأ من رسالة تقول السبب.
      bubble.classList.remove("streaming");
      if (!bubble.querySelector(".listen-btn")) {
        addListenButton(bubble, () => (result.text || content.textContent || "").trim());
      }
      // تحميل الرسايل ممكن يكون لسه شغال ولما يخلص بيفرّغ القايمة، فالفقاعة
      // اللي فيها سبب عدم وجود المسودة لازم تترجع مكانها.
      // الترتيب مهم: بنستنى تحميل الرسايل يخلص الأول (ممكن يكون لسه شغال
      // من فتح المحادثة)، وبعدها بنحط الفقاعات — وإلا التحميل بيمسحها.
      try { await loadMessages(conversationId); } catch (error) { /* القايمة زي ما هي */ }
      const lateEmpty = list.querySelector(".empty-state");
      if (lateEmpty) lateEmpty.remove();
      if (!asked.isConnected) list.append(asked);
      if (!row.isConnected) list.append(row);
      scrollListToBottom(list);
      $("sendHint").textContent = "مفيش مسودة اتخزنت.";
    }
    return true;
  } catch (error) {
    row.remove();
    return started;
  }
}

async function sendMessage(event) {
  event.preventDefault();

  if (state.busy || !state.current) return;

  const attachment = state.current.kind === "app" && state.appAttachment?.conversationId === state.current.id
    ? state.appAttachment : null;
  const text = $("messageInput").value.trim() || (attachment ? "اقرأ المرفق وقولي فيه إيه." : "");
  if (!text) return;

  state.busy = true;
  $("sendButton").disabled = true;

  try {
    const idempotencyKey =
      window.crypto?.randomUUID?.() ||
      `${Date.now()}-${Math.random().toString(16).slice(2)}`;

    // His own thread: typing here is asking KEMET, and the answer goes out
    // on every channel he can be reached on.
    if (state.current.kind === "app") {
    try {
      // الأول: رد متدفّق (زي أي شات). لو الاتصال مش متاح، المسار القديم.
      const streamed = await streamAskInApp(state.current.id, text, attachment ? [attachment.id] : []);
      if (streamed) {
        if (attachment && state.appAttachment === attachment) {
          state.appAttachment = null;
          renderAppAttachment();
        }
        $("messageInput").value = "";
        return;
      }
      if (attachment) {
        $("sendHint").textContent = "مقدرتش أبعت الملف دلوقتي. جرّب تاني.";
        return;
      }
      const result = await api(
        `/app-conversations/${encodeURIComponent(state.current.id)}/ask`,
        {
          method: "POST",
          headers: { "x-kemet-csrf": csrfToken() },
          body: JSON.stringify({ text }),
        }
      );
      $("messageInput").value = "";
      await loadMessages(state.current.id);
      $("sendHint").textContent = result.status === "drafted" ? "الرد الجديد مستني موافقتك." : "";
    } finally {
      state.busy = false;
      $("sendButton").disabled = false;
    }
    return;
  }

  if (state.current.unified) {
      await api(
        `/conversations/${encodeURIComponent(state.current.id)}/ask`,
        {
          method: "POST",
          headers: { "x-kemet-csrf": csrfToken() },
          body: JSON.stringify({ text }),
        }
      );

      $("messageInput").value = "";
      await loadMessages(state.current.id);
      await loadConversations();
      showNotice("وصل السؤال، والرد هيتنسخ على كل القنوات.");
      return;
    }

    await api("/messages", {
      method: "POST",
      body: JSON.stringify({
        connector_account_id: state.current.connector_account_id,
        recipient_id: state.current.recipient_id,
        provider: state.current.provider,
        text,
        idempotency_key: idempotencyKey,
      }),
    });

    $("messageInput").value = "";
    await loadMessages(state.current.id);
    await loadConversations();
    showNotice("تمت إضافة الرسالة إلى قائمة الإرسال.");
  } catch (error) {
    showNotice(error.message);
  } finally {
    state.busy = false;
    $("sendButton").disabled = false;
  }
}

// A new preview for the newest inbound message. The old preview is cancelled,
// not deleted, and nothing is sent until the owner approves the new one.
async function regenerateReply(event) {
  event.preventDefault();
  if (state.busy || !state.current) return;
  const button = $("regenerateButton");
  state.busy = true;
  button.disabled = true;
  $("sendHint").textContent = "بيكتب رد جديد...";
  try {
    const data = await api(
      `/conversations/${encodeURIComponent(state.current.id)}/regenerate`,
      { method: "POST", headers: { "x-kemet-csrf": csrfToken() } }
    );
    const status = (data && data.result && data.result.status) || "";
    if (status === "disabled") {
      $("sendHint").textContent = "الرد الآلي مش مضبوط: محتاج مفتاح الموديل من الإعدادات.";
    } else if (status === "skipped") {
      $("sendHint").textContent = "مفيش رسالة واردة أحدث أردّ عليها.";
    } else {
      $("sendHint").textContent = "رد جديد جاهز للموافقة قبل الإرسال.";
    }
    await loadMessages(state.current.id);
  } catch (error) {
    $("sendHint").textContent = error.message;
  } finally {
    state.busy = false;
    button.disabled = false;
  }
}

async function sendTemplate(event) {
  event.preventDefault();

  if (state.busy || !state.current) return;

  const name = $("templateName").value.trim();
  const language = $("templateLang").value.trim() || "en_US";
  const rawVariables = $("templateVars").value.trim();

  if (!name) {
    showNotice("اكتب اسم القالب.");
    return;
  }

  const payload = { name, language: { code: language } };

  if (rawVariables) {
    payload.components = [
      {
        type: "body",
        parameters: rawVariables
          .split(",")
          .map((value) => ({ type: "text", text: value.trim() }))
          .filter((parameter) => parameter.text),
      },
    ];
  }

  state.busy = true;
  $("templateSend").disabled = true;

  try {
    const draft = await api("/messages/drafts", {
      method: "POST",
      body: JSON.stringify({
        connector_account_id: state.current.connector_account_id,
        recipient_id: state.current.recipient_id,
        provider: state.current.provider,
        message_kind: "template",
        payload,
        idempotency_key:
          window.crypto?.randomUUID?.() ||
          `${Date.now()}-${Math.random().toString(16).slice(2)}`,
      }),
    });

    await api(`/messages/${encodeURIComponent(draft.id)}/approve`, {
      method: "POST",
      body: JSON.stringify({
        expected_payload_digest: draft.payload_digest,
      }),
    });

    $("templateForm").classList.add("hidden");
    await loadMessages(state.current.id);
    await loadConversations();
    showNotice("تمت إضافة القالب إلى قائمة الإرسال.");
  } catch (error) {
    showNotice(error.message);
  } finally {
    state.busy = false;
    $("templateSend").disabled = false;
  }
}

async function boot() {
  try {
    await request("/auth/me");
  } catch (error) {
    showAuth("login");
    if (error.status !== 401) {
      showNotice(error.message);
    }
    return;
  }

  showApp();
  await loadConversations();
}

$("authForm").addEventListener("submit", submitAuth);
$("authToggle").addEventListener("click", () => {
  showAuth(state.authMode === "register" ? "login" : "register");
});
$("logoutButton").addEventListener("click", logout);
$("sendForm").addEventListener("submit", sendMessage);

// المايك: بيظهر بس لو المتصفح بيعرف يسمع. لو مش موجود، مربع الكتابة
// ورفع الملفات شغالين زي ما هما — مفيش حاجة بتتقفل على المستخدم.
(function wireMic() {
  const mic = $("micButton");
  if (!mic || !window.KemetVoice || !KemetVoice.canListen()) return;
  mic.hidden = false;
  let rec = null;
  mic.addEventListener("click", () => {
    if (rec) { rec.stop(); return; }
    mic.classList.add("on");
    rec = KemetVoice.listen(
      (text) => {
        const box = $("messageInput");
        box.value = (box.value ? box.value + " " : "") + text;
        box.focus();
      },
      () => { rec = null; mic.classList.remove("on"); }
    );
  });
})();
$("regenerateButton").addEventListener("click", regenerateReply);
$("templateToggle").addEventListener("click", () => {
  $("templateForm").classList.toggle("hidden");
});
$("templateForm").addEventListener("submit", sendTemplate);
// تصدير المحادثة Markdown: الملف بيتبني على السيرفر، والمتصفح بينزّله زي أي ملف.
$("exportMarkdown").addEventListener("click", async () => {
  if (!state.current || state.current.kind !== "app") {
    $("sendHint").textContent = "التصدير متاح لمحادثات التطبيق.";
    return;
  }
  const link = document.createElement("a");
  link.href = `${API}/app-conversations/${encodeURIComponent(state.current.id)}/export.md`;
  link.download = "";
  document.body.appendChild(link);
  link.click();
  link.remove();
  $("sendHint").textContent = "بنزّل نسخة Markdown من المحادثة.";
});
$("refreshButton").addEventListener("click", loadConversations);
$("backButton").addEventListener("click", showConversationList);

$("installButton").addEventListener("click", async () => {
  if (!state.installPrompt) return;

  state.installPrompt.prompt();
  await state.installPrompt.userChoice;
  state.installPrompt = null;
  $("installButton").classList.add("hidden");
});

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  state.installPrompt = event;
  $("installButton").classList.remove("hidden");
});

window.addEventListener("online", () => {
  setConnection(true);
  if (state.conversations.length || !$("authPanel").classList.contains("hidden")) {
    loadConversations();
  }
});

window.addEventListener("offline", () => {
  setConnection(false);
});

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      showNotice("تعذر تفعيل التخزين المؤقت للتطبيق.");
    });
  });
}

// ---------------------------------------------------------------------
// Reminders (Cairo time)
// ---------------------------------------------------------------------

const RECURRENCE_LABELS = {
  once: "مرة واحدة",
  daily: "كل يوم",
  weekly: "كل أسبوع",
  interval: "كل فترة",
};

state.reminders = [];
state.editingReminder = null;

function showReminders() {
  hideToday();
  hideSettings();
  $("conversationPanel").classList.add("hidden");
  $("chatPanel").classList.add("hidden");
  $("remindersPanel").classList.remove("hidden");
  $("backButton").classList.remove("hidden");
  state.current = null;
  resetReminderForm();
  fillReminderRecipients();
  loadReminders();
}

function hideReminders() {
  $("remindersPanel").classList.add("hidden");
}

function fillReminderRecipients() {
  const select = $("reminderRecipient");
  const chosen = select.value;
  select.innerHTML = "";
  for (const item of state.conversations) {
    const option = document.createElement("option");
    option.value = item.recipient_id || item.id;
    option.textContent = `${item.title || "محادثة"} (${item.provider || ""})`;
    select.appendChild(option);
  }
  if (chosen) select.value = chosen;
}

function resetReminderForm() {
  state.editingReminder = null;
  $("reminderForm").reset();
  $("reminderIntervalField").classList.add("hidden");
  $("reminderCancel").classList.add("hidden");
  $("reminderSubmit").textContent = "حفظ التذكير";
  $("reminderRecipient").disabled = false;
}

async function loadReminders() {
  try {
    const data = await api("/reminders");
    state.reminders = data.items || [];
    renderReminders();
  } catch (error) {
    showNotice(error.message);
  }
}

function reminderStatus(item) {
  if (item.completed) return { text: "اتنفذ" };
  if (item.paused) return { text: "موقوف" };
  if (!item.next_fire_local) return { text: "" };
  const [day, clock] = item.next_fire_local.split(" ");
  const [y, m, d] = day.split("-");
  return {
    text: "الجاي: ",
    stamp: `${d}/${m}/${y} ${clock}`,
    tail: " (القاهرة)",
  };
}

function renderReminders() {
  const list = $("reminderList");
  list.innerHTML = "";

  if (!state.reminders.length) {
    list.innerHTML = '<div class="empty-state">لا توجد تذكيرات.</div>';
    return;
  }

  for (const item of state.reminders) {
    const row = document.createElement("div");
    row.className = "reminder-row";

    const info = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.message;
    const meta = document.createElement("small");
    const every =
      item.recurrence === "interval"
        ? `كل ${item.interval_minutes} دقيقة`
        : RECURRENCE_LABELS[item.recurrence];
    const status = reminderStatus(item);
    meta.append(`${every} · ${status.text}`);
    if (status.stamp) {
      const stamp = document.createElement("span");
      stamp.dir = "ltr";
      stamp.className = "stamp";
      stamp.textContent = status.stamp;
      meta.append(stamp, status.tail);
    }
    if (item.last_error) {
      meta.append(" · آخر خطأ: " + item.last_error);
    }
    info.append(title, document.createElement("br"), meta);

    const actions = document.createElement("div");
    actions.className = "reminder-actions";

    const pause = document.createElement("button");
    pause.type = "button";
    pause.className = "link-button";
    pause.textContent = item.enabled ? "إيقاف" : "تشغيل";
    pause.disabled = item.completed;
    pause.addEventListener("click", () => toggleReminder(item));

    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "link-button";
    edit.textContent = "تعديل";
    edit.addEventListener("click", () => editReminder(item));

    const del = document.createElement("button");
    del.type = "button";
    del.className = "link-button";
    del.textContent = "حذف";
    del.addEventListener("click", () => deleteReminder(item));

    actions.append(pause, edit, del);
    row.append(info, actions);
    list.appendChild(row);
  }
}

function editReminder(item) {
  state.editingReminder = item;
  $("reminderRecipient").value = item.recipient_id;
  $("reminderRecipient").disabled = true;
  $("reminderMessage").value = item.message;
  $("reminderAt").value = item.at;
  $("reminderRecurrence").value = item.recurrence;
  $("reminderInterval").value = item.interval_minutes || 60;
  $("reminderIntervalField").classList.toggle(
    "hidden",
    item.recurrence !== "interval"
  );
  $("reminderCancel").classList.remove("hidden");
  $("reminderSubmit").textContent = "حفظ التعديل";
  $("reminderMessage").focus();
}

async function submitReminder(event) {
  event.preventDefault();

  const recurrence = $("reminderRecurrence").value;
  const body = {
    message: $("reminderMessage").value.trim(),
    at: $("reminderAt").value,
    recurrence,
    timezone: "Africa/Cairo",
  };
  if (recurrence === "interval") {
    body.interval_minutes = Number($("reminderInterval").value);
  }

  try {
    if (state.editingReminder) {
      await api(`/reminders/${state.editingReminder.id}`, {
        method: "PATCH",
        headers: { "x-kemet-csrf": csrfToken() },
        body: JSON.stringify(body),
      });
    } else {
      body.recipient_id = $("reminderRecipient").value;
      await api("/reminders", {
        method: "POST",
        headers: { "x-kemet-csrf": csrfToken() },
        body: JSON.stringify(body),
      });
    }
    resetReminderForm();
    await loadReminders();
  } catch (error) {
    showNotice(error.message);
  }
}

async function toggleReminder(item) {
  try {
    await api(`/reminders/${item.id}`, {
      method: "PATCH",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({ enabled: !item.enabled }),
    });
    await loadReminders();
  } catch (error) {
    showNotice(error.message);
  }
}

async function deleteReminder(item) {
  if (!window.confirm("تمسح التذكير ده؟")) return;
  try {
    await api(`/reminders/${item.id}`, {
      method: "DELETE",
      headers: { "x-kemet-csrf": csrfToken() },
    });
    await loadReminders();
  } catch (error) {
    showNotice(error.message);
  }
}

$("remindersButton").addEventListener("click", showReminders);
$("reminderForm").addEventListener("submit", submitReminder);
$("reminderCancel").addEventListener("click", resetReminderForm);
$("reminderRecurrence").addEventListener("change", () => {
  $("reminderIntervalField").classList.toggle(
    "hidden",
    $("reminderRecurrence").value !== "interval"
  );
});


// ---------------------------------------------------------------------
// Settings (brain endpoint and key). The key is write-only.
// ---------------------------------------------------------------------

state.settings = null;

function showSettings() {
  hideToday();
  $("conversationPanel").classList.add("hidden");
  $("chatPanel").classList.add("hidden");
  $("remindersPanel").classList.add("hidden");
  $("settingsPanel").classList.remove("hidden");
  $("backButton").classList.remove("hidden");
  state.current = null;
  $("testResult").textContent = "";
  loadSettings();
  loadConnections();
  loadAppearance();
  loadMemory();
}

function hideSettings() {
  $("settingsPanel").classList.add("hidden");
}

function renderKeyState(hasKey) {
  $("keySaved").classList.toggle("hidden", !hasKey);
  $("keyField").classList.toggle("hidden", hasKey);
  $("settingsKey").value = "";
}

async function loadMemory() {
  const list = $("memoryList");
  if (!list) return;
  const search = $("memorySearch");
  const query = search ? search.value.trim() : "";
  const result = $("memoryResult");
  try {
    const data = await api("/memory" + (query ? "?q=" + encodeURIComponent(query) : ""));
    renderMemory(data.items || []);
    if (result) {
      result.textContent = (data.items || []).length
        ? "دول \u2066" + data.items.length + "\u2069 بند كيميت فاكره."
        : "مفيش حاجة متسجلة لسه.";
    }
  } catch (error) {
    if (result) result.textContent = "✗ " + error.message;
  }
}

function renderMemory(items) {
  const list = $("memoryList");
  if (!list) return;
  list.replaceChildren();
  for (const item of items) {
    const row = document.createElement("div");
    row.className = "memory-row";
    const text = document.createElement("div");
    text.className = "memory-text";
    const content = document.createElement("span");
    content.textContent = item.content;
    const type = document.createElement("span");
    type.className = "memory-type";
    // المصدر: من كلامه هو ولا من استخراج، وإمتى اتقالت بالظبط.
    const said = (item.said_at || item.created_at || "").slice(0, 16).replace("T", " ");
    const origin = item.source === "user" ? "أنت ضفتها"
      : item.source === "inbound" ? "من كلامك"
      : item.source === "brain_extraction" ? "مستخرجة من كلامك"
      : (item.source ? "من: " + item.source : "");
    type.textContent = [item.memory_type, origin, said].filter(Boolean).join(" · ");
    text.append(content, type);
    const actions = document.createElement("div");
    actions.className = "memory-actions";
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "memory-forget";
    edit.textContent = "عدّل";
    edit.addEventListener("click", () => editMemory(item, edit));
    const forget = document.createElement("button");
    forget.type = "button";
    forget.className = "memory-forget";
    forget.textContent = "امسح";
    forget.addEventListener("click", () => forgetMemory(item.id, forget));
    actions.append(edit, forget);
    row.append(text, actions);
    list.append(row);
  }
}

async function editMemory(item, button) {
  const next = window.prompt("عدّل البند:", item.content);
  if (!next || !next.trim() || next.trim() === item.content) return;
  button.disabled = true;
  button.textContent = "بيحفظ...";
  try {
    await api("/memory/" + encodeURIComponent(item.id), {
      method: "PATCH",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({ content: next.trim() }),
    });
    await loadMemory();
  } catch (error) {
    button.disabled = false;
    button.textContent = "عدّل";
    showNotice(error.message);
  }
}

async function forgetMemory(id, button) {
  if (!id) return;
  button.disabled = true;
  button.textContent = "بيمسح...";
  try {
    await api("/memory/" + encodeURIComponent(id), {
      method: "DELETE",
      headers: { "x-kemet-csrf": csrfToken() },
    });
    await loadMemory();
  } catch (error) {
    button.disabled = false;
    button.textContent = "امسح";
    showNotice(error.message);
  }
}

function renderProviderTable(data) {
  const rows = $("providerRows");
  const select = $("providerPrimary");
  if (!rows || !select) return;
  const registry = data.registry || [];
  rows.replaceChildren();
  for (const item of registry) {
    const tr = document.createElement("tr");
    if (item.primary) tr.className = "is-primary";
    const cells = [
      String(item.rank),
      item.label,
      item.free_how,
      item.needs_key ? "محتاج مفتاح" : "بلا مفتاح",
    ];
    for (const text of cells) {
      const td = document.createElement("td");
      td.textContent = text;
      tr.append(td);
    }
    const statusCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = "provider-badge" + (item.primary ? " is-live" : "");
    badge.textContent = item.status;
    statusCell.append(badge);
    tr.append(statusCell);
    rows.append(tr);
  }
  select.replaceChildren();
  for (const item of registry) {
    const option = document.createElement("option");
    option.value = item.key;
    option.textContent = item.label + (item.available ? "" : " — محتاج مفتاح");
    select.append(option);
  }
  const primary = registry.find((item) => item.primary);
  if (primary) select.value = primary.key;
  const result = $("providerResult");
  if (result && data.preferred_provider) {
    result.textContent = "اختيارك المحفوظ: " + data.preferred_provider +
      " (بيرجع للأساسي التلقائي لو مفيش مفتاح).";
  }
}

async function choosePrimaryProvider() {
  const select = $("providerPrimary");
  const result = $("providerResult");
  if (!select) return;
  const chosen = select.value;
  if (!chosen) return;
  result.textContent = "بحفظ...";
  try {
    const data = await api("/settings/brain", {
      method: "PUT",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({ preferred_provider: chosen }),
    });
    state.settings = data;
    renderProviderTable(data);
    const primary = (data.registry || []).find((item) => item.primary);
    result.textContent = primary && primary.key === chosen
      ? "تم — " + primary.label + " هو الأساسي دلوقتي."
      : "اتحفظ اختيارك، بس لسه محتاج مفتاح عشان يبقى هو الأساسي فعلًا.";
  } catch (error) {
    result.textContent = "✗ " + error.message;
  }
}

async function loadSettings() {
  try {
    const data = await api("/settings/brain");
    state.settings = data;
    $("settingsBaseUrl").value = data.base_url;
    $("settingsModel").value = data.model;
    const providerSelect = $("settingsProvider");
    if (providerSelect) {
      providerSelect.replaceChildren();
      const auto = document.createElement("option");
      auto.value = "";
      auto.textContent = "مخصص (اكتب الرابط والموديل بنفسك)";
      providerSelect.append(auto);
      for (const item of data.providers || []) {
        const option = document.createElement("option");
        option.value = item.key;
        option.textContent = item.label;
        option.dataset.baseUrl = item.base_url;
        option.dataset.model = item.model;
        providerSelect.append(option);
      }
      providerSelect.value = data.provider || "";
      providerSelect.onchange = () => {
        const chosen = providerSelect.selectedOptions[0];
        if (!chosen || !chosen.dataset.baseUrl) return;
        $("settingsBaseUrl").value = chosen.dataset.baseUrl;
        $("settingsModel").value = chosen.dataset.model;
        $("testResult").textContent = "المزوّد اتغيّر — اضغط «جرّب المفتاح» وبعدها «حفظ».";
      };
    }
    renderKeyState(data.has_key);
    renderProviderTable(data);
    let note = data.enabled
      ? "المسودات شغالة."
      : "المسودات مقفولة لحد ما تحط مفتاح.";
    if (data.key_unreadable) {
      note = "المفتاح المحفوظ مش مقروء (مفتاح التشفير اتغير). اكتب المفتاح تاني.";
    } else if (data.key_source === "env") {
      note += " (المفتاح جاي من ملف .env)";
    }
    $("brainState").textContent = note;
  } catch (error) {
    showNotice(error.message);
  }
}

async function saveSettings(event) {
  event.preventDefault();
  const body = {
    base_url: $("settingsBaseUrl").value.trim(),
    model: $("settingsModel").value.trim(),
  };
  const providerSelect = $("settingsProvider");
  if (providerSelect && providerSelect.value) body.provider = providerSelect.value;
  const key = $("settingsKey").value.trim();
  if (key) body.api_key = key;

  try {
    await api("/settings/brain", {
      method: "PUT",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify(body),
    });
    $("settingsKey").value = "";
    showNotice("تم الحفظ.");
    await loadSettings();
  } catch (error) {
    showNotice(error.message);
  }
}

async function testSettings() {
  const result = $("testResult");
  result.textContent = "بجرّب...";
  const body = {};
  const key = $("settingsKey").value.trim();
  if (key) body.api_key = key;
  body.base_url = $("settingsBaseUrl").value.trim();
  body.model = $("settingsModel").value.trim();

  try {
    const data = await api("/settings/brain/test", {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify(body),
    });
    result.textContent = data.ok
      ? `✓ ${data.message} (${data.latency_ms}ms)`
      : `✗ ${data.hint} — رد المزوّد: ${data.provider_message || ""}`;
  } catch (error) {
    result.textContent = `✗ ${error.message}`;
  }
}

$("settingsButton").addEventListener("click", showSettings);

const memorySearchInput = $("memorySearch");
if (memorySearchInput) {
  let memoryTimer = null;
  memorySearchInput.addEventListener("input", () => {
    clearTimeout(memoryTimer);
    memoryTimer = setTimeout(loadMemory, 350);
  });
}
const providerSaveButton = $("providerSave");
if (providerSaveButton) {
  providerSaveButton.addEventListener("click", choosePrimaryProvider);
}

// قايمة المحادثات: محادثة جديدة + بحث
const newChatButton = $("newChatButton");
if (newChatButton) {
  newChatButton.addEventListener("click", async () => {
    newChatButton.disabled = true;
    try {
      const created = await api("/app-conversations", {
        method: "POST",
        headers: { "x-kemet-csrf": csrfToken() },
        body: JSON.stringify({ title: "" }),
      });
      await openConversation({
        id: created.id,
        title: created.title || "محادثة جديدة",
        kind: "app",
      });
    } catch (error) {
      showNotice(error.message);
    } finally {
      newChatButton.disabled = false;
    }
  });
}

const chatSearch = $("chatSearch");
if (chatSearch) {
  let searchTimer = null;
  chatSearch.addEventListener("input", () => {
    clearTimeout(searchTimer);
    const query = chatSearch.value.trim();
    if (!query) {
      renderConversations();
      return;
    }
    searchTimer = setTimeout(() => searchHistory(query), 350);
  });
}

async function searchHistory(query) {
  const container = $("conversationList");
  if (!container) return;
  try {
    const data = await api("/app-conversations/search?q=" + encodeURIComponent(query));
    const items = data.items || [];
    container.replaceChildren();
    if (!items.length) {
      container.innerHTML = '<div class="empty-state">مفيش نتايج في الرسائل.</div>';
      return;
    }
    for (const item of items) {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "conversation-row";
      const title = document.createElement("strong");
      title.textContent = item.conversation_title || "محادثة";
      const snippet = document.createElement("span");
      snippet.className = "send-hint";
      snippet.textContent = item.body.slice(0, 90);
      row.append(title, snippet);
      row.addEventListener("click", () => openConversation({
        id: item.conversation_id,
        title: item.conversation_title || "محادثة",
        kind: "app",
      }));
      container.append(row);
    }
  } catch (error) {
    showNotice(error.message);
  }
}
$("settingsForm").addEventListener("submit", saveSettings);
$("settingsTest").addEventListener("click", testSettings);
$("keyChange").addEventListener("click", () => {
  $("keySaved").classList.add("hidden");
  $("keyField").classList.remove("hidden");
  $("settingsKey").focus();
});


// ---------------------------------------------------------------------
// Connections: Telegram, WhatsApp, status panel, pending contacts
// ---------------------------------------------------------------------

function formatWhen(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("ar-EG", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Africa/Cairo",
  });
}

function statusChip(label, ok, detail) {
  const chip = document.createElement("div");
  chip.className = "status-chip" + (ok ? " ok" : "");
  const dot = document.createElement("span");
  dot.className = "dot";
  const text = document.createElement("span");
  text.textContent = `${label}: ${detail}`;
  chip.append(dot, text);
  return chip;
}

async function loadStatus() {
  try {
    const data = await api("/status");
    const grid = $("statusGrid");
    grid.replaceChildren(
      statusChip("الـ worker", data.worker.running, data.worker.running ? "شغال" : "واقف"),
      statusChip("الذكاء الاصطناعي", data.brain.on, data.brain.on ? "شغال" : "مقفول"),
      statusChip("تليجرام", data.telegram.connected, data.telegram.connected ? "متصل" : "مش متصل"),
      statusChip("واتساب", data.whatsapp.connected, data.whatsapp.connected ? "متصل" : "مش متصل"),
    );
    const missing = $("statusMissing");
    missing.replaceChildren(
      ...data.missing.map((line) => {
        const li = document.createElement("li");
        li.textContent = line;
        return li;
      }),
    );
    $("statusLast").textContent = data.last_inbound_at
      ? `آخر رسالة وصلت: ${formatWhen(data.last_inbound_at)}`
      : "لسه مفيش رسالة وصلت.";
  } catch (error) {
    showNotice(error.message);
  }
}

async function loadPending() {
  try {
    const data = await api("/contacts/pending");
    const list = $("pendingList");
    $("pendingBox").classList.toggle("hidden", data.items.length === 0);
    list.replaceChildren(
      ...data.items.map((item) => {
        const row = document.createElement("div");
        row.className = "pending-row";
        const label = document.createElement("span");
        const provider = item.provider === "telegram" ? "تليجرام" : "واتساب";
        label.textContent = `${item.display_name || item.sender_id} (${provider})`;
        const yes = document.createElement("button");
        yes.type = "button";
        yes.className = "link-button";
        yes.textContent = "ده أنا";
        yes.addEventListener("click", () => pendingAction(item.id, "confirm"));
        const no = document.createElement("button");
        no.type = "button";
        no.className = "link-button";
        no.textContent = "تجاهل";
        no.addEventListener("click", () => pendingAction(item.id, "dismiss"));
        row.append(label, yes, no);
        return row;
      }),
    );
  } catch (error) {
    showNotice(error.message);
  }
}

async function pendingAction(id, action) {
  try {
    await api(
      action === "confirm"
        ? `/contacts/pending/${id}/confirm`
        : `/contacts/pending/${id}`,
      {
        method: action === "confirm" ? "POST" : "DELETE",
        headers: { "x-kemet-csrf": csrfToken() },
      },
    );
    showNotice(action === "confirm" ? "تم التأكيد." : "اتشال.");
    await loadConnections();
  } catch (error) {
    showNotice(error.message);
  }
}

function showCheck(el, data) {
  if (data.ok) {
    el.textContent = `✓ ${data.message || "تمام"}${data.note ? " — " + data.note : ""}`;
  } else {
    el.textContent = `✗ ${data.hint || "فشل"}${data.provider_message ? " — " + data.provider_message : ""}`;
  }
}

function setSecretState(savedId, fieldId, has) {
  $(savedId).classList.toggle("hidden", !has);
  $(fieldId).classList.toggle("hidden", has);
}

async function loadConnections() {
  loadStatus();
  loadPending();
  try {
    const data = await api("/settings/connections");
    setSecretState("tgSaved", "tgField", data.telegram.has_bot_token);
    setSecretState("waSaved", "waTokenField", data.whatsapp.has_access_token);
    if (data.suggested_public_url && !$("tgPublicUrl").value) {
      $("tgPublicUrl").value = data.suggested_public_url;
    }
    $("waPhone").value = data.whatsapp.phone_number_id || "";
    $("waSecretState").textContent = data.whatsapp.has_app_secret ? "(محفوظ ✓)" : "";
    $("waVerifyState").textContent = data.whatsapp.has_verify_token ? "(محفوظ ✓)" : "";
    for (const id of ["tgToken", "waToken", "waSecret", "waVerify"]) $(id).value = "";
  } catch (error) {
    showNotice(error.message);
  }
}

async function saveProvider(path, body, resultEl) {
  resultEl.textContent = "بحفظ وبجرّب...";
  try {
    const data = await api(path, {
      method: "PUT",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify(body),
    });
    if (data.check) showCheck(resultEl, data.check);
    else resultEl.textContent = "اتحفظ.";
    await loadConnections();
  } catch (error) {
    resultEl.textContent = `✗ ${error.message}`;
  }
}

async function testProvider(path, body, resultEl) {
  resultEl.textContent = "بجرّب...";
  try {
    const data = await api(path, {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify(body),
    });
    showCheck(resultEl, data);
    loadStatus();
  } catch (error) {
    resultEl.textContent = `✗ ${error.message}`;
  }
}

$("tgChange").addEventListener("click", () => {
  setSecretState("tgSaved", "tgField", false);
  $("tgToken").focus();
});
$("waChange").addEventListener("click", () => {
  setSecretState("waSaved", "waTokenField", false);
  $("waToken").focus();
});
$("tgSave").addEventListener("click", () => {
  const body = {};
  if ($("tgToken").value.trim()) body.bot_token = $("tgToken").value.trim();
  saveProvider("/settings/telegram", body, $("tgResult"));
});
$("tgTest").addEventListener("click", () => {
  const body = {};
  if ($("tgToken").value.trim()) body.bot_token = $("tgToken").value.trim();
  testProvider("/settings/telegram/test", body, $("tgResult"));
});
$("tgWebhook").addEventListener("click", async () => {
  const el = $("tgResult");
  el.textContent = "بربط...";
  try {
    const data = await api("/settings/telegram/webhook", {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({ public_url: $("tgPublicUrl").value.trim() }),
    });
    showCheck(el, data);
  } catch (error) {
    el.textContent = `✗ ${error.message}`;
  }
});
function waBody() {
  const body = {};
  if ($("waToken").value.trim()) body.access_token = $("waToken").value.trim();
  if ($("waPhone").value.trim()) body.phone_number_id = $("waPhone").value.trim();
  if ($("waSecret").value.trim()) body.app_secret = $("waSecret").value.trim();
  if ($("waVerify").value.trim()) body.verify_token = $("waVerify").value.trim();
  return body;
}
$("waSave").addEventListener("click", () =>
  saveProvider("/settings/whatsapp", waBody(), $("waResult")),
);
$("waTest").addEventListener("click", () =>
  testProvider("/settings/whatsapp/test", waBody(), $("waResult")),
);


// ---------------------------------------------------------------------
// Attachments and rings
// ---------------------------------------------------------------------

function renderAppAttachment() {
  const stage = $("appAttachmentStaged");
  const clear = $("clearAppAttachment");
  const current = state.current;
  const attachment = current?.kind === "app" && state.appAttachment?.conversationId === current.id
    ? state.appAttachment : null;
  stage.textContent = attachment?.name || "";
  stage.classList.toggle("hidden", !attachment);
  clear.classList.toggle("hidden", !attachment);
}
$("clearAppAttachment").addEventListener("click", () => {
  if (state.busy) return;
  state.appAttachment = null;
  renderAppAttachment();
  $("sendHint").textContent = "";
});

function mediaKindFor(file) {
  const type = (file.type || "").toLowerCase();
  if (type.startsWith("image/")) return "image";
  if (type.startsWith("audio/")) return "audio";
  return "document";
}

async function sendAttachment(file) {
  if (!state.current || !file || state.busy) return;

  const target = state.current;
  const kind = mediaKindFor(file);
  if (target.kind === "app" && kind === "audio") {
    showNotice("إرفاق الملفات في شات التطبيق للصور والمستندات. للصوت افتح المكالمة.");
    $("attachInput").value = "";
    return;
  }
  const form = new FormData();
  form.append("kind", kind);
  form.append("file", file, file.name || "file");

  state.busy = true;
  try {
    const uploaded = await api("/media", {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: form,
    });

    if (state.current?.id !== target.id) return;
    if (target.kind === "app") {
      state.appAttachment = { id: uploaded.id, conversationId: target.id, name: uploaded.filename || file.name };
      renderAppAttachment();
      $("sendHint").textContent = `اترفق ${uploaded.filename || file.name}. اكتب سؤالك أو اضغط إرسال.`;
      $("messageInput").focus();
      return;
    }
    // Audio and voice notes cannot carry a caption.
    const caption =
      kind === "audio" || kind === "voice"
        ? null
        : $("messageInput").value.trim() || null;

    const draft = await api(
      `/conversations/${encodeURIComponent(state.current.id)}/media-draft`,
      {
        method: "POST",
        headers: { "x-kemet-csrf": csrfToken() },
        body: JSON.stringify({ media_id: uploaded.id, caption }),
      }
    );

    await api(`/messages/${encodeURIComponent(draft.id)}/approve`, {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({ expected_payload_digest: draft.payload_digest }),
    });

    $("messageInput").value = "";
    await loadMessages(state.current.id);
    await loadConversations();
    showNotice("تمت إضافة الملف إلى قائمة الإرسال.");
  } catch (error) {
    showNotice(error.message);
  } finally {
    state.busy = false;
    $("attachInput").value = "";
  }
}

async function loadRings() {
  const banner = $("ringBanner");
  if (!state.current) {
    banner.classList.add("hidden");
    return;
  }

  try {
    const data = await api("/rings");
    const ring = (data.items || []).find(
      (item) => item.recipient_id === state.current.recipient_id
    );

    if (!ring) {
      banner.classList.add("hidden");
      banner.replaceChildren();
      return;
    }

    const text = document.createElement("span");
    text.textContent =
      `النغمة شغالة: ${ring.sent_count} من ${ring.max_repeats} · ` +
      `كل ${ring.interval_minutes} دقيقة`;

    const stop = document.createElement("button");
    stop.type = "button";
    stop.className = "link-button";
    stop.textContent = "وقّفها";
    stop.addEventListener("click", () => cancelRing(ring.id));

    banner.replaceChildren(text, stop);
    banner.classList.remove("hidden");
  } catch (error) {
    banner.classList.add("hidden");
  }
}

async function startRing(event) {
  event.preventDefault();
  if (!state.current) return;

  const message = $("ringMessage").value.trim();
  if (!message) {
    showNotice("اكتب الرسالة اللي تتقال.");
    return;
  }

  $("ringSubmit").disabled = true;
  try {
    await api("/rings", {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({
        recipient_id: state.current.recipient_id,
        message,
        interval_minutes: Number($("ringInterval").value),
        max_repeats: Number($("ringRepeats").value),
      }),
    });
    $("ringForm").classList.add("hidden");
    $("ringMessage").value = "";
    await loadRings();
    showNotice("النغمة بدأت. الموافقة دي واحدة لكل التكرارات.");
  } catch (error) {
    showNotice(error.message);
  } finally {
    $("ringSubmit").disabled = false;
  }
}

async function cancelRing(ringId) {
  try {
    await api(`/rings/${encodeURIComponent(ringId)}/cancel`, {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({}),
    });
    await loadRings();
    showNotice("النغمة اتوقفت.");
  } catch (error) {
    showNotice(error.message);
  }
}

$("attachToggle").addEventListener("click", () => $("attachInput").click());
$("attachInput").addEventListener("change", (event) => {
  const file = event.target.files && event.target.files[0];
  if (file) sendAttachment(file);
});
$("ringToggle").addEventListener("click", () => {
  const form = $("ringForm");
  form.classList.toggle("hidden");
  if (!form.classList.contains("hidden")) {
    if (!$("ringMessage").value) {
      $("ringMessage").value = $("messageInput").value.trim();
    }
    $("ringMessage").focus();
  }
});
$("ringForm").addEventListener("submit", startRing);


boot();


// ---------------------------------------------------------------------
// Today: the briefing, the system status and the brain, in one screen
// ---------------------------------------------------------------------

function showToday() {
  hideSettings();
  hideReminders();
  $("conversationPanel").classList.add("hidden");
  $("chatPanel").classList.add("hidden");
  $("todayPanel").classList.remove("hidden");
  $("backButton").classList.remove("hidden");
  state.current = null;
  $("briefingResult").textContent = "";
  loadToday();
  // كروت الثيمات عايشة في بانل «اليوم»، وكانت بتترسم بس لما الإعدادات تتفتح
  // فالبانل كان بيطلع بقسم «الشكل» فاضي.
  loadAppearance();
}

function hideToday() {
  $("todayPanel").classList.add("hidden");
}

function fillList(el, items, emptyText, build) {
  el.replaceChildren();
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = emptyText;
    el.appendChild(empty);
    return;
  }
  for (const item of items) el.appendChild(build(item));
}

function todayRow(title, detail) {
  const row = document.createElement("div");
  row.className = "conversation-item";
  const body = document.createElement("div");
  body.className = "conversation-content";
  const strong = document.createElement("strong");
  strong.textContent = title;
  const small = document.createElement("small");
  small.textContent = detail;
  small.className = "conversation-preview";
  body.append(strong, small);
  row.appendChild(body);
  return row;
}

async function loadToday() {
  try {
    const [brief, status, brain] = await Promise.all([
      api("/briefing"),
      api("/status"),
      api("/brain/status"),
    ]);
    $("todaySummary").textContent = brief.summary;
    $("todayStatus").replaceChildren(
      statusChip("الـ worker", status.worker.running, status.worker.running ? "شغال" : "واقف"),
      statusChip("الذكاء الاصطناعي", status.brain.on, status.brain.on ? "شغال" : "مقفول"),
      statusChip("تليجرام", status.telegram.connected, status.telegram.connected ? "متصل" : "مش متصل"),
      statusChip("واتساب", status.whatsapp.connected, status.whatsapp.connected ? "متصل" : "مش متصل"),
    );
    $("todayBrain").textContent = brain.enabled
      ? `الموديل: ${brain.model || "-"}`
      : "الذكاء الاصطناعي مقفول: ضيف المفتاح من الإعدادات.";
    fillList(
      $("todayReminders"),
      brief.reminders,
      "مفيش تذكيرات قريبة.",
      (item) => todayRow(item.message, item.next_fire_local || ""),
    );
    fillList(
      $("todayDrafts"),
      brief.drafts_waiting,
      "مفيش ردود مستنية.",
      (item) => todayRow(item.preview || "(فاضي)", item.provider || ""),
    );
    fillBriefingRecipients(brief.push);
  } catch (error) {
    showNotice(error.message);
  }
}

function fillBriefingRecipients(push) {
  const select = $("briefingRecipient");
  select.replaceChildren();
  for (const item of state.conversations) {
    const option = document.createElement("option");
    option.value = item.recipient_id || item.id;
    option.textContent = `${item.title || "محادثة"} (${item.provider || ""})`;
    select.appendChild(option);
  }
  $("briefingEnabled").checked = !!push.enabled;
  $("briefingAt").value = push.at || "07:30";
  if (push.recipient_id) select.value = push.recipient_id;
  if (push.last_error) {
    $("briefingResult").textContent = `آخر مرة فشل: ${push.last_error}`;
  }
}

async function saveBriefing() {
  const body = {
    enabled: $("briefingEnabled").checked,
    recipient_id: $("briefingRecipient").value || null,
    at: $("briefingAt").value || "07:30",
    timezone: "Africa/Cairo",
  };
  try {
    await api("/briefing/settings", {
      method: "PUT",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify(body),
    });
    $("briefingResult").textContent = body.enabled
      ? "اتحفظ. الملخص هيوصلك كل يوم في الميعاد."
      : "الملخص اليومي مقفول.";
  } catch (error) {
    $("briefingResult").textContent = error.message;
  }
}

$("todayButton").addEventListener("click", showToday);
$("briefingSave").addEventListener("click", saveBriefing);


// ---------------------------------------------------------------- الثيمات
// كل الثيمات متاحة، الافتراضي كليوباترا الملكي، والاختيار بيتحفظ على الحساب
// (ومحليًا كمان عشان الشاشة تفتح بالشكل الصح قبل أي طلب شبكة).
const THEME_STORAGE = "kemet.theme";
let themeCache = { themes: [], default: { palette: "cleopatra_royal", mode: "dark" } };

function themeApi() {
  return window.KemetTheme || null;
}

async function themeData(force) {
  if (!force && themeCache.themes.length) return themeCache;
  try {
    const data = await api("/appearance");
    if (data && data.themes && data.themes.length) {
      themeCache = { themes: data.themes, default: data.default || themeCache.default,
                     current: data.current || null };
      return themeCache;
    }
  } catch (err) {
    // مش مسجّل دخول أو السيرفر مش راضي: نستخدم النسخة المحلية من نفس المصدر.
  }
  try {
    const response = await fetch("/themes.fixture.json", { cache: "no-store" });
    if (response.ok) {
      const data = await response.json();
      themeCache = { themes: data.themes || [], default: data.default || themeCache.default,
                     current: null };
    }
  } catch (err) {
    // ولا حتى الملف: نكمل بالافتراضي اللي في CSS.
  }
  return themeCache;
}

function storedThemeChoice() {
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE);
    return raw ? JSON.parse(raw) : null;
  } catch (err) {
    return null;
  }
}

function rememberThemeChoice(choice) {
  try { window.localStorage.setItem(THEME_STORAGE, JSON.stringify(choice)); } catch (err) {}
}

async function applySavedTheme() {
  const lib = themeApi();
  if (!lib) return;
  const data = await themeData(false);
  const choice = storedThemeChoice();
  lib.apply(document, lib.pick(data.themes, choice, data.default));
}

function renderThemeCards(data, current) {
  const grid = $("themeGrid");
  if (!grid) return;
  grid.textContent = "";
  data.themes.forEach((theme) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "theme-card" + (
      current && current.palette === theme.palette && current.mode === theme.mode
        ? " is-active" : ""
    );
    card.setAttribute("role", "radio");
    card.setAttribute("aria-checked", card.classList.contains("is-active") ? "true" : "false");
    const swatches = document.createElement("span");
    swatches.className = "theme-swatches";
    [theme.colors.bg, theme.colors.surface, theme.colors.accent, theme.colors.fg].forEach((color) => {
      const dot = document.createElement("span");
      dot.className = "theme-swatch";
      dot.style.background = color;
      swatches.appendChild(dot);
    });
    const name = document.createElement("span");
    name.className = "theme-name";
    name.textContent = theme.label;
    card.appendChild(swatches);
    card.appendChild(name);
    card.addEventListener("click", () => chooseTheme(theme));
    grid.appendChild(card);
  });
}

async function loadAppearance() {
  const lib = themeApi();
  if (!lib) return;
  const data = await themeData(true);
  const current = data.current || storedThemeChoice() || data.default;
  lib.apply(document, lib.pick(data.themes, current, data.default));
  renderThemeCards(data, lib.pick(data.themes, current, data.default));
}

async function chooseTheme(theme) {
  const lib = themeApi();
  const result = $("appearanceResult");
  if (lib) lib.apply(document, theme);
  rememberThemeChoice({ palette: theme.palette, mode: theme.mode });
  if (result) result.textContent = "اتحفظ: " + theme.label;
  try {
    await api("/appearance", {
      method: "POST",
      body: JSON.stringify({ palette: theme.palette, mode: theme.mode })
    });
    const data = await themeData(true);
    renderThemeCards(data, theme);
  } catch (err) {
    if (result) result.textContent = "الشكل اتغير على الجهاز، لكن مش اتحفظ على حسابك.";
  }
}

applySavedTheme();

// ------------------------------------------------------------ أسلوب الرد
// الأسلوب بيتحفظ على الحساب وبيوصل للبرومبت، مش لون في الواجهة بس.
let styleCache = null;

function renderStyleOptions(data) {
  const box = $("styleOptions");
  if (!box || !data || !Array.isArray(data.styles)) return;
  styleCache = data;
  box.textContent = "";
  data.styles.forEach((option) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "style-option" + (option.key === data.style ? " is-active" : "");
    button.setAttribute("role", "radio");
    button.setAttribute("aria-checked", option.key === data.style ? "true" : "false");
    button.textContent = option.label;
    button.addEventListener("click", () => chooseStyle(option.key));
    box.appendChild(button);
  });
}

async function loadStyleOptions() {
  try {
    renderStyleOptions(await api("/persona"));
  } catch (err) {
    // مش مسجّل دخول: القسم بيفضل فاضي وبيتشال من العرض.
    const box = $("styleOptions");
    if (box) box.textContent = "";
  }
}

async function chooseStyle(key) {
  const result = $("styleResult");
  try {
    const data = await api("/persona", {
      method: "POST",
      headers: { "x-kemet-csrf": csrfToken() },
      body: JSON.stringify({ style: key }),
    });
    const label = (styleCache && styleCache.styles.find((s) => s.key === data.style) || {}).label;
    renderStyleOptions({ ...(styleCache || { styles: [] }), style: data.style });
    if (result) result.textContent = label ? "اتحفظ: " + label : "اتحفظ.";
  } catch (err) {
    if (result) result.textContent = err.message || "مش قادر أحفظ الأسلوب دلوقتي.";
  }
}

loadStyleOptions();


// ------------------------------------------------- تصدير واستيراد المحادثة
function conversationsIoStatus(message) {
  const box = $("conversationsIoResult");
  if (box) box.textContent = message;
}

function exportFileName(date) {
  const day = (date || new Date()).toISOString().slice(0, 10);
  return "kemet-conversations-" + day + ".json";
}

function exportConversations() {
  const store = localStore();
  if (!store) {
    conversationsIoStatus("مفيش محادثات للتصدير.");
    return;
  }
  const text = KemetConversations.exportJson(store);
  if (!text) {
    conversationsIoStatus("مفيش محادثات سليمة للتصدير.");
    return;
  }
  const blob = new Blob([text], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = exportFileName(new Date());
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  conversationsIoStatus("اتصدّر: " + link.download);
}

function importConversations(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const parsed = KemetConversations.importJson(String(reader.result || ""), new Date().toISOString());
    if (!parsed.ok) {
      conversationsIoStatus(parsed.verdict || "الملف مش مفهوم.");
      return;
    }
    state.localConversations = parsed.store;
    saveLocal();
    renderConversations();
    conversationsIoStatus("اتستوردت المحادثات: " + (parsed.store.items || []).length + " محادثة.");
  };
  reader.onerror = () => conversationsIoStatus("مش قادر أقرا الملف.");
  reader.readAsText(file);
}

if ($("exportConversations")) {
  $("exportConversations").addEventListener("click", exportConversations);
}
if ($("importConversationsFile")) {
  $("importConversationsFile").addEventListener("change", (event) => {
    const file = event.target.files && event.target.files[0];
    importConversations(file);
    event.target.value = "";
  });
}
