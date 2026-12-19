"""الوسم مايتحطش على جواب فاضي.

١٨ ديسمبر ٢٠٢٦ — «إيه عملة السعودية؟» رجع `general_knowledge` بالوسم وبلا
جواب تحته: «من معرفتي العامة، مش من كتبك» وخلاص. الوسم لوحده مش إجابة.
"""

from app.brain import turn_silence

LABEL = "من معرفتي العامة، مش من كتبك:\n\n"


def test_an_empty_answer_does_not_get_the_label():
    assert turn_silence.label_general("", LABEL) == ""
    assert turn_silence.label_general("   ", LABEL).strip() == ""


def test_a_real_answer_gets_the_label_once():
    out = turn_silence.label_general("الين الياباني.", LABEL)
    assert out == LABEL + "الين الياباني."
    assert turn_silence.label_general(out, LABEL) == out
