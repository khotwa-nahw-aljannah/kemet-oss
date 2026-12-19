/* الثيمات: منطق صافي بلا DOM، عشان يتختبر بـnode.
   الألوان بتيجي من /api/appearance (مصدرها kemet_ext/appearance.py)،
   والملف ده بيحوّلها لمتغيرات CSS وبيتحقق من التباين. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.KemetTheme = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var VARS = { bg: "--bg", fg: "--fg", accent: "--accent", surface: "--surface" };

  function parseKey(key) {
    var parts = String(key || "").split("-");
    if (parts.length < 2) return null;
    var mode = parts.pop();
    var palette = parts.join("-");
    if (mode !== "light" && mode !== "dark") return null;
    return { palette: palette, mode: mode };
  }

  function find(themes, palette, mode) {
    for (var i = 0; i < (themes || []).length; i++) {
      if (themes[i].palette === palette && themes[i].mode === mode) return themes[i];
    }
    return null;
  }

  function pick(themes, current, fallback) {
    var chosen = find(themes, current && current.palette, current && current.mode);
    if (chosen) return chosen;
    var safe = find(themes, fallback && fallback.palette, fallback && fallback.mode);
    return safe || (themes && themes[0]) || null;
  }

  function cssVars(theme) {
    var colors = (theme && theme.colors) || {};
    var out = {};
    for (var name in VARS) {
      if (Object.prototype.hasOwnProperty.call(VARS, name) && colors[name]) {
        out[VARS[name]] = colors[name];
      }
    }
    return out;
  }

  function apply(doc, theme) {
    var vars = cssVars(theme);
    var style = doc.documentElement.style;
    for (var name in vars) style.setProperty(name, vars[name]);
    // الوضع بيفرق في عناصر المتصفح الأصلية (سكرول بار، حقول، تحديد).
    doc.documentElement.setAttribute("data-theme", theme ? theme.key : "");
    doc.documentElement.style.colorScheme = theme && theme.mode === "light" ? "light" : "dark";
    return vars;
  }

  function channel(value) {
    var n = parseInt(value, 16) / 255;
    return n <= 0.03928 ? n / 12.92 : Math.pow((n + 0.055) / 1.055, 2.4);
  }

  function luminance(hex) {
    var clean = String(hex || "").replace("#", "");
    if (clean.length === 3) clean = clean[0] + clean[0] + clean[1] + clean[1] + clean[2] + clean[2];
    if (clean.length !== 6) return null;
    return 0.2126 * channel(clean.slice(0, 2)) +
      0.7152 * channel(clean.slice(2, 4)) +
      0.0722 * channel(clean.slice(4, 6));
  }

  function contrastRatio(a, b) {
    var la = luminance(a), lb = luminance(b);
    if (la === null || lb === null) return 0;
    var light = Math.max(la, lb), dark = Math.min(la, lb);
    return Math.round(((light + 0.05) / (dark + 0.05)) * 100) / 100;
  }

  var MIN_TEXT = 4.5;   // WCAG AA للنص العادي

  function readability(theme) {
    var colors = (theme && theme.colors) || {};
    return {
      text: contrastRatio(colors.fg, colors.bg),
      onSurface: contrastRatio(colors.fg, colors.surface),
      accent: contrastRatio(colors.accent, colors.bg)
    };
  }

  function isReadable(theme) {
    var r = readability(theme);
    return r.text >= MIN_TEXT && r.onSurface >= MIN_TEXT;
  }

  return {
    VARS: VARS,
    MIN_TEXT: MIN_TEXT,
    parseKey: parseKey,
    find: find,
    pick: pick,
    cssVars: cssVars,
    apply: apply,
    luminance: luminance,
    contrastRatio: contrastRatio,
    readability: readability,
    isReadable: isReadable
  };
});
