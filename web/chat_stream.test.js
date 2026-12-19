/* اختبارات قراءة الرد المتدفّق بلا شبكة. */
const assert = require("node:assert");
const S = require("./chat_stream.js");

let passed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log("✔ " + name); }
  catch (err) { console.error("✘ " + name + "\n  " + err.message); process.exitCode = 1; }
}

function readerFrom(chunks) {
  let i = 0;
  return {
    read: async () => (i < chunks.length
      ? { done: false, value: new TextEncoder().encode(chunks[i++]) }
      : { done: true, value: undefined })
  };
}

test("إطار نص بيرجّع الجزء", () => {
  assert.deepStrictEqual(S.parseFrame('data: {"delta": "أهلا"}'), { delta: "أهلا" });
});

test("علامة النهاية بتتقري", () => {
  assert.deepStrictEqual(S.parseFrame("data: [DONE]"), { done: true });
});

test("التعليقات والأسطر الفاضية بتتجاهل", () => {
  assert.strictEqual(S.parseFrame(": ping"), null);
  assert.strictEqual(S.parseFrame(""), null);
  assert.strictEqual(S.parseFrame("data: {}"), null);
});

test("القراءة بتجمع الأجزاء بالترتيب وبتقول خلص", async () => {
  const reader = readerFrom([
    'data: {"delta": "الاثنين"}\n\n',
    'data: {"delta": " الساعة"}\n\n',
    "data: [DONE]\n\n"
  ]);
  const deltas = [];
  const result = await S.read(reader, { onDelta: (d) => deltas.push(d) });
  assert.deepStrictEqual(deltas, ["الاثنين", " الساعة"]);
  assert.strictEqual(result.text, "الاثنين الساعة");
  assert.strictEqual(result.done, true);
});

test("إطار متقطع على دفعتين بيتجمع صح", async () => {
  const reader = readerFrom(['data: {"del', 'ta": "مرحبا"}\n\n']);
  const result = await S.read(reader, {});
  assert.strictEqual(result.text, "مرحبا");
});

test("ستريم بيقطع من غير [DONE] بيترجع نصه وبيكمّل", async () => {
  const reader = readerFrom(['data: {"delta": "نص"}\n\n']);
  const result = await S.read(reader, {});
  assert.strictEqual(result.text, "نص");
  assert.strictEqual(result.done, false);
});

test("الوقف بيقطع الطلب من غير ما يضيع اللي نزل", async () => {
  const controller = new AbortController();
  const reader = readerFrom(['data: {"delta": "أول"}\n\n']);
  controller.abort();
  const result = await S.read(reader, { signal: controller.signal });
  assert.strictEqual(result.text, "أول");
});

console.log("\n" + passed + " اختبار ناجح");

// إطارات الحالة بتوصل للواجهة: الواجهة لازم تعرف إذا اتخزنت مسودة ولا لأ.
(async () => {
  const frames = [
    'data: {"status": "drafting"}\n\n',
    'data: {"delta": "الرد الآلي مش مضبوط"}\n\n',
    'data: {"status": "disabled", "done": true}\n\n',
    'data: [DONE]\n\n'
  ];
  const seen = [];
  try {
    const result = await S.read(readerFrom(frames), { onStatus: (s) => seen.push(s) });
    assert.deepStrictEqual(seen, ["drafting", "disabled"]);
    assert.strictEqual(result.status, "disabled");
    assert.strictEqual(result.text, "الرد الآلي مش مضبوط");
    assert.strictEqual(result.done, true);
    passed++;
    console.log("✔ إطارات الحالة (drafting/disabled) بتوصل للواجهة");
  } catch (err) {
    console.error("✘ إطارات الحالة\n  " + err.message);
    process.exitCode = 1;
  }
})();

// إطار التصحيح: لازم يوصل للواجهة عشان تشطب الرقم اللي مالوش مصدر.
function streamOf(lines) {
  var encoder = new TextEncoder();
  var queue = lines.map(function (line) { return encoder.encode(line); });
  return {
    read: async function () {
      if (!queue.length) return { done: true, value: undefined };
      return { done: false, value: queue.shift() };
    }
  };
}

(async function () {
  var seen = [];
  var result = await S.read(
    streamOf([
      'data: {"delta": "الاشتراك ٤٩٩ جنيه"}\n\n',
      'data: {"correction": {"text": "مش متأكد", "struck": ["٤٩٩"], "note": "الرقم ده مش متأكد منه"}}\n\n',
      'data: {"status": "done", "done": true}\n\n',
      'data: [DONE]\n\n'
    ]),
    { onDelta: function () {}, onCorrection: function (c) { seen.push(c); } }
  );
  test("إطار التصحيح بيوصل للواجهة والنص الأصلي بيفضل زي ما نزل", function () {
    assert.strictEqual(seen.length, 1);
    assert.deepStrictEqual(seen[0].struck, ["٤٩٩"]);
    assert.strictEqual(result.correction.note, "الرقم ده مش متأكد منه");
    assert.strictEqual(result.text, "الاشتراك ٤٩٩ جنيه");
  });
})();
