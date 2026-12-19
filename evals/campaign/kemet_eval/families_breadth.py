"""Breadth families, judged in-process with expectations written here.

The expectations come from grammar, chemistry and arithmetic, not from KEMET's
own tables: a test that reads its answer off the code under test measures nothing.
Pure families (irab, chem, normalize, sanity) run thousands per second; the
network families are small and paced because they call public APIs.
"""
from __future__ import annotations
import random, re
from collections import Counter

# ---------------------------------------------------------------- إعراب
# Standard Arabic grammar: role -> the case it must carry.
ROLE_CASE = {
    "فاعل": "رفع", "نائب فاعل": "رفع", "مبتدأ": "رفع", "خبر": "رفع",
    "اسم كان": "رفع", "خبر إن": "رفع", "مبتدأ ثان": "رفع",
    "مفعول به": "نصب", "اسم إن": "نصب", "خبر كان": "نصب", "حال": "نصب",
    "تمييز": "نصب", "مفعول فيه": "نصب", "مفعول مطلق": "نصب", "مفعول لأجله": "نصب",
    "اسم مجرور": "جر", "مضاف إليه": "جر",
}
MARKER_FOR = {"رفع": ["الضمة", "الواو", "الألف", "ثبوت النون"],
              "نصب": ["الفتحة", "الياء", "الكسرة", "حذف النون"],
              "جر": ["الكسرة", "الياء", "الفتحة"]}


def gen_irab(n, seed):
    rng = random.Random(seed * 17 + 1)
    cases = []
    for role, correct in ROLE_CASE.items():
        for given in ("رفع", "نصب", "جر"):
            marker = rng.choice(MARKER_FOR[given])
            cases.append({"family": "irab",
                          "payload": {"role": role, "case": given, "marker": marker},
                          "expect": {"ok": given == correct, "correct_case": correct},
                          "why": f"«{role}» must be {correct}, not {given}"})
    rng.shuffle(cases)
    return cases[:n]


def irab_capacity():
    return len(ROLE_CASE) * 3


# ---------------------------------------------------------------- chemistry
def _parse_formula(formula: str) -> Counter:
    """Recursive descent over a chemical formula: elements, digits, nested brackets."""
    total, i = Counter(), 0
    while i < len(formula):
        char = formula[i]
        if char == "(":
            depth, j = 1, i + 1
            while j < len(formula) and depth:
                if formula[j] == "(":
                    depth += 1
                elif formula[j] == ")":
                    depth -= 1
                j += 1
            inner = _parse_formula(formula[i + 1:j - 1])
            k, digits = j, ""
            while k < len(formula) and formula[k].isdigit():
                digits += formula[k]
                k += 1
            factor = int(digits or 1)
            for element, count in inner.items():
                total[element] += count * factor
            i = k
        elif char.isupper():
            j, symbol = i + 1, char
            while j < len(formula) and formula[j].islower():
                symbol += formula[j]
                j += 1
            k, digits = j, ""
            while k < len(formula) and formula[k].isdigit():
                digits += formula[k]
                k += 1
            total[symbol] += int(digits or 1)
            i = k
        else:
            i += 1
    return total


def atoms(side: str) -> Counter:
    """Atom count for one side of an equation, coefficients included."""
    total = Counter()
    for term in side.split("+"):
        term = term.strip()
        if not term:
            continue
        found = re.match(r"^(\d*)\s*(.+)$", term)
        coefficient = int(found.group(1) or 1)
        formula = found.group(2).replace(" ", "")
        for element, count in _parse_formula(formula).items():
            total[element] += count * coefficient
    return total


EQUATIONS = [
    ("H2 + O2 -> H2O", False), ("2H2 + O2 -> 2H2O", True),
    ("N2 + H2 -> NH3", False), ("N2 + 3H2 -> 2NH3", True),
    ("CH4 + O2 -> CO2 + H2O", False), ("CH4 + 2O2 -> CO2 + 2H2O", True),
    ("C3H8 + 5O2 -> 3CO2 + 4H2O", True), ("C3H8 + O2 -> CO2 + H2O", False),
    ("Na + Cl2 -> NaCl", False), ("2Na + Cl2 -> 2NaCl", True),
    ("Fe + O2 -> Fe2O3", False), ("4Fe + 3O2 -> 2Fe2O3", True),
    ("CaCO3 -> CaO + CO2", True), ("CaCO3 -> CaO", False),
    ("HCl + NaOH -> NaCl + H2O", True), ("HCl + NaOH -> NaCl", False),
    ("Zn + HCl -> ZnCl2 + H2", False), ("Zn + 2HCl -> ZnCl2 + H2", True),
    ("Mg + O2 -> MgO", False), ("2Mg + O2 -> 2MgO", True),
    ("KClO3 -> KCl + O2", False), ("2KClO3 -> 2KCl + 3O2", True),
    ("Al + HCl -> AlCl3 + H2", False), ("2Al + 6HCl -> 2AlCl3 + 3H2", True),
    ("H2 + N2 -> NH3", False), ("SO2 + O2 -> SO3", False),
    ("2SO2 + O2 -> 2SO3", True), ("P4 + O2 -> P2O5", False),
    ("P4 + 5O2 -> 2P2O5", True), ("Cu + AgNO3 -> Cu(NO3)2 + Ag", False),
    ("Cu + 2AgNO3 -> Cu(NO3)2 + 2Ag", True), ("C2H6 + O2 -> CO2 + H2O", False),
    ("2C2H6 + 7O2 -> 4CO2 + 6H2O", True), ("Na2CO3 + HCl -> NaCl + H2O + CO2", False),
    ("Na2CO3 + 2HCl -> 2NaCl + H2O + CO2", True),
]


def gen_chem(n, seed):
    rng = random.Random(seed * 17 + 2)
    cases = []
    for equation, balanced in EQUATIONS:
        left, right = [s.strip() for s in equation.split("->")]
        cases.append({"family": "chem", "payload": {"equation": equation},
                      "expect": {"balanced": balanced,
                                 "left": dict(atoms(left)), "right": dict(atoms(right))},
                      "why": f"«{equation}» is {'balanced' if balanced else 'not balanced'}"})
    rng.shuffle(cases)
    return cases[:n]


def chem_capacity():
    return len(EQUATIONS)


# ---------------------------------------------------------------- normalisation
BASES = ["أَحْمَدُ مُحَمَّد", "إِبْرَاهِيمُ الخَلِيل", "مُسْتَشْفَى القَاهِرَة", "شَجَرَةٌ مُثْمِرَة",
         "يُوسُفُ الصِّدِّيق", "أُمُّ كُلْثُوم", "الطَّاقَةُ الشَّمْسِيَّة", "إِنَّ اللَّهَ غَفُورٌ رَحِيم",
         "مَدْرَسَةُ الأَزْهَر", "كِتَابُ الطَّالِب", "سُورَةُ البَقَرَة", "عَلِيٌّ وَفَاطِمَة",
         "مُؤْمِنٌ صَادِق", "مَسْؤُولٌ كَبِير", "بِئْرٌ عَمِيق", "شَاطِئُ النِّيل"]


def my_normalize(text: str) -> str:
    """The rule as documented: no tashkeel, no tatweel, unified letters, single spaces."""
    out = re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", text)
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"),
                           ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        out = out.replace(source, target)
    return re.sub(r"\s+", " ", out).strip()


def gen_normalize(n, seed):
    rng = random.Random(seed * 17 + 3)
    cases, seen = [], set()
    while len(cases) < n:
        size = rng.choice([1, 1, 2, 3])
        text = " ".join(rng.choice(BASES) for _ in range(size))
        if rng.random() < 0.3:
            text = "  " + text + "   "
        if text in seen:
            continue
        seen.add(text)
        cases.append({"family": "normalize", "payload": {"text": text},
                      "expect": {"text": my_normalize(text)},
                      "why": "normalisation is a fixed rule, not a judgement"})
    return cases


def normalize_capacity():
    return 16 * 16 * 16


# ---------------------------------------------------------------- sanity guards
def gen_sanity(n, seed):
    rng = random.Random(seed * 17 + 4)
    cases, seen = [], set()
    while len(cases) < n:
        kind = rng.choice(["sum", "percent", "repeat", "clean"])
        if kind == "sum":
            a, b = rng.randint(1, 99), rng.randint(1, 99)
            wrong = a + b + rng.choice([1, -1, 2, 10])
            text = f"الناتج {a}+{b}={wrong} وده واضح"
            expect = {"wrong_sum": True}
        elif kind == "percent":
            value = rng.choice([120, 150, 200, -5, 101])
            text = f"نسبة النجاح {value}% من الطلاب"
            expect = {"percent_out": True}
        elif kind == "repeat":
            block = "الجملة دي مكررة حرفيًا في نفس الرد ومفيش داعي للتكرار"
            text = block + " " + block
            expect = {"repeated": True}
        else:
            a, b = rng.randint(1, 99), rng.randint(1, 99)
            text = f"الناتج {a}+{b}={a + b} وده واضح"
            expect = {"clean": True}
        if text in seen:
            continue
        seen.add(text)
        cases.append({"family": "sanity", "payload": {"text": text}, "expect": expect,
                      "why": "a reply with a wrong sum, an impossible percentage or a "
                             "copied block must be caught before the user sees it"})
    return cases


def sanity_capacity():
    return 90000


# ---------------------------------------------------------------- network (small)
def gen_qibla(n, seed):
    import math
    kaaba = (21.4224779, 39.8251832)
    rng = random.Random(seed * 17 + 5)
    places = [("القاهرة", 30.0444, 31.2357), ("الإسكندرية", 31.2001, 29.9187),
              ("أسوان", 24.0889, 32.8998), ("دمياط", 31.4165, 31.8133),
              ("الرياض", 24.7136, 46.6753), ("دبي", 25.2048, 55.2708),
              ("لندن", 51.5074, -0.1278), ("نيويورك", 40.7128, -74.0060),
              ("إستانبول", 41.0082, 28.9784), ("جاكرتا", -6.2088, 106.8456)]
    out = []
    for name, lat, lon in places[:n]:
        p1, p2 = math.radians(lat), math.radians(kaaba[0])
        dl = math.radians(kaaba[1] - lon)
        y = math.sin(dl) * math.cos(p2)
        x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
        bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
        out.append({"family": "qibla", "payload": {"lat": lat, "lon": lon},
                    "expect": {"degrees": bearing}, "place": name,
                    "why": "the bearing is geometry and can be computed independently"})
    return out


def qibla_capacity():
    return 10


SURAH_AYAT = {1: 7, 2: 286, 3: 200, 4: 176, 5: 120, 6: 165, 7: 206, 8: 75, 9: 129,
              10: 109, 11: 123, 12: 111, 13: 43, 14: 52, 15: 99, 16: 128, 17: 111,
              18: 110, 19: 98, 20: 135, 21: 112, 22: 78, 23: 118, 24: 64, 25: 77,
              26: 227, 27: 93, 28: 88, 29: 69, 30: 60, 31: 34, 32: 30, 33: 73,
              34: 54, 35: 45, 36: 83, 37: 182, 38: 88, 39: 75, 40: 85, 41: 54,
              42: 53, 43: 89, 44: 59, 45: 37, 46: 35, 47: 38, 48: 29, 49: 18,
              50: 45, 51: 60, 52: 49, 53: 62, 54: 55, 55: 78, 56: 96, 57: 29,
              58: 22, 59: 24, 60: 13, 61: 14, 62: 11, 63: 11, 64: 18, 65: 12,
              66: 12, 67: 30, 68: 52, 69: 52, 70: 44, 71: 28, 72: 28, 73: 20,
              74: 56, 75: 40, 76: 31, 77: 50, 78: 40, 79: 46, 80: 42, 81: 29,
              82: 19, 83: 36, 84: 25, 85: 22, 86: 17, 87: 19, 88: 26, 89: 30,
              90: 20, 91: 15, 92: 21, 93: 11, 94: 8, 95: 8, 96: 19, 97: 5,
              98: 8, 99: 8, 100: 11, 101: 11, 102: 8, 103: 3, 104: 9, 105: 5,
              106: 4, 107: 7, 108: 3, 109: 6, 110: 3, 111: 5, 112: 4, 113: 5,
              114: 6}


def gen_quran(n, seed):
    rng = random.Random(seed * 17 + 6)
    numbers = list(SURAH_AYAT)
    rng.shuffle(numbers)
    out = []
    for number in numbers[:n]:
        out.append({"family": "quran_surah", "payload": {"surah": number},
                    "expect": {"ayat": SURAH_AYAT[number]},
                    "why": f"surah {number} has {SURAH_AYAT[number]} ayat"})
    return out


def quran_capacity():
    return len(SURAH_AYAT)


FAMILIES = {
    "irab": (gen_irab, irab_capacity),
    "chem": (gen_chem, chem_capacity),
    "normalize": (gen_normalize, normalize_capacity),
    "sanity": (gen_sanity, sanity_capacity),
    "qibla": (gen_qibla, qibla_capacity),
    "quran_surah": (gen_quran, quran_capacity),
}
