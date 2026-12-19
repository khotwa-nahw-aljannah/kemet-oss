"""تحميل مصادر المواد الشرعية في قاعدة الاختبار مرة واحدة (بدل كل جولة).

بيحمّل: مقاطع كتاب الفقه المخزّنة + بنك الأسئلة الشرعية المُخرَّج.
الاستخدام: PYTHONPATH=. python scripts/seed_sharia_test_db.py
"""

from __future__ import annotations

import asyncio
import os
import pathlib

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.brain import internal_docs


async def main() -> None:
    url = os.environ.get(
        "KEMET_TEST_DATABASE_URL",
        "postgresql+asyncpg://postgres@/kemet_appsurf_test?host=/tmp")
    engine = create_async_engine(url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    total = 0
    async with factory() as session:
        total += await internal_docs.seed(session)
        bank = pathlib.Path("data/sharia-bank-chunks.json")
        if bank.exists():
            total += await internal_docs.seed(session, bank)
    await engine.dispose()
    print("SEEDED", total)


if __name__ == "__main__":
    asyncio.run(main())
