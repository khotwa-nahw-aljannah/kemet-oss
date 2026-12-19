"""مراجع تفسير الرسم الحيوي (حصاد ChatGPT #2563).

المشكلة: الموديل بيستنتج علاقة من رسم بياني من غير ما يقرأ المحاور صح: يخلط
المحورين، أو يقرأ قيمة عند نقطة مش موجودة، أو يقول «طردية» والبيانات عكسية،
أو ياخد وحدة غلط. الحل: المحاور والبيانات صريحة، والحكم من الأرقام.
"""
from __future__ import annotations

from dataclasses import dataclass, field

TREND_WORDS = {
    "طردي": "طردي", "طردية": "طردي", "يزيد": "طردي", "بيزيد": "طردي",
    "عكسي": "عكسي", "عكسية": "عكسي", "يقل": "عكسي", "بيقل": "عكسي",
    "ثابت": "ثابت", "ثابتة": "ثابت",
}


class GraphError(ValueError):
    """بيانات الرسم ناقصة أو مش مفهومة."""


@dataclass(frozen=True)
class Axes:
    x_label: str
    y_label: str
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    x_unit: str = ""
    y_unit: str = ""
    points: tuple = field(default_factory=tuple)

    def sorted_points(self) -> list:
        return sorted((float(x), float(y)) for x, y in self.points)


def build(payload: dict) -> Axes:
    """محاور من dict — أي نقص بيترفض صريح."""
    try:
        axes = Axes(
            x_label=str(payload.get("x_label") or "").strip(),
            y_label=str(payload.get("y_label") or "").strip(),
            x_min=float(payload["x_min"]), x_max=float(payload["x_max"]),
            y_min=float(payload["y_min"]), y_max=float(payload["y_max"]),
            x_unit=str(payload.get("x_unit") or "").strip(),
            y_unit=str(payload.get("y_unit") or "").strip(),
            points=tuple((float(x), float(y)) for x, y in (payload.get("points") or [])),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise GraphError(f"بيانات المحاور ناقصة أو مش أرقام: {exc}") from exc
    if not axes.x_label or not axes.y_label:
        raise GraphError("المحورين لازم يكون لهم اسم — القراءة من غير اسم = تخمين")
    if axes.x_max <= axes.x_min or axes.y_max <= axes.y_min:
        raise GraphError("مدى المحور لازم يكون تصاعدي")
    return axes


def describe(axes: Axes) -> str:
    xu = f" ({axes.x_unit})" if axes.x_unit else ""
    yu = f" ({axes.y_unit})" if axes.y_unit else ""
    return (f"المحور الأفقي: {axes.x_label}{xu} من {axes.x_min:g} لـ{axes.x_max:g} · "
            f"المحور الرأسي: {axes.y_label}{yu} من {axes.y_min:g} لـ{axes.y_max:g} · "
            f"{len(axes.points)} نقطة")


def trend(axes: Axes) -> str:
    points = axes.sorted_points()
    if len(points) < 2:
        raise GraphError("محتاج نقطتين على الأقل لاستنتاج الاتجاه")
    deltas = [points[i + 1][1] - points[i][1] for i in range(len(points) - 1)]
    if all(abs(value) < 1e-9 for value in deltas):
        return "ثابت"
    if all(value > 0 for value in deltas):
        return "طردي"
    if all(value < 0 for value in deltas):
        return "عكسي"
    return "متغير"


def value_at(axes: Axes, x: float) -> float:
    """قراءة قيمة من النقاط (استكمال خطي) — أو رفض لو بره المدى."""
    if x < axes.x_min or x > axes.x_max:
        raise GraphError(f"النقطة x={x:g} بره مدى المحور ({axes.x_min:g} لـ{axes.x_max:g})")
    points = axes.sorted_points()
    for px, py in points:
        if abs(px - x) < 1e-9:
            return py
    for index in range(len(points) - 1):
        x1, y1 = points[index]
        x2, y2 = points[index + 1]
        if x1 < x < x2:
            ratio = (x - x1) / (x2 - x1)
            return y1 + ratio * (y2 - y1)
    raise GraphError("مفيش نقاط حوالين القيمة المطلوبة — القراءة مش موثوقة")


def check(axes: Axes, claim: dict) -> dict:
    """الحكم على ادعاء الموديل عن الرسم."""
    kind = str((claim or {}).get("type") or "").strip().lower()
    if kind in ("trend", "اتجاه"):
        wanted = TREND_WORDS.get(str(claim.get("direction") or "").strip())
        if not wanted:
            raise GraphError("اتجاه غير مفهوم — استخدم طردي/عكسي/ثابت")
        actual = trend(axes)
        ok = actual == wanted
        return {"ok": ok, "actual": actual, "claimed": wanted,
                "text": (f"الاتجاه في البيانات {actual} — الادعاء {wanted}." +
                         ("" if ok else " الادعاء مش مطابق للرسم."))}
    if kind in ("value", "قيمة"):
        unit = str(claim.get("unit") or "").strip()
        if unit and axes.y_unit and unit != axes.y_unit:
            return {"ok": False, "actual_unit": axes.y_unit, "claimed_unit": unit,
                    "text": (f"الوحدة على المحور الرأسي «{axes.y_unit}» مش «{unit}» — "
                             f"الرقم ده مش من المحور.")}
        x = float(claim.get("x"))
        claimed_y = float(claim.get("y"))
        actual_y = value_at(axes, x)
        tolerance = max(0.02 * (axes.y_max - axes.y_min), 1e-9)
        ok = abs(actual_y - claimed_y) <= tolerance
        return {"ok": ok, "actual": round(actual_y, 4), "claimed": claimed_y,
                "text": (f"عند {axes.x_label}={x:g} القيمة من الرسم ≈ {actual_y:.4g}"
                         f"{(' ' + axes.y_unit) if axes.y_unit else ''}"
                         + ("" if ok else f" — الادعاء {claimed_y:g} مش مطابق."))}
    if kind in ("axes", "محاور"):
        used_x = str(claim.get("x_label") or "").strip()
        used_y = str(claim.get("y_label") or "").strip()
        problems = []
        if used_x and used_x != axes.x_label:
            problems.append(f"المحور الأفقي اسمه «{axes.x_label}» مش «{used_x}»")
        if used_y and used_y != axes.y_label:
            problems.append(f"المحور الرأسي اسمه «{axes.y_label}» مش «{used_y}»")
        return {"ok": not problems, "text": "المحاور متطابقة." if not problems
                else " · ".join(problems)}
    raise GraphError("نوع الادعاء لازم يكون trend أو value أو axes")
