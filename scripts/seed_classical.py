"""تحميل الكتب الكلاسيكية من الكونسول، مش في إقلاع الخدمة.

التحميل داخل startup علّق الخدمة (٥٠٢) في ١٩ ديسمبر ٢٠٢٦. التشغيل هنا بيتم
مرة واحدة، والخدمة مابتستنّاش.
"""

import asyncio
import sys

sys.path.insert(0, ".")

from app.brain import classical_books  # noqa: E402
from app.db import SessionFactory  # noqa: E402


async def main() -> int:
    async with SessionFactory() as session:
        pages = await classical_books.seed(session)
    print(f"classical pages seeded: {pages}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
