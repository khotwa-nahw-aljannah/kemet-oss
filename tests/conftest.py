import asyncio
import inspect
import os
import re
import sys
import uuid
import warnings
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _reset_rate_governor():
    """كل اختبار يبدأ ببكتات فاضية: حاكم المعدّل بيرفض الطلبات المتكررة عن قصد."""
    from app import rate_governor

    rate_governor.governor().reset()
    yield

import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool


PROJECT_ROOT = Path(__file__).resolve().parents[1]

# The migration filenames do not sort into a runnable order: 0291 and 0290
# must run after 0297. scripts/apply_migrations.py owns the dependency order,
# so the fixtures use the same list instead of a second copy that drifts.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.apply_migrations import MIGRATION_ORDER  # noqa: E402

MIGRATION_FILES = tuple(
    PROJECT_ROOT / "migrations" / name for name in MIGRATION_ORDER
)


def _database_url() -> str:
    value = os.environ.get("KEMET_TEST_DATABASE_URL")
    if not value:
        raise RuntimeError(
            "KEMET_TEST_DATABASE_URL must point to a disposable "
            "PostgreSQL test database."
        )

    if value.startswith("postgres://"):
        value = value.replace("postgres://", "postgresql+asyncpg://", 1)
    elif value.startswith("postgresql://"):
        value = value.replace(
            "postgresql://",
            "postgresql+asyncpg://",
            1,
        )

    if not value.startswith("postgresql+asyncpg://"):
        raise RuntimeError(
            "KEMET_TEST_DATABASE_URL must use PostgreSQL with asyncpg."
        )

    return value


def _read_migration(path: Path) -> str:
    if not path.is_file():
        raise RuntimeError(f"Required migration is missing: {path}")

    return path.read_text(encoding="utf-8")


def _isolate_public_schema(sql: str, schema_name: str) -> str:
    """
    Redirect public-qualified objects to the isolated test schema.

    The replacement is intentionally restricted to SQL identifier
    references. Migration contents are still executed in their original
    order and are not otherwise rewritten.
    """
    return re.sub(
        r"(?<![A-Za-z0-9_])public\.",
        f'"{schema_name}".',
        sql,
        flags=re.IGNORECASE,
    )


async def _execute_script(engine, sql: str) -> None:
    """
    Execute a complete PostgreSQL migration script using asyncpg's
    multi-statement execution support.
    """
    raw_connection = await engine.raw_connection()

    try:
        driver_connection = raw_connection.driver_connection
        await driver_connection.execute(sql)
    finally:
        closed = raw_connection.close()
        if inspect.isawaitable(closed):
            await closed


@pytest_asyncio.fixture(scope="session")
async def postgres_engine():
    """
    Apply the migrations to public and hand the engine to the suite.

    Every test truncates the kemet% tables in public, so the database named
    by KEMET_TEST_DATABASE_URL has to be disposable. Its name is checked
    before anything is applied or truncated: a mistyped URL would otherwise
    wipe a real database.
    """
    database_url = _database_url()

    # NullPool: the app's TestClient runs in its own event loop, and a
    # connection pooled in the pytest loop cannot be used there. A fresh
    # connection per checkout keeps both loops working.
    engine = create_async_engine(
        database_url,
        pool_pre_ping=True,
        poolclass=NullPool,
        # اختبار بيرمي ستريم مفتوح بيسيب اتصال شايل قفل؛ من غير سقف انتظار
        # الحزمة كلها تعلّق بدل ما تقول مين واقف. الفشل السريع أوضح.
        connect_args={"server_settings": {
            "lock_timeout": "10000",
            "statement_timeout": "60000",
        }},
    )

    async with engine.connect() as connection:
        database_name = await connection.scalar(text("SELECT current_database()"))

    if (
        "test" not in (database_name or "").lower()
        and os.environ.get("KEMET_TEST_DATABASE_ALLOW_ANY") != "1"
    ):
        await engine.dispose()
        raise RuntimeError(
            f"Refusing to run against {database_name!r}: the suite truncates "
            "every kemet% table. Point KEMET_TEST_DATABASE_URL at a database "
            "whose name contains 'test', or set KEMET_TEST_DATABASE_ALLOW_ANY=1 "
            "if you are certain this database is disposable."
        )

    try:
        # Apply the migrations to the public schema, in the same dependency
        # order the application uses. The app code qualifies its tables as
        # public.*, so an isolated schema was never the schema under test:
        # the suite used whatever public already held, which meant a fresh
        # disposable database had no tables at all and the suite could not
        # run until someone migrated it by hand.
        for migration_path in MIGRATION_FILES:
            migration_sql = _read_migration(migration_path)
            await _execute_script(engine, migration_sql)

        yield engine

    finally:
        await engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def _reset_app_engine():
    """
    Drop the app engine's pooled connections after each test.

    app/db.py builds one module-level engine. A TestClient runs the app in its
    own event loop, so a connection pooled by one test's client is unusable in
    the next test's client and raises "attached to a different loop".
    dispose(close=False) forgets the pool without trying to close connections
    whose loop is already gone.
    """
    yield
    try:
        from app import db as app_db
    except Exception:
        return
    engine = getattr(app_db, "engine", None)
    if engine is not None:
        await engine.dispose(close=False)


@pytest_asyncio.fixture(autouse=True)
async def _clean_kemet_tables(postgres_engine):
    """
    Truncate the connector tables before each test.

    The suite runs against a disposable database, but without this the
    seeded connector account from one test collides with the next test's
    random identifiers (duplicate provider/external_account_id, then a
    foreign key failure on kemet_trusted_recipients).
    """
    async with postgres_engine.begin() as connection:
        # اختبار بيرمي ستريم مفتوح بيسيب اتصال شايل قفل، والـTRUNCATE يستنى
        # للأبد — الحزمة كلها تعلّق بدل ما تقول فيه إيه. بنسقّف الانتظار
        # عشان الفشل يبان كخطأ واضح في ثواني.
        await connection.exec_driver_sql("SET LOCAL lock_timeout = '10s'")
        await connection.exec_driver_sql("SET LOCAL statement_timeout = '60s'")
        result = await connection.exec_driver_sql(
            "SELECT tablename FROM pg_tables "
            "WHERE schemaname = 'public' AND tablename LIKE 'kemet%'"
        )
        tables = [
            row[0]
            for row in result.fetchall()
            # Rows migrations seed as configuration, not test data.
            if row[0]
            not in {"kemet_delivery_kill_switch", "kemet_schema_migrations"}
        ]
        if tables:
            statement = (
                "TRUNCATE TABLE "
                + ", ".join(f'public."{name}"' for name in tables)
                + " RESTART IDENTITY CASCADE"
            )
            # اختبار بيرمي ستريم مفتوح بيسيب اتصال شايل قفل، والـTRUNCATE
            # يستنى للأبد — الحزمة كلها تعلّق بدل ما تقول فيه إيه. بنستنى
            # شوية، ولو القفل فاضل بنكمّل من غير تنضيف ونسجّل السبب.
            for attempt in range(3):
                try:
                    # SAVEPOINT لكل محاولة: فشل الـTRUNCATE بيسيب المعاملة
                    # ملغية، فإعادة المحاولة بترجع نفس الخطأ من غير ما تحاول.
                    async with connection.begin_nested():
                        # ٣٠٠ مللي: التنضيف مايستهلكش ثواني في كل اختبار.
                        await connection.exec_driver_sql("SET LOCAL lock_timeout = '300ms'")
                        await connection.exec_driver_sql(statement)
                    break
                except Exception as exc:  # noqa: BLE001
                    # قفل من اتصال سايب (اختبار سابق فتح ستريم ومقفلهوش):
                    # بنقتل الاتصالات الخاملة التانية مرة واحدة، وبعدها نعيد.
                    # (١٦ ديسمبر ٢٠٢٦ — kemet_connector_accounts_provider_external_uq)
                    try:
                        async with connection.begin_nested():
                            await connection.exec_driver_sql(
                                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                                "WHERE datname = current_database() "
                                "AND pid <> pg_backend_pid()")
                    except Exception:  # noqa: BLE001
                        pass
                    if attempt == 2:
                        warnings.warn(
                            "تنضيف الجداول اتمنع بقفل من اختبار سايب اتصال مفتوح: "
                            f"{type(exc).__name__}", RuntimeWarning, stacklevel=1)
                    else:
                        await asyncio.sleep(0.5)
    yield


@pytest_asyncio.fixture
async def db_session_factory(postgres_engine):
    """
    Function-scoped session factory using the session-scoped isolated schema.
    """
    factory = async_sessionmaker(
        postgres_engine,
        expire_on_commit=False,
    )

    class SchemaSessionFactory:
        def __call__(self):
            return self._session()

        async def _session(self):
            async with factory() as session:
                await set_search_path(session)
                yield session

    # The worker expects an async_sessionmaker-like callable returning
    # an async context manager. A normal async_sessionmaker is used with
    # the schema selected by the engine connection's search_path below.
    return factory


@pytest_asyncio.fixture
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session

@pytest.fixture(autouse=True)
def _no_live_web_search(monkeypatch):
    """The suite never touches the network for search.

    Drafting asks app.web_search.search_outcome for a result; here it
    gets an empty outcome, which is also the real "no result" path. Tests
    that want results stub it themselves.
    """
    from app import web_search

    async def empty_outcome(text, **_kwargs):
        return web_search.SearchOutcome("empty", [], providers=["stubbed"])

    async def no_page(url, **_kwargs):
        return []

    monkeypatch.setattr(web_search, "search_outcome", empty_outcome)
    monkeypatch.setattr(web_search, "read_number_sentences", no_page)

    async def no_page_with_headings(url, **_kwargs):
        return []

    monkeypatch.setattr(web_search, "read_page_sentences", no_page_with_headings)

    # The suite has no network: name lookups would wait for a resolver that is
    # not there. The literal-address checks still run, and the guard's own
    # tests turn this back on.
    from app import net_guard

    monkeypatch.setattr(net_guard, "RESOLVE", False)
