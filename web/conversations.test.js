const assert = require("assert");
const K = require("./conversations.js");

const TODAY = "2026-12-13T12:00:00";

function store() {
  return K.emptyStore(TODAY);
}

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log("✔ " + name);
}

test("المحادثة المشتركة موجودة من الأول وفوق القايمة", () => {
  const s = store();
  const first = K.sidebar(s)[0];
  assert.strictEqual(first.group, "المحادثة المشتركة");
  assert.strictEqual(first.items[0].shared, true);
});

test("التقسيم بالتواريخ: النهاردة/أمس/آخر ٧/أقدم", () => {
  const s = store();
  K.newConversation(s, "النهاردة", "2026-12-13T09:00:00");
  K.newConversation(s, "أمس", "2026-12-12T09:00:00");
  K.newConversation(s, "قبل تلات", "2026-12-10T09:00:00");
  K.newConversation(s, "قديمة", "2026-11-01T09:00:00");
  const groups = K.sidebar(s).map((g) => g.group);
  assert.deepStrictEqual(groups, K.GROUPS);
});

test("رسالة تيليجرام بتدخل المشتركة بس", () => {
  const s = store();
  const local = K.newConversation(s, "محلية", "2026-12-13T09:00:00");
  K.say(s, "user", "من تيليجرام", "2026-12-13T10:00:00", "telegram");
  assert.strictEqual(K.findConversation(s, K.SHARED_ID).messages.length, 1);
  assert.strictEqual(local.messages.length, 0);
});

test("رسالة واتساب كذلك", () => {
  const s = store();
  K.say(s, "user", "من واتساب", "2026-12-13T10:00:00", "whatsapp");
  assert.strictEqual(K.findConversation(s, K.SHARED_ID).messages[0].text, "من واتساب");
});

test("أول سؤال بيسمّي محادثة التطبيق", () => {
  const s = store();
  K.newConversation(s, null, "2026-12-13T09:00:00");
  K.say(s, "user", "إعراب الفاعل", "2026-12-13T09:05:00", "app");
  assert.strictEqual(K.findConversation(s, s.current).title, "إعراب الفاعل");
});

test("المحادثة المشتركة مابتتمسحش", () => {
  const s = store();
  assert.strictEqual(K.remove(s, K.SHARED_ID).ok, false);
});

test("المسح بيشيل المحادثة من القايمة", () => {
  const s = store();
  const c = K.newConversation(s, "هتتمسح", "2026-12-13T09:00:00");
  K.remove(s, c.id);
  const ids = K.sidebar(s).flatMap((g) => g.items.map((i) => i.id));
  assert.ok(!ids.includes(c.id));
});

test("تعديل الاسم بيرفض الاسم الفاضي", () => {
  const s = store();
  const c = K.newConversation(s, "قديم", "2026-12-13T09:00:00");
  assert.strictEqual(K.rename(s, c.id, "  ").ok, false);
  assert.strictEqual(K.rename(s, c.id, "جديد").to, "جديد");
});

test("البحث بيلاقي بالمحتوى وبيفضّل العنوان", () => {
  const s = store();
  const a = K.newConversation(s, "التمييز", "2026-12-13T09:00:00");
  const b = K.newConversation(s, "محادثة", "2026-12-13T10:00:00");
  s.current = b.id;
  K.say(s, "user", "كلام عن التمييز", "2026-12-13T10:10:00", "app");
  assert.strictEqual(K.search(s, "التمييز")[0].id, a.id);
});

test("الشريط يمين في العربي وشمال في الإنجليزي", () => {
  assert.strictEqual(K.layout("ar").side, "يمين");
  assert.strictEqual(K.layout("en").side, "شمال");
});

test("الموبايل Drawer تحت ٧٢٠ بكسل", () => {
  assert.strictEqual(K.layout("ar", 430).drawer, true);
  assert.strictEqual(K.layout("ar", 1200).drawer, false);
});

test("الحفظ والتحميل من التخزين المحلي", () => {
  const mem = {
    data: {},
    getItem(k) { return this.data[k] || null; },
    setItem(k, v) { this.data[k] = v; }
  };
  const s = store();
  K.newConversation(s, "محفوظة", "2026-12-13T09:00:00");
  K.save(mem, s);
  const back = K.load(mem, TODAY);
  assert.strictEqual(back.items.filter((c) => c.title === "محفوظة").length, 1);
});

test("الملف التالف بيرجع مخزن فاضي مش كراش", () => {
  const mem = { getItem() { return "{{{"; }, setItem() {} };
  const back = K.load(mem, TODAY);
  assert.strictEqual(back.items.length, 1);
});

test("التصدير والاستيراد", () => {
  const s = store();
  K.newConversation(s, "للتصدير", "2026-12-13T09:00:00");
  const out = K.importJson(K.exportJson(s), TODAY);
  assert.strictEqual(out.ok, true);
  assert.ok(out.store.items.some((c) => c.title === "للتصدير"));
  assert.strictEqual(K.importJson("مش JSON", TODAY).ok, false);
});

console.log("\n" + passed + " ناجح");

test("التصدير بيرفض أي حاجة مش مخزن محادثات", () => {
  assert.strictEqual(K.exportJson({ ok: false, verdict: "خطأ" }), null);
  assert.strictEqual(K.exportJson(null), null);
  assert.strictEqual(K.exportJson({ items: "مش قايمة" }), null);
});

test("دورة تصدير واستيراد كاملة بترجع نفس المحادثات", () => {
  const today = "2026-12-14T10:00:00.000Z";
  let store = K.emptyStore(today);
  assert.strictEqual(K.say(store, "user", "ازيك يا كيميت", today, "whatsapp").ok, true);
  assert.strictEqual(K.say(store, "agent", "أهلا يا أحمد", today, "whatsapp").ok, true);

  const text = K.exportJson(store);
  assert.ok(text && text.length > 20);

  const back = K.importJson(text, today);
  assert.strictEqual(back.ok, true);
  assert.strictEqual(back.store.items.length, store.items.length);
  assert.strictEqual(back.store.items[0].messages.length, 2);
  assert.strictEqual(back.store.items[0].messages[1].text, "أهلا يا أحمد");
});

test("ملف غلط بيرجع رسالة عربية مفهومة", () => {
  assert.strictEqual(K.importJson("مش JSON", "2026-12-14T10:00:00.000Z").ok, false);
  assert.ok(K.importJson("مش JSON", "2026-12-14T10:00:00.000Z").verdict.includes("JSON"));
});
