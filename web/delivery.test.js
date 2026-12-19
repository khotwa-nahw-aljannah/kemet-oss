const assert = require("assert");
const D = require("./delivery.js");

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log("✔ " + name);
}

test("السطر بيذكر التلات أسطح لما كلهم وصلوا", () => {
  const note = { app: "approved", telegram: "drafted", whatsapp: "sent" };
  assert.strictEqual(D.line(note), "اتسلّم على: التطبيق · تيليجرام · واتساب");
});

test("واتساب المقفول بيظهر مستني مش مبعت", () => {
  const note = { app: "written", telegram: "drafted", whatsapp: "window_closed" };
  assert.ok(D.line(note).includes("واتساب (مستني رسالة منك)"));
});

test("مفيش ملاحظة = مفيش سطر", () => {
  assert.strictEqual(D.line(null), "");
  assert.strictEqual(D.line({}), "");
  assert.strictEqual(D.line(undefined), "");
});

test("السطح الفاشل مش بيتحسب إنه وصل", () => {
  const note = { app: "written", telegram: "failed" };
  assert.strictEqual(D.line(note), "اتسلّم على: التطبيق");
});

test("الترتيب ثابت: التطبيق ثم تيليجرام ثم واتساب", () => {
  const note = { whatsapp: "sent", telegram: "sent", app: "written" };
  assert.deepStrictEqual(
    D.surfaces(note).map((s) => s.key),
    ["app", "telegram", "whatsapp"]
  );
});

console.log("\n" + passed + " اختبار ناجح");
