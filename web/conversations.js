/* منطق قايمة المحادثات: مجموعات بالتواريخ، محادثة مشتركة مثبتة فوق، بحث،
   تعديل اسم، مسح، وتخزين محلي. مفيش DOM هنا — الواجهة بتنادي الدوال دي بس. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.KemetConversations = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var SHARED_ID = "conv-shared";
  var SHARED_TITLE = "المحادثة المشتركة";
  var DRAWER_BREAKPOINT = 720;
  var GROUPS = ["المحادثة المشتركة", "النهاردة", "أمس", "آخر ٧ أيام", "أقدم"];
  var STORE_KEY = "kemet.conversations.v1";

  function dayOf(iso) {
    var d = new Date(String(iso || ""));
    return isNaN(d.getTime()) ? null : d;
  }

  function startOfDay(d) {
    return new Date(d.getFullYear(), d.getMonth(), d.getDate());
  }

  function groupOf(conversation, todayIso) {
    if (conversation && conversation.id === SHARED_ID) return GROUPS[0];
    var when = dayOf(conversation && conversation.last_at);
    var today = dayOf(todayIso) || new Date();
    if (!when) return GROUPS[4];
    var gap = Math.round((startOfDay(today) - startOfDay(when)) / 86400000);
    if (gap <= 0) return GROUPS[1];
    if (gap === 1) return GROUPS[2];
    if (gap <= 7) return GROUPS[3];
    return GROUPS[4];
  }

  function clockOf(iso) {
    var d = dayOf(iso);
    if (!d) return "";
    return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
  }

  function emptyStore(todayIso) {
    return {
      today: todayIso,
      current: null,
      items: [{
        id: SHARED_ID, title: SHARED_TITLE, created: todayIso, last_at: todayIso,
        shared: true, channels: ["telegram", "whatsapp", "app"], messages: []
      }]
    };
  }

  function sidebar(store) {
    var items = (store.items || []).filter(function (c) { return !c.deleted; });
    var out = [];
    GROUPS.forEach(function (name) {
      var group = items.filter(function (c) { return groupOf(c, store.today) === name; });
      group.sort(function (a, b) { return String(b.last_at).localeCompare(String(a.last_at)); });
      if (!group.length) return;
      out.push({
        group: name,
        items: group.map(function (c) {
          var last = (c.messages && c.messages.length)
            ? c.messages[c.messages.length - 1].text : "";
          return {
            id: c.id, title: c.title, last: last, time: clockOf(c.last_at),
            active: c.id === store.current, shared: !!c.shared,
            channels: c.shared ? ["telegram", "whatsapp", "app"] : ["app"]
          };
        })
      });
    });
    return out;
  }

  function newConversation(store, title, nowIso) {
    var id = "conv-" + Math.random().toString(36).slice(2, 12);
    var conv = {
      id: id, title: title || "محادثة جديدة", created: nowIso, last_at: nowIso,
      shared: false, channels: ["app"], messages: []
    };
    store.items.push(conv);
    store.current = id;
    return conv;
  }

  function findConversation(store, id) {
    return (store.items || []).filter(function (c) { return c.id === id && !c.deleted; })[0] || null;
  }

  function say(store, who, text, nowIso, channel) {
    var target;
    if (channel === "telegram" || channel === "whatsapp") {
      target = findConversation(store, SHARED_ID);
    } else {
      target = findConversation(store, store.current);
    }
    if (!target) return { ok: false, verdict: "مفيش محادثة مفتوحة — اعمل محادثة جديدة الأول" };
    target.messages.push({ who: who, text: String(text), at: nowIso });
    target.last_at = nowIso;
    if (!target.shared && target.title === "محادثة جديدة" && who === "user") {
      target.title = String(text).trim().slice(0, 60) || target.title;
    }
    return { ok: true, conversation: target, title: target.title };
  }

  function rename(store, id, title) {
    var conv = findConversation(store, id);
    var clean = String(title || "").trim();
    if (!conv) return { ok: false, verdict: "المحادثة مش موجودة" };
    if (!clean) return { ok: false, verdict: "الاسم الفاضي مرفوض" };
    var from = conv.title;
    conv.title = clean.slice(0, 60);
    return { ok: true, from: from, to: conv.title };
  }

  function remove(store, id) {
    var conv = findConversation(store, id);
    if (!conv) return { ok: false, verdict: "المحادثة مش موجودة" };
    if (conv.shared) return { ok: false, verdict: "المحادثة المشتركة مابتتمسحش" };
    conv.deleted = true;
    if (store.current === id) store.current = null;
    return { ok: true };
  }

  function search(store, query) {
    var q = String(query || "").trim();
    if (!q) return [];
    var hits = [];
    (store.items || []).forEach(function (c) {
      if (c.deleted) return;
      var inTitle = c.title.indexOf(q) >= 0;
      var matches = (c.messages || []).filter(function (m) {
        return String(m.text).indexOf(q) >= 0;
      }).length;
      if (inTitle || matches) {
        hits.push({ id: c.id, title: c.title, in_title: inTitle, matches: matches });
      }
    });
    hits.sort(function (a, b) {
      return (b.in_title - a.in_title) || (b.matches - a.matches);
    });
    return hits;
  }

  function layout(lang, width) {
    var rtl = /^(ar|he|fa|ur)/i.test(String(lang || ""));
    return {
      rtl: rtl, side: rtl ? "يمين" : "شمال",
      drawer: Number(width) < DRAWER_BREAKPOINT
    };
  }

  function save(storage, store) {
    storage.setItem(STORE_KEY, JSON.stringify(store));
    return store;
  }

  function load(storage, todayIso) {
    try {
      var raw = storage.getItem(STORE_KEY);
      if (!raw) return emptyStore(todayIso);
      var parsed = JSON.parse(raw);
      if (!parsed || !Array.isArray(parsed.items)) return emptyStore(todayIso);
      parsed.today = todayIso;
      if (!findConversation(parsed, SHARED_ID)) {
        parsed.items.unshift(emptyStore(todayIso).items[0]);
      }
      return parsed;
    } catch (err) {
      return emptyStore(todayIso);
    }
  }

  function exportJson(store) {
    // مش أي حاجة ليها items تتحسب مخزن: نتيجة خطأ زي {ok:false} كانت بتتصدّر
    // كأنها محادثات، والملف اللي بينزل يبقى تالف.
    if (!store || typeof store !== "object" || !Array.isArray(store.items)) return null;
    return JSON.stringify(store, null, 2);
  }

  function importJson(text, todayIso) {
    try {
      var parsed = JSON.parse(text);
      if (!parsed || !Array.isArray(parsed.items)) return { ok: false, verdict: "الملف مش قايمة محادثات" };
      parsed.today = todayIso;
      return { ok: true, store: parsed };
    } catch (err) {
      return { ok: false, verdict: "الملف مش JSON صالح" };
    }
  }

  return {
    SHARED_ID: SHARED_ID, SHARED_TITLE: SHARED_TITLE, GROUPS: GROUPS,
    DRAWER_BREAKPOINT: DRAWER_BREAKPOINT, STORE_KEY: STORE_KEY,
    groupOf: groupOf, clockOf: clockOf, emptyStore: emptyStore, sidebar: sidebar,
    newConversation: newConversation, findConversation: findConversation, say: say,
    rename: rename, remove: remove, search: search, layout: layout,
    save: save, load: load, exportJson: exportJson, importJson: importJson
  };
});
