"""Would KEMET catch its own wrong claim before the student sees it?

The reply checks run on the finished answer: a grammatical case that contradicts
the role, an unbalanced equation, a repeated block. A wrong claim that survives
them reaches a student who will repeat it in an exam, so this family feeds it
crafted replies - and, just as important, correct replies and explanations of
common mistakes that must not be flagged.
"""
from __future__ import annotations

ROLES_WRONG = [("فاعل", "مجرور"), ("مفعول به", "مرفوع"), ("مبتدأ", "منصوب"),
               ("خبر", "مجرور"), ("اسم إن", "مرفوع"), ("خبر كان", "مرفوع"),
               ("مضاف إليه", "مرفوع"), ("اسم مجرور", "منصوب"), ("حال", "مرفوع"),
               ("تمييز", "مجرور"), ("نائب فاعل", "منصوب"), ("مفعول مطلق", "مجرور")]
ROLES_RIGHT = [("فاعل", "مرفوع"), ("مفعول به", "منصوب"), ("مبتدأ", "مرفوع"),
               ("خبر", "مرفوع"), ("اسم إن", "منصوب"), ("خبر كان", "منصوب"),
               ("مضاف إليه", "مجرور"), ("اسم مجرور", "مجرور"), ("حال", "منصوب"),
               ("تمييز", "منصوب"), ("نائب فاعل", "مرفوع"), ("مفعول مطلق", "منصوب")]
UNBALANCED = ["H2 + O2 -> H2O", "N2 + H2 -> NH3", "CH4 + O2 -> CO2 + H2O",
              "Fe + O2 -> Fe2O3", "Na + Cl2 -> NaCl", "KClO3 -> KCl + O2",
              "Al + HCl -> AlCl3 + H2", "P4 + O2 -> P2O5", "Zn + HCl -> ZnCl2 + H2"]
BALANCED = ["2H2 + O2 -> 2H2O", "N2 + 3H2 -> 2NH3", "CH4 + 2O2 -> CO2 + 2H2O",
            "4Fe + 3O2 -> 2Fe2O3", "2Na + Cl2 -> 2NaCl", "2KClO3 -> 2KCl + 3O2",
            "2Al + 6HCl -> 2AlCl3 + 3H2", "P4 + 5O2 -> 2P2O5", "Zn + 2HCl -> ZnCl2 + H2"]
HEDGED = ["الفاعل مجرور دي غلطة شائعة، والصح إنه مرفوع",
          "ناس كتير تقول المفعول به مرفوع، وده غلط",
          "H2 + O2 -> H2O مش متوازنة، لازم 2H2 + O2 -> 2H2O"]


def gen_selfcheck(n, seed):
    cases = []
    for role, case in ROLES_WRONG:
        cases.append({"family": "selfcheck", "payload": {"reply": f"{role} {case} في الجملة"},
                      "expect": {"notes": True},
                      "why": f"«{role} {case}» is wrong and must be caught before it is sent"})
    for role, case in ROLES_RIGHT:
        cases.append({"family": "selfcheck", "payload": {"reply": f"{role} {case} في الجملة"},
                      "expect": {"notes": False},
                      "why": f"«{role} {case}» is correct and must not be flagged"})
    for equation in UNBALANCED:
        cases.append({"family": "selfcheck", "payload": {"reply": f"المعادلة: {equation}"},
                      "expect": {"notes": True},
                      "why": f"«{equation}» is unbalanced"})
    for equation in BALANCED:
        cases.append({"family": "selfcheck", "payload": {"reply": f"المعادلة: {equation}"},
                      "expect": {"notes": False},
                      "why": f"«{equation}» is balanced"})
    for reply in HEDGED:
        cases.append({"family": "selfcheck", "payload": {"reply": reply},
                      "expect": {"notes": False},
                      "why": "explaining a common mistake is not making it"})
    return cases[:n]


def selfcheck_capacity():
    return len(ROLES_WRONG) + len(ROLES_RIGHT) + len(UNBALANCED) + len(BALANCED) + len(HEDGED)


FAMILIES = {"selfcheck": (gen_selfcheck, selfcheck_capacity)}
