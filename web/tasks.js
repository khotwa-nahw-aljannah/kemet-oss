/* شاشة المهام: منطق صافي بلا DOM، عشان الاختبار يشتغل بـnode.
   القراءة من /api/tasks بس، والانتقالات المسموحة من نفس جدول السيرفر. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.KemetTasks = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var GROUPS = [
    { key: "today", label: "النهاردة" },
    { key: "week", label: "بكرة والأسبوع" },
    { key: "no_due", label: "بلا وقت" },
    { key: "done", label: "خلصت" },
    { key: "all", label: "كل المهام" }
  ];

  // نفس TRANSITIONS في kemet_ext/tasks.py
  var TRANSITIONS = {
    new: ["active", "dropped"],
    active: ["blocked", "done", "dropped"],
    blocked: ["active", "dropped"],
    done: ["active"],
    dropped: ["new"]
  };

  var ACTION = {
    active: "ابدأ",
    blocked: "اتعطّلت",
    done: "خلّصت",
    dropped: "شطب",
    new: "رجّعها"
  };

  var STATUS_LABEL = {
    new: "جديدة",
    active: "شغالة",
    blocked: "متعطّلة",
    done: "خلصت",
    dropped: "مشطوبة"
  };

  function actions(status) {
    return (TRANSITIONS[status] || []).map(function (next) {
      return { status: next, label: ACTION[next] || next };
    });
  }

  function statusLabel(status) {
    return STATUS_LABEL[status] || status;
  }

  function timeLabel(iso) {
    if (!iso) return "من غير وقت";
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "من غير وقت";
    return d.toLocaleString("ar-EG", {
      weekday: "short",
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit"
    });
  }

  function sections(payload) {
    var groups = (payload && payload.groups) || {};
    var out = [];
    for (var i = 0; i < GROUPS.length; i++) {
      var group = GROUPS[i];
      var items = groups[group.key] || [];
      // المجموعة الفاضية مش بتظهر: عنوان من غير مهام تحته ضوضاء،
      // والشاشة الفاضية كلها ليها حالة واحدة من `counts`.
      if (!items.length) continue;
      out.push({ key: group.key, label: group.label, items: items });
    }
    return out;
  }

  function hasAny(payload) {
    // المهمة اللي خلصت مهمة برضه: لو الحساب كله مهام مكتملة، الشاشة
    // ماينفعش تقول «مفيش مهام» وتخفيها.
    var c = counts(payload);
    return c.today + c.week + c.no_due + c.done > 0;
  }

  function counts(payload) {
    var groups = (payload && payload.groups) || {};
    var out = {};
    for (var i = 0; i < GROUPS.length; i++) {
      out[GROUPS[i].key] = (groups[GROUPS[i].key] || []).length;
    }
    return out;
  }

  return {
    GROUPS: GROUPS,
    actions: actions,
    statusLabel: statusLabel,
    timeLabel: timeLabel,
    sections: sections,
    counts: counts,
    hasAny: hasAny
  };
});
