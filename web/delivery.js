/* سطر التسليم: بيقول الرد وصل على أنهي سطح، وأنهي واحد مستني.
   منطق صافي بلا DOM، عشان الاختبار يشتغل بـnode من غير متصفح. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.KemetDelivery = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var ORDER = ["app", "telegram", "whatsapp"];
  var NAME = { app: "التطبيق", telegram: "تيليجرام", whatsapp: "واتساب" };
  var DELIVERED = { written: 1, drafted: 1, approved: 1, sent: 1 };

  function surfaces(note) {
    if (!note || typeof note !== "object") return [];
    var out = [];
    for (var i = 0; i < ORDER.length; i++) {
      var key = ORDER[i];
      var state = note[key];
      if (!state) continue;
      if (DELIVERED[state]) out.push({ key: key, label: NAME[key], waiting: false });
      else if (key === "whatsapp" && state === "window_closed")
        out.push({ key: key, label: NAME[key] + " (مستني رسالة منك)", waiting: true });
    }
    return out;
  }

  function line(note) {
    var items = surfaces(note);
    if (!items.length) return "";
    return (
      "اتسلّم على: " +
      items
        .map(function (item) {
          return item.label;
        })
        .join(" · ")
    );
  }

  return { surfaces: surfaces, line: line };
});
