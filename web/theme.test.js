/* اختبارات الثيمات: التباين، الافتراضي، والتطبيق على متغيرات CSS. */
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const T = require("./theme.js");

const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, "themes.fixture.json"), "utf8"));
const themes = fixture.themes;
let passed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log("✔ " + name); }
  catch (err) { console.error("✘ " + name + "\n  " + err.message); process.exitCode = 1; }
}

test("الـ١٤ ثيم موجودين", () => {
  assert.strictEqual(themes.length, 14);
  assert.strictEqual(new Set(themes.map((t) => t.key)).size, 14);
});

test("الافتراضي كليوباترا الملكي", () => {
  assert.deepStrictEqual(fixture.default, { palette: "cleopatra_royal", mode: "dark" });
  const chosen = T.pick(themes, null, fixture.default);
  assert.strictEqual(chosen.key, "cleopatra_royal-dark");
});

test("كل ثيم يعدّي تباين AA للنص", () => {
  const bad = themes.filter((t) => !T.isReadable(t)).map((t) => {
    const r = T.readability(t);
    return `${t.key}: text=${r.text} surface=${r.onSurface}`;
  });
  assert.deepStrictEqual(bad, []);
});

test("اختيار محفوظ مش معروف بيرجع للافتراضي بدل ما يكسر", () => {
  const chosen = T.pick(themes, { palette: "rainbow", mode: "neon" }, fixture.default);
  assert.strictEqual(chosen.key, "cleopatra_royal-dark");
});

test("مفتاح الثيم بيتفك لباليت ووضع", () => {
  assert.deepStrictEqual(T.parseKey("cleopatra_royal-light"), {
    palette: "cleopatra_royal", mode: "light"
  });
  assert.strictEqual(T.parseKey("cleopatra"), null);
  assert.strictEqual(T.parseKey("nile-neon"), null);
});

test("التطبيق بيحط المتغيرات الأربعة على الجذر", () => {
  const set = {};
  const doc = {
    documentElement: {
      style: { setProperty: (k, v) => { set[k] = v; }, colorScheme: "" },
      setAttribute: () => {}
    }
  };
  const theme = T.find(themes, "cleopatra_sun", "light");
  T.apply(doc, theme);
  assert.deepStrictEqual(set, {
    "--bg": theme.colors.bg,
    "--fg": theme.colors.fg,
    "--accent": theme.colors.accent,
    "--surface": theme.colors.surface
  });
});

test("نسبة التباين بتحسب صح على الأبيض والأسود", () => {
  assert.strictEqual(T.contrastRatio("#000000", "#ffffff"), 21);
  assert.strictEqual(T.contrastRatio("#ffffff", "#ffffff"), 1);
});

console.log("\n" + passed + " اختبار ناجح");
