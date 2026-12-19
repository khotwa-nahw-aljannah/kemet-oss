"""تدقيق حقيقي: كام راوت في الكود بيرجّع بيانات طالب، وكام منهم مربوط بصاحب الحساب.

الطريقة: بنقرا `app/api.py` ونشوف كل راوت، وهل جسمه بيستخدم `_owner_id(user)`
(يعني مربوط بصاحب الحساب) ولا لأ.
"""
from __future__ import annotations

import pathlib
import re

API = pathlib.Path("app/api.py")
ROUTE = re.compile(r'@router\.(get|post|put|delete)\(\s*"([^"]+)"')


def main() -> int:
    lines = API.read_text(encoding="utf-8").splitlines()
    routes = []
    for index, line in enumerate(lines):
        match = ROUTE.search(line)
        if not match:
            continue
        body = "\n".join(lines[index:index + 40])
        routes.append({"method": match.group(1).upper(), "path": match.group(2),
                       "owner_scoped": "_owner_id(user)" in body,
                       "operator_gated": "_doctor_guard(" in body,
                       "has_user": "user=Depends(get_current_user)" in body or
                                   "user: Any = Depends(get_current_user)" in body})
    with_user = [route for route in routes if route["has_user"]]
    gated = [route for route in with_user if route["operator_gated"]]
    without_owner = [route for route in with_user
                     if not route["owner_scoped"] and not route["operator_gated"]]
    print(f"routes total {len(routes)} · with auth {len(with_user)} · "
          f"owner-scoped {len(with_user) - len(gated) - len(without_owner)} · "
          f"operator-token {len(gated)} · neither {len(without_owner)}")
    for route in without_owner[:20]:
        print(f"  {route['method']:5s} {route['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
