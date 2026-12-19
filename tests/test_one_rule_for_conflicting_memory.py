"""قاعدة واحدة للذاكرة المتضاربة (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦).

القاعدة: لو جملتين بيتكلموا عن نفس الموضوع (كلمتين مشتركتين على الأقل) وواحدة
منهم منفية، الأحدث بيكسب. ولو الاتنين إثبات، الاتنين بيفضلوا — ممكن يكونوا
حاجتين مختلفين. والقائمة بتوصل الأحدث الأول.
"""

from app.brain import memory_rules as m


def test_a_negation_flip_is_settled_by_the_newest():
    items = [{"content": "مش بحب القهوة"}, {"content": "بحب القهوة"}]
    assert [i["content"] for i in m.reconcile(items)] == ["مش بحب القهوة"]


def test_two_positive_statements_both_stay():
    items = [{"content": "مدرسي الكيمياء أ. محمود"},
             {"content": "مدرسي الكيمياء أ. أحمد"}]
    assert len(m.reconcile(items)) == 2


def test_unrelated_memories_are_not_touched():
    items = [{"content": "ساكن في دمياط"}, {"content": "بحب القهوة"}]
    assert len(m.reconcile(items)) == 2


def test_an_explicit_correction_still_wins():
    items = [{"content": "الصح مدرسي الكيمياء أ. أحمد"},
             {"content": "مدرسي الكيمياء أ. محمود"}]
    assert [i["content"] for i in m.reconcile(items)] == ["الصح مدرسي الكيمياء أ. أحمد"]


def test_a_single_shared_word_is_not_the_same_subject():
    items = [{"content": "مش بحب القهوة"}, {"content": "بحب الشاي"}]
    assert len(m.reconcile(items)) == 2
