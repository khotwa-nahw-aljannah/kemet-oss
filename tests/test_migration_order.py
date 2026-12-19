"""كل ملف ميجريشن لازم يكون معلن في MIGRATION_ORDER — وإلا السيرفر مابيقومش.

حصلت مرة: أضفت ملف 0341 من غير ما أعلنه، فسكربت الميجريشن وقف، والحاوية
قعدت تعيد التشغيل لحد ما الخدمة وقعت (502 ثم 404). الاختبار ده بيمنع تكرارها.
"""

from pathlib import Path

from scripts import apply_migrations

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def test_every_migration_file_is_declared_in_the_order():
    on_disk = sorted(path.name for path in MIGRATIONS_DIR.glob("*.sql"))

    # الترتيب المعلن هو ترتيب تنفيذ (تبعيات)، فالمقارنة بالمجموعة مش بالترتيب.
    assert on_disk == sorted(apply_migrations.MIGRATION_ORDER)


def test_every_migration_has_a_pinned_digest():
    import json

    digests = json.loads((MIGRATIONS_DIR / "digests.json").read_text(encoding="utf-8"))

    for name in apply_migrations.MIGRATION_ORDER:
        assert name in digests, name
