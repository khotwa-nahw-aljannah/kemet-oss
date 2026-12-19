# KEMET AI

KEMET (كيميت) is an Arabic-first study assistant. One FastAPI backend sits behind
three doors: a Telegram bot, a WhatsApp Cloud API bot, and an installable web app.

## What works today

- It answers a student's question and shows the source it answered from.
- When a term is not in its index, it says it has no source instead of guessing.
- It remembers a student between conversations.
- It sends a reminder once, at the time it was asked for.
- It can build a small single-file HTML app on request and deliver the file.
- Telegram, WhatsApp and the web app all run on the same backend.

## What is not in this repository

- `data/` — the curriculum and book index the live service answers from. That
  content is not ours to redistribute, so it stays out. The schema, the indexing
  scripts and the retrieval code are here (`scripts/`, `app/brain/`).
- Deploy archives and payload dumps.
- Any credentials. Everything is read from environment variables; `.env.example`
  lists the names.

Without `data/` the service starts but has no curriculum to answer from.

## Layout

```
app/            FastAPI app: brain, adapters (Telegram, WhatsApp), outbox, auth, web routes
app/brain/      retrieval, drafting, claim ledger
app/adapters/   channel adapters
migrations/     SQL migrations
web/            installable PWA (index.html, app.js, styles.css, manifest, service worker)
scripts/        migrations, indexing and operational checks
tests/          pytest suite
docs/           API contract and internal notes
kemet_ext/      desktop/companion helpers
```

## Setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then fill in the values
```

PostgreSQL 15, then:

```bash
export KEMET_PSQL_URL="postgresql://kemet:kemet@localhost:5432/kemet"
python -m scripts.apply_migrations
uvicorn app.main:app --reload --port 8000
```

Open <http://localhost:8000/> for the web app. Tests: `pytest -q`.

## Fonts

`app/assets/fonts/` holds Noto Sans Arabic under the SIL Open Font License; the
license text is in `OFL.txt` next to the fonts.

## License

MIT — see [LICENSE](LICENSE). The license covers the code in this repository; it
does not grant rights to third-party content that is not included here.
