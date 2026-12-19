const assert = require("assert");
const T = require("./tasks.js");

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log("✔ " + name);
}

test("الانتقالات زي جدول السيرفر", () => {
  assert.deepStrictEqual(
    T.actions("new").map((a) => a.status),
    ["active", "dropped"]
  );
  assert.deepStrictEqual(
    T.actions("done").map((a) => a.status),
    ["active"]
  );
});

test("الحالة الممنوعة مش بتظهر كزرار", () => {
  const labels = T.actions("new").map((a) => a.label);
  assert.ok(!labels.includes("خلّصت"));
});

test("مهمة من غير وقت بتقول من غير وقت", () => {
  assert.strictEqual(T.timeLabel(null), "من غير وقت");
  assert.strictEqual(T.timeLabel("مش تاريخ"), "من غير وقت");
});

test("المجموعات بتقرا من رد السيرفر بترتيبها", () => {
  const payload = {
    groups: {
      today: [{ id: "1" }],
      week: [],
      no_due: [{ id: "2" }],
      done: [],
      all: [{ id: "1" }, { id: "2" }]
    }
  };
  const sections = T.sections(payload);
  assert.deepStrictEqual(
    sections.map((s) => s.key),
    ["today", "no_due", "all"]
  );
});

test("العدادات من نفس البيانات", () => {
  const payload = { groups: { today: [{}, {}], week: [{}], no_due: [], done: [], all: [{}, {}, {}] } };
  assert.deepStrictEqual(T.counts(payload), {
    today: 2,
    week: 1,
    no_due: 0,
    done: 0,
    all: 3
  });
});

test("حالة مش معروفة بتترجع زي ما هي بدل ما تختفي", () => {
  assert.strictEqual(T.statusLabel("weird"), "weird");
  assert.deepStrictEqual(T.actions("weird"), []);
});

console.log("\n" + passed + " اختبار ناجح");

test("كل المجموعات فاضية = مفيش أقسام تتعرض", () => {
  const empty = { groups: { today: [], week: [], no_due: [], done: [], all: [] } };
  assert.deepStrictEqual(T.sections(empty), []);
  assert.deepStrictEqual(T.counts(empty), { today: 0, week: 0, no_due: 0, done: 0, all: 0 });
});

test("حساب كله مهام مكتملة مش بيتقال عليه مفيش مهام", () => {
  const doneOnly = { groups: { today: [], week: [], no_due: [], done: [{ id: "1" }], all: [{ id: "1" }] } };
  assert.strictEqual(T.hasAny(doneOnly), true);
  // «كل المهام» بتيجي معاهم لما تكون مليانة، والشاشة بتعرضها في تاب تاني.
  assert.deepStrictEqual(T.sections(doneOnly).map((s) => s.key), ["done", "all"]);
});

test("مفيش مهام خالص = مفيش حاجة تتعرض", () => {
  const empty = { groups: { today: [], week: [], no_due: [], done: [], all: [] } };
  assert.strictEqual(T.hasAny(empty), false);
  assert.deepStrictEqual(T.sections(empty), []);
});
