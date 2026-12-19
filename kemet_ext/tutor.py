"""On-demand programming tutoring for KEMET.

Deterministic curriculum and checking: no model is asked to grade code. A
student's answer runs in a separate process with a wall-clock timeout, and the
lesson's own assertions decide pass or fail.

The subprocess is a timeout guard, not a security boundary. Running untrusted
code for real needs the isolated execution environment, which this module
deliberately does not provide.
"""
from __future__ import annotations

import multiprocessing as mp
import os
import threading
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    concept: str
    prompt: str
    starter: str
    checks: tuple[str, ...]
    hint: str
    requires: tuple[str, ...] = ()


LESSONS: tuple[Lesson, ...] = (
    Lesson(
        id="py-01",
        title="المتغيرات والطباعة",
        concept="المتغير اسم بيشيل قيمة، وprint بتطبعها.",
        prompt="اكتب دالة greet(name) ترجّع النص: أهلاً يا <الاسم>",
        starter="def greet(name):\n    # اكتب هنا\n    pass\n",
        checks=(
            "assert greet('أحمد') == 'أهلاً يا أحمد'",
            "assert greet('سارة') == 'أهلاً يا سارة'",
        ),
        hint="استخدم f-string: f'أهلاً يا {name}'",
    ),
    Lesson(
        id="py-02",
        title="الشروط",
        concept="if بتقارن، وترجّع حاجة مختلفة حسب الشرط.",
        prompt="اكتب دالة sign(n) ترجّع 'موجب' أو 'سالب' أو 'صفر'.",
        starter="def sign(n):\n    pass\n",
        checks=(
            "assert sign(5) == 'موجب'",
            "assert sign(-2) == 'سالب'",
            "assert sign(0) == 'صفر'",
        ),
        hint="ابدأ بـ if n > 0 ثم elif n < 0 ثم else",
    ),
    Lesson(
        id="py-03",
        title="الحلقات والقوائم",
        concept="for بتلف على عناصر القائمة، والمجموع بيتبني في متغير.",
        prompt="اكتب دالة total(numbers) ترجّع مجموع الأرقام في القائمة.",
        starter="def total(numbers):\n    pass\n",
        checks=(
            "assert total([1, 2, 3]) == 6",
            "assert total([]) == 0",
            "assert total([-5, 5]) == 0",
        ),
        hint="اجعل البداية صفر واجمع كل عنصر، أو استخدم sum(numbers)",
    ),
    Lesson(
        id="py-04",
        title="الدوال المساعدة",
        concept="تقدر تنادي دالة جوّه دالة، وده أساس تقسيم المشكلة.",
        prompt="اكتب دالة is_even(n) ترجّع True لو الرقم زوجي، وبعدين دالة count_even(numbers) ترجّع عدد الزوجي.",
        starter="def is_even(n):\n    pass\n\ndef count_even(numbers):\n    pass\n",
        checks=(
            "assert is_even(4) is True",
            "assert is_even(7) is False",
            "assert count_even([1, 2, 4, 7]) == 2",
            "assert count_even([]) == 0",
        ),
        hint="is_even: n % 2 == 0. count_even: لف وعدّ اللي is_even بترجّع True.",
    ),
    Lesson(
        id="py-05",
        title="القواميس",
        concept="القاموس بيخزّن مفتاح وقيمة، والوصول بالمفتاح مش بالترتيب.",
        prompt="اكتب دالة counts(words) ترجّع قاموس فيه كل كلمة وعدد مرات ظهورها.",
        starter="def counts(words):\n    pass\n",
        checks=(
            "assert counts(['أ', 'ب', 'أ']) == {'أ': 2, 'ب': 1}",
            "assert counts([]) == {}",
        ),
        hint="ابدأ بقاموس فاضي، ولو الكلمة موجودة زوّد واحد.",
        requires=("py-03",),
    ),
    Lesson(
        id="py-06",
        title="التعبيرات داخل القوائم",
        concept="تقدر تبني قائمة جديدة من قائمة قديمة في سطر واحد.",
        prompt="اكتب دالة squares(numbers) ترجّع مربعات الأرقام.",
        starter="def squares(numbers):\n    pass\n",
        checks=(
            "assert squares([1, 2, 3]) == [1, 4, 9]",
            "assert squares([]) == []",
        ),
        hint="استخدم [n * n for n in numbers]",
        requires=("py-03",),
    ),
    Lesson(
        id="py-07",
        title="الفصل والتجميع",
        concept="الدالة الصغيرة اللي بتعمل حاجة واحدة تبقى أسهل في الاختبار.",
        prompt="اكتب دالة longest(words) ترجّع أطول كلمة، وترجّع '' لو القائمة فاضية.",
        starter="def longest(words):\n    pass\n",
        checks=(
            "assert longest(['أ', 'كتاب', 'دفتر']) == 'كتاب'",
            "assert longest([]) == ''",
        ),
        hint="ابدأ بأول كلمة ولف على الباقي.",
        requires=("py-04",),
    ),
    Lesson(
        id="py-08",
        title="الأصناف",
        concept="الصنف بيجمع بيانات وسلوك في حاجة واحدة.",
        prompt="اكتب صنف Counter فيه add(n) و value() بيرجّع المجموع.",
        starter="class Counter:\n    pass\n",
        checks=(
            "c = Counter()\nc.add(2)\nc.add(3)\nassert c.value() == 5",
        ),
        hint="خزّن المجموع في self.total وابدأه من صفر في __init__.",
        requires=("py-05",),
    ),
    Lesson(
        id="py-09",
        title="القواميس",
        concept="القاموس بيوصل مفتاح بقيمة، وده اللي بيخلّي العدّ سهل.",
        prompt="اكتب دالة count_words(words) ترجّع قاموس فيه كل كلمة وعدد مرات ظهورها.",
        starter="def count_words(words):\n    pass\n",
        checks=(
            "assert count_words(['أ', 'ب', 'أ']) == {'أ': 2, 'ب': 1}",
            "assert count_words([]) == {}",
        ),
        hint="ابدأ بقاموس فاضي، ولف على الكلمات، وزوّد العدد بـ get.",
        requires=("py-05",),
    ),
    Lesson(
        id="py-10",
        title="any و all",
        concept="any بتسأل: فيه عنصر واحد على الأقل؟ all بتسأل: كلهم؟",
        prompt="اكتب دالة has_duplicate(numbers) ترجّع True لو فيه رقم متكرر.",
        starter="def has_duplicate(numbers):\n    pass\n",
        checks=(
            "assert has_duplicate([1, 2, 3]) is False",
            "assert has_duplicate([1, 2, 1]) is True",
            "assert has_duplicate([]) is False",
        ),
        hint="قارن طول القائمة بطول set منها.",
        requires=("py-06",),
    ),
    Lesson(
        id="py-11",
        title="فهم القوائم",
        concept="[تعبير for عنصر in قائمة if شرط] بيبني قائمة في سطر.",
        prompt="اكتب دالة evens(numbers) ترجّع الأرقام الزوجية بس، بنفس الترتيب.",
        starter="def evens(numbers):\n    pass\n",
        checks=(
            "assert evens([1, 2, 3, 4]) == [2, 4]",
            "assert evens([1, 3]) == []",
        ),
        hint="[n for n in numbers if n % 2 == 0]",
        requires=("py-06",),
    ),
    Lesson(
        id="py-12",
        title="الأخطاء",
        concept="try/except بيمنع البرنامج إنه يقف لما المدخل يبقى غلط.",
        prompt="اكتب دالة safe_int(text, default) ترجّع النص كرقم، أو default لو مش رقم.",
        starter="def safe_int(text, default):\n    pass\n",
        checks=(
            "assert safe_int('12', 0) == 12",
            "assert safe_int('اثنا عشر', 0) == 0",
            "assert safe_int('', -1) == -1",
        ),
        hint="جرب int(text) في try، وارجع default في except ValueError.",
        requires=("py-02",),
    ),
    Lesson(
        id="py-13",
        title="النصوص",
        concept="النص سلسلة حروف، وstrip وlower وsplit بيغيّروا شكله.",
        prompt="اكتب دالة words_count(text) ترجّع عدد الكلمات بعد تنظيف المسافات.",
        starter="def words_count(text):\n    pass\n",
        checks=(
            "assert words_count('  أنا بحب الكيميا  ') == 3",
            "assert words_count('') == 0",
        ),
        hint="استخدم text.split() — بتتجاهل المسافات الزايدة لوحدها.",
        requires=("py-09",),
    ),
    Lesson(
        id="py-14",
        title="الترتيب بمفتاح",
        concept="sorted(items, key=...) بيرتب حسب حاجة تحسبها إنت، مش حسب الشكل.",
        prompt="اكتب دالة by_length(words) ترجّع الكلمات مرتبة من الأقصر للأطول.",
        starter="def by_length(words):\n    pass\n",
        checks=(
            "assert by_length(['كتاب', 'أ', 'دفتر']) == ['أ', 'كتاب', 'دفتر']",
            "assert by_length([]) == []",
        ),
        hint="sorted(words, key=len)",
        requires=("py-07",),
    ),
    Lesson(
        id="py-15",
        title="قاموس بفهم",
        concept="{k: v for k, v in ...} بيبني قاموس في سطر واحد.",
        prompt="اكتب دالة lengths(words) ترجّع قاموس كلمة → طولها.",
        starter="def lengths(words):\n    pass\n",
        checks=(
            "assert lengths(['أ', 'كتاب']) == {'أ': 1, 'كتاب': 4}",
            "assert lengths([]) == {}",
        ),
        hint="{w: len(w) for w in words}",
        requires=("py-09",),
    ),
    Lesson(
        id="py-16",
        title="رفع الخطأ",
        concept="raise بترفض المدخل الغلط بدل ما ترجّع نتيجة غلط في صمت.",
        prompt="اكتب دالة half(n) ترجّع n/2، وترفع ValueError لو n سالب.",
        starter="def half(n):\n    pass\n",
        checks=(
            "assert half(10) == 5",
            "try:\n    half(-2)\n    raise AssertionError('لازم يرفض')\nexcept ValueError:\n    pass",
        ),
        hint="if n < 0: raise ValueError('negative')",
        requires=("py-12",),
    ),
    Lesson(
        id="py-17",
        title="حلقة while",
        concept="while بتفضل تلف طول ما الشرط صح، وبتنتهي لما الشرط يبقى غلط.",
        prompt="اكتب دالة countdown(n) ترجّع قائمة من n لـ 1 بالتنازل، وقائمة فاضية لو n أصغر من 1.",
        starter="def countdown(n):\n    # اكتب هنا\n    pass\n",
        checks=(
            "assert countdown(3) == [3, 2, 1]",
            "assert countdown(1) == [1]",
            "assert countdown(0) == []",
        ),
        hint="ابدأ بقائمة فاضية، ولف بـ while n >= 1: ضيف n وبعدين n -= 1.",
        requires=("py-03",),
    ),
    Lesson(
        id="py-18",
        title="النصوص والحروف الأولى",
        concept="split بتقسم النص لكلمات، و[0] بتاخد أول حرف من الكلمة.",
        prompt="اكتب دالة initials(name) ترجّع أول حرف من كل كلمة متوصلة من غير مسافات، وبحروف كبيرة.",
        starter="def initials(name):\n    pass\n",
        checks=(
            "assert initials('أحمد أشرف') == 'أأ'",
            "assert initials('ahmed ashraf') == 'AA'",
            "assert initials('') == ''",
        ),
        hint="''.join(w[0] for w in name.split()).upper()",
        requires=("py-13",),
    ),
    Lesson(
        id="py-19",
        title="المجموعات",
        concept="set بيرمي التكرار لوحده، وsorted بيرجع قائمة مرتبة.",
        prompt="اكتب دالة unique_sorted(items) ترجّع العناصر من غير تكرار ومرتبة تصاعديًا.",
        starter="def unique_sorted(items):\n    pass\n",
        checks=(
            "assert unique_sorted([3, 1, 2, 1]) == [1, 2, 3]",
            "assert unique_sorted([]) == []",
            "assert unique_sorted(['ب', 'أ', 'ب']) == ['أ', 'ب']",
        ),
        hint="sorted(set(items))",
        requires=("py-10",),
    ),
    Lesson(
        id="py-20",
        title="الـtuple والقيم المتعددة",
        concept="الدالة تقدر ترجّع أكتر من قيمة في tuple واحد.",
        prompt="اكتب دالة min_max(numbers) ترجّع (الأصغر, الأكبر)، أو None لو القائمة فاضية.",
        starter="def min_max(numbers):\n    pass\n",
        checks=(
            "assert min_max([3, 1, 4]) == (1, 4)",
            "assert min_max([5]) == (5, 5)",
            "assert min_max([]) is None",
        ),
        hint="لو القائمة فاضية ارجع None، وإلا return (min(numbers), max(numbers)).",
        requires=("py-03",),
    ),
    Lesson(
        id="py-21",
        title="قاموس من قوائم",
        concept="setdefault بتبني قاموس فيه قايمة لكل مفتاح من غير if زايدة.",
        prompt="اكتب دالة group_by_length(words) ترجّع قاموس: الطول → قايمة الكلمات بنفس الترتيب.",
        starter="def group_by_length(words):\n    pass\n",
        checks=(
            "assert group_by_length(['أ', 'كتاب', 'دفتر']) == {1: ['أ'], 4: ['كتاب', 'دفتر']}",
            "assert group_by_length([]) == {}",
        ),
        hint="groups.setdefault(len(w), []).append(w)",
        requires=("py-05",),
    ),
    Lesson(
        id="py-22",
        title="الاستدعاء الذاتي",
        concept="الدالة اللي بتنادي نفسها محتاجة حالة توقف واضحة، وإلا بترجع للأبد.",
        prompt="اكتب دالة fact(n) ترجّع مضروب n بالاستدعاء الذاتي، وترجّع 1 لو n = 0.",
        starter="def fact(n):\n    pass\n",
        checks=(
            "assert fact(0) == 1",
            "assert fact(1) == 1",
            "assert fact(5) == 120",
        ),
        hint="if n == 0: return 1 ثم return n * fact(n - 1)",
        requires=("py-04",),
    ),
    Lesson(
        id="py-23",
        title="الترتيب بمفتاح مركّب",
        concept="المفتاح يقدر يرجّع tuple: الأول ترتيب تنازلي بالسالب، والتاني أبجدي.",
        prompt="اكتب دالة by_score(students) تستقبل قايمة (اسم, درجة) وترجّعها مرتبة تنازلي بالدرجة، والمتساوين أبجديًا.",
        starter="def by_score(students):\n    pass\n",
        checks=(
            "assert by_score([('أ', 50), ('ب', 90)]) == [('ب', 90), ('أ', 50)]",
            "assert by_score([('أ', 70), ('ب', 70)]) == [('أ', 70), ('ب', 70)]",
            "assert by_score([]) == []",
        ),
        hint="sorted(students, key=lambda s: (-s[1], s[0]))",
        requires=("py-14",),
    ),
    Lesson(
        id="py-24",
        title="خطأ برسالة واضحة",
        concept="ValueError برسالة مفهومة بتوصل للمستخدم إيه اللي غلط، بدل انهيار غامض.",
        prompt="اكتب دالة parse_age(text) ترجّع العمر رقم، وترفع ValueError برسالة فيها «عمر غير صالح» لو النص مش رقم أو سالب.",
        starter="def parse_age(text):\n    pass\n",
        checks=(
            "assert parse_age('18') == 18",
            "try:\n    parse_age('abc')\n    raise AssertionError('لازم يرفض')\nexcept ValueError as exc:\n    assert 'غير صالح' in str(exc)",
            "try:\n    parse_age('-3')\n    raise AssertionError('لازم يرفض')\nexcept ValueError as exc:\n    assert 'غير صالح' in str(exc)",
        ),
        hint="try: value = int(text) / except ValueError: raise ValueError('عمر غير صالح')، وبعدين ارفع لو value < 0.",
        requires=("py-16", "py-12"),
    ),
)


# كود الطالب بيتنفذ في عملية لوحدها بقايمة دوال مسموحة بس: مفيش import،
# مفيش open، مفيش eval/exec، ومفيش بيئة العملية اللي فيه أسرار السيرفر.
SAFE_BUILTINS = (
    "abs", "all", "any", "bin", "bool", "chr", "dict", "divmod", "enumerate",
    "filter", "float", "format", "frozenset", "hex", "int", "isinstance",
    "issubclass", "len", "list", "map", "max", "min", "object", "ord", "pow",
    "print", "range", "repr", "reversed", "round", "set", "slice", "sorted",
    "str", "sum", "tuple", "type", "zip",
    "True", "False", "None",
    "Exception", "ArithmeticError", "AssertionError", "AttributeError",
    "IndexError", "KeyError", "NameError", "RuntimeError", "StopIteration",
    "TypeError", "ValueError", "ZeroDivisionError",
    "__build_class__",          # الدروس اللي فيها class
)


def _safe_builtins() -> dict:
    import builtins

    return {name: getattr(builtins, name) for name in SAFE_BUILTINS
            if hasattr(builtins, name)}


def _clear_env() -> None:
    """العملية الابنة مابتورثش أي سرّ من بيئة السيرفر."""
    os.environ.clear()


class CheatError(RuntimeError):
    """إجابة بتغش المقارنة: كائن بيرد True على أي حاجة.

    مش AssertionError عشان مايتلخبطش مع فشل الفحص نفسه.
    """


def _find_cheats(namespace: dict) -> list[str]:
    """أي كلاس في إجابة الطالب بيعيد تعريف __eq__ بيرفض: ده غش مش حل."""
    out = []
    for name, value in list(namespace.items()):
        if isinstance(value, type) and "__eq__" in value.__dict__:
            out.append(name)
    return out


def _public(namespace: dict) -> dict:
    """أسماء الطالب الظاهرة بس — من غير أي اسم داخلي."""
    return {name: value for name, value in namespace.items() if not name.startswith("_")}


def _run(payload: tuple[str, tuple[str, ...]], queue) -> None:
    code, checks = payload
    _clear_env()
    _apply_limits()
    _silence()
    namespace: dict = {"__builtins__": _safe_builtins(), "__name__": "__kemet_answer__",
                       "__doc__": None, "__package__": None, "__file__": "<answer>"}
    queue.put(("ready", ""))          # من هنا بس بتبدأ مهلة الحل
    try:
        exec(compile(code, "<answer>", "exec"), namespace)
        cheats = _find_cheats(namespace)
        if cheats:
            raise CheatError(f"فيه كلاس بيعيد تعريف المقارنة ({', '.join(cheats)}) — ده غش")
        answers = _public(namespace)
        for check in checks:
            # الفحص في نطاق نضيف: الطالب يقدر يعرّف قيم، بس مش يعيد تعريف
            # الدوال اللي الفحص بيعتمد عليها.
            check_ns: dict = {"__builtins__": _safe_builtins(),
                              "__name__": "__kemet_check__", "__doc__": None,
                              "__package__": None, "__file__": "<check>"}
            check_ns.update(answers)
            exec(compile(check, "<check>", "exec"), check_ns)
    except Exception as exc:  # noqa: BLE001 - the message is the feedback
        # نص الرسالة بس: مفيش traceback ولا سطور من الفحص نفسه
        queue.put(("fail", f"{type(exc).__name__}: {str(exc)[:400]}"))
    else:
        queue.put(("pass", ""))


MAX_CONCURRENT = 4
_slots = threading.BoundedSemaphore(MAX_CONCURRENT)
MAX_CODE_CHARS = 20_000          # كود أكبر من كده مش إجابة درس
MAX_MEMORY_BYTES = 512 * 1024 * 1024
MAX_CPU_SECONDS = 3
READY_TIMEOUT = 10.0             # إقلاع العملية مالوش علاقة بمهلة الحل


def _limits() -> list[tuple[str, int]]:
    """حدود العملية الابنة: ذاكرة وسي بي يو، من غير ما نلمس حاجة تانية."""
    return [("RLIMIT_AS", MAX_MEMORY_BYTES), ("RLIMIT_CPU", MAX_CPU_SECONDS)]


def _apply_limits() -> None:
    try:
        import resource
    except ImportError:            # ويندوز: مفيش resource، والمهلة بتحمي
        return
    for name, value in _limits():
        which = getattr(resource, name, None)
        if which is None:
            continue
        try:
            resource.setrlimit(which, (value, value))
        except (ValueError, OSError):
            continue


def _silence() -> None:
    """مخرجات الطالب مش بتتقرا ومش بتتخزن: بتترمي في /dev/null."""
    import sys

    try:
        sys.stdout = open(os.devnull, "w")   # noqa: SIM115 — بيفضل مفتوح للعملية
        sys.stderr = sys.stdout
    except OSError:
        pass


def _spawn_ctx():
    """spawn صريح: الافتراضي من خيط مش رئيسي بيبقى fork وممكن يورّث حالة."""
    return mp.get_context("spawn")


def check_answer(lesson_id: str, code: str, *, timeout: float = 3.0) -> tuple[bool, str]:
    """Run the lesson's checks against the student's code.

    الطابور بيقرا بمهلة: لو العملية الابنة ماتت من غير ما تكتب حاجة، بنقول
    كده بدل ما نعلّق، وعدد العمليات في نفس الوقت محدود.
    """
    try:
        lesson = get_lesson(lesson_id)
    except KeyError:
        return False, f"مفيش درس بالرقم {lesson_id}"
    if not (code or "").strip():
        return False, "مفيش كود"
    if len(code) > MAX_CODE_CHARS:
        return False, f"الكود أطول من {MAX_CODE_CHARS} حرف — ده مش إجابة درس"
    if not _slots.acquire(blocking=False):
        return False, "فيه محاولات كتير شغالة دلوقتي — جرّب بعد لحظة"
    ctx = _spawn_ctx()
    queue = ctx.Queue()
    proc = ctx.Process(target=_run, args=((code, lesson.checks), queue))
    proc.daemon = True
    try:
        try:
            proc.start()
        except Exception as exc:  # noqa: BLE001 — العملية مش قادرة تقوم
            return False, f"مش قادر أشغّل الكود ({type(exc).__name__})"
        try:
            kind, detail = queue.get(timeout=READY_TIMEOUT)
        except Exception:  # noqa: BLE001 — العملية ماتت قبل ما تجهز
            return False, "الكود وقف قبل ما يبدأ"
        if kind != "ready":
            return kind == "pass", detail
        # المهلة من لحظة الجاهزية: وقت الإقلاع مش وقت حل الطالب.
        proc.join(timeout)
        if proc.is_alive():
            proc.terminate()
            proc.join(1)
            return False, "الكود أخد وقت أطول من المسموح"
        try:
            kind, detail = queue.get(timeout=1.0)
        except Exception:  # noqa: BLE001 — الطابور فاضي: العملية ماتت
            return False, "الكود وقف قبل ما يخلّص"
        return kind == "pass", detail
    finally:
        try:
            queue.close()
            queue.join_thread()
        except Exception:  # noqa: BLE001 — الطابور اتقفل خلاص
            pass
        _slots.release()


_LESSON_INDEX: dict[str, Lesson] = {}


def get_lesson(lesson_id: str) -> Lesson:
    if not _LESSON_INDEX or len(_LESSON_INDEX) != len(LESSONS):
        _LESSON_INDEX.clear()
        _LESSON_INDEX.update({lesson.id: lesson for lesson in LESSONS})
    try:
        return _LESSON_INDEX[lesson_id]
    except KeyError:
        raise KeyError(f"no lesson {lesson_id}") from None


@dataclass
class Progress:
    passed: list[str] = field(default_factory=list)
    failed: dict[str, int] = field(default_factory=dict)

    @property
    def percent(self) -> int:
        return round(100 * len(self.passed) / len(LESSONS))

    @property
    def finished(self) -> bool:
        return len(self.passed) >= len(LESSONS)

    def next_lesson(self) -> "Lesson | None":
        """آخر درس بيقول «خلّصت»، مش بيرجّع درس تاني."""
        if self.finished:
            return None
        for lesson in LESSONS:
            if lesson.id not in self.passed:
                return lesson
        return None

    def headline(self) -> str:
        return "خلّصت كل الدروس." if self.finished else f"فاضل {len(LESSONS) - len(self.passed)} درس."

    def record(self, lesson_id: str, ok: bool) -> None:
        if ok:
            if lesson_id not in self.passed:
                self.passed.append(lesson_id)
            self.failed.pop(lesson_id, None)
        else:
            self.failed[lesson_id] = self.failed.get(lesson_id, 0) + 1

    def mastered(self, lesson_id: str) -> bool:
        return lesson_id in self.passed


class Tutor:
    """Adaptive tutoring: no fixed starting point and no fixed order.

    Placement runs the learner's own code against probe lessons, so someone who
    already writes classes is not sent back to variables. Everything the learner
    passes counts as mastered, and the next lesson is the first one whose
    prerequisites are met.
    """

    PROBES = ("py-08", "py-05", "py-03")

    def __init__(self) -> None:
        self.progress = Progress()
        self.placement: dict | None = None

    # -- placement --------------------------------------------------------
    def place(self, answers: dict[str, str]) -> dict:
        """Mark every probe the learner passes as mastered, plus its prerequisites."""
        passed, failed = [], []
        for lesson_id, code in answers.items():
            ok, _ = check_answer(lesson_id, code)
            self.progress.record(lesson_id, ok)
            if ok:
                passed.append(lesson_id)
                self._credit_prerequisites(lesson_id)
            else:
                failed.append(lesson_id)
        self.placement = {"passed": passed, "failed": failed, "percent": self.progress.percent}
        return self.placement

    def _credit_prerequisites(self, lesson_id: str) -> None:
        lesson = get_lesson(lesson_id)
        for req in lesson.requires:
            if req not in self.progress.passed:
                self.progress.passed.append(req)
            self._credit_prerequisites(req)

    # -- teaching ---------------------------------------------------------
    def next_lesson(self) -> Lesson:
        for lesson in LESSONS:
            if self.progress.mastered(lesson.id):
                continue
            if all(self.progress.mastered(req) for req in lesson.requires):
                return lesson
        return LESSONS[-1]

    def blocked_by(self, lesson_id: str) -> list[str]:
        lesson = get_lesson(lesson_id)
        return [req for req in lesson.requires if not self.progress.mastered(req)]

    def submit(self, lesson_id: str, code: str) -> dict:
        ok, detail = check_answer(lesson_id, code)
        self.progress.record(lesson_id, ok)
        lesson = get_lesson(lesson_id)
        return {
            "lesson": lesson.id,
            "passed": ok,
            "detail": detail,
            "hint": "" if ok else lesson.hint,
            "percent": self.progress.percent,
            "next": self.next_lesson().id,
            "mastered": sorted(self.progress.passed),
        }
