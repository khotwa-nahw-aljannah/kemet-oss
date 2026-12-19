from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# d14-11: حدود الصوت من مصدر واحد (kemet_ext.transcribe)، مش قيمتين لنفس الحد.
from kemet_ext.transcribe import (  # noqa: E402
    MAX_BYTES as STT_MAX_BYTES,
    MAX_SECONDS as STT_MAX_SECONDS,
)


class Settings(BaseSettings):
    """
    KEMET runtime configuration.

    Keep credentials out of source control. Provider credentials are resolved
    separately by the secret resolver from explicit environment references.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "KEMET AI"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

    # PostgreSQL
    database_url: str = Field(
        default="postgresql+asyncpg://kemet:kemet@127.0.0.1:5432/kemet",
        alias="KEMET_DATABASE_URL",
    )
    # ١٧ ديسمبر ٢٠٢٦: الإجابة الواحدة بتحجز اتصال من المجمّع طول الستريم،
    # فتسجيل حساب وقف ٣٠ ثانية (pool_timeout) وبعدها ٥٠٠ لما اتنين بيقيسوا
    # في نفس الوقت. التوسيع أرخص من إرجاع الاتصال جوه المولّد — والتاني
    # جرّبناه وكسر كل ستريم. والانتظار القصير بيفشل بسرعة بدل ما يعلّق.
    database_pool_size: int = Field(default=20, ge=1, le=40)
    database_max_overflow: int = Field(default=20, ge=0, le=40)
    database_pool_timeout_seconds: int = Field(default=10, ge=1, le=120)
    database_pool_recycle_seconds: int = Field(default=900, ge=60)

    # Existing authenticated-session cookie contract
    session_cookie_name: str = Field(
        default="kemet_session",
        alias="KEMET_SESSION_COOKIE_NAME",
    )
    session_ttl_seconds: int = Field(
        default=60 * 60 * 24 * 14,
        ge=300,
        le=60 * 60 * 24 * 90,
    )
    session_secure: bool = Field(default=False, alias="KEMET_SESSION_SECURE")
    session_samesite: Literal["lax", "strict", "none"] = Field(
        default="lax",
        alias="KEMET_SESSION_SAMESITE",
    )

    # CSRF and browser origins
    csrf_cookie_name: str = "kemet_csrf"
    csrf_header_name: str = "x-kemet-csrf"
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        alias="KEMET_ALLOWED_ORIGINS",
    )

    # Provider webhook configuration
    telegram_webhook_secret: str | None = Field(
        default=None,
        alias="KEMET_TELEGRAM_WEBHOOK_SECRET",
    )
    meta_app_secret: str | None = Field(
        default=None,
        alias="KEMET_META_APP_SECRET",
    )

    # جوجل — قراءة بس، ومجاني: تقويم بلينك ICS السري (مفيش OAuth ومفيش مفتاح
    # API)، وجيميل عبر IMAP بكلمة سر تطبيق. القيم من البيئة/الخزنة، مش من الكود.
    calendar_ics_url: str = Field(default="", alias="KEMET_CALENDAR_ICS_URL")
    gmail_imap_user: str = Field(default="", alias="KEMET_GMAIL_IMAP_USER")
    gmail_imap_password: str = Field(default="", alias="KEMET_GMAIL_IMAP_PASSWORD")
    gmail_imap_host: str = Field(default="imap.gmail.com",
                                 alias="KEMET_GMAIL_IMAP_HOST")
    # بحث Tavily (الطبقة الأخيرة): مفتاح من الخزنة/البيئة، وسقف يومي في
    # `app/search_budget.py` عشان ماياكلش حصة بوت خطوة.
    tavily_api_key: str = Field(default="", alias="KEMET_TAVILY_API_KEY")
    # Serper (نتايج جوجل): الطبقة اللي بتلاقي صفحات المتاجر المصرية للأسعار.
    serper_api_key: str = Field(default="", alias="KEMET_SERPER_API_KEY")
    meta_verify_token: str | None = Field(
        default=None,
        alias="KEMET_META_VERIFY_TOKEN",
    )

    # Provider credentials must be referenced, not stored in database rows.
    # Supported reference form:
    # env://KEMET_SECRET_TELEGRAM_PRIMARY
    secret_manager_mode: Literal["environment"] = Field(
        default="environment",
        alias="KEMET_SECRET_MANAGER_MODE",
    )

    # Upload and request limits
    max_request_bytes: int = Field(
        default=2 * 1024 * 1024,
        ge=1024,
        le=25 * 1024 * 1024,
    )
    max_message_characters: int = Field(
        default=4096,
        ge=1,
        le=10000,
    )

    # Background worker defaults; one small worker is sufficient for local
    # development and small free-tier deployments.
    worker_poll_seconds: float = Field(default=2.0, ge=0.25, le=60)
    worker_batch_size: int = Field(default=5, ge=1, le=50)
    worker_lease_seconds: int = Field(default=60, ge=10, le=900)

    # Drafting brain. Any OpenAI-compatible chat-completions endpoint works:
    # Groq, Google AI Studio's compatibility layer, a local server. With no
    # key set the application still starts and records inbound messages; it
    # simply never drafts a reply, and /api/brain/status says so.
    llm_base_url: str = Field(default="", alias="KEMET_LLM_BASE_URL")
    llm_model: str = Field(default="", alias="KEMET_LLM_MODEL")
    llm_api_key: str = Field(default="", alias="KEMET_LLM_API_KEY")

    # The music app's key for /api/quran/resolve. Unset keeps the route closed:
    # it is a separate credential from the owner's session precisely so that a
    # player on a phone can reach nothing but surah resolution.
    app_api_key: str = Field(default="", alias="KEMET_APP_API_KEY")

    # Speech to text for inbound voice notes. Uses the same key and base URL
    # as the brain (Groq's Whisper endpoint by default), so one key powers
    # both. Caps keep a long or huge file from being sent at all.
    stt_model: str = Field(
        default="whisper-large-v3-turbo", alias="KEMET_STT_MODEL"
    )
    stt_max_bytes: int = Field(
        default=STT_MAX_BYTES, ge=1024, le=24 * 1024 * 1024,
        alias="KEMET_STT_MAX_BYTES",
    )
    stt_max_seconds: int = Field(
        default=STT_MAX_SECONDS, ge=5, le=900, alias="KEMET_STT_MAX_SECONDS"
    )
    stt_timeout_seconds: float = Field(
        default=20.0, ge=3, le=60, alias="KEMET_STT_TIMEOUT_SECONDS"
    )

    # Run the delivery worker inside the web server process (one service
    # on a host). Off by default; scripts/run_worker.py then runs separately.
    embed_worker: bool = Field(default=False, alias="KEMET_EMBED_WORKER")
    initiative: bool = Field(default=False, alias="KEMET_INITIATIVE")
    initiative_deliver: bool = Field(default=False, alias="KEMET_INITIATIVE_DELIVER")

    # Who may create an account. "open" (default, unchanged behaviour) or
    # "owner_only": once one account exists, /auth/register is refused.
    signup: str = Field(default="open", alias="KEMET_SIGNUP")

    # Replies drafted into this Telegram chat id (the owner's own private
    # chat) are approved automatically: there is nobody else to approve a
    # message back to the owner himself. Any other recipient still needs a
    # human approval.
    auto_reply_chat_id: str = Field(default="", alias="KEMET_AUTO_REPLY_CHAT_ID")

    # The owner's own WhatsApp number, digits only, in international form.
    # A reply drafted back to that one number is approved automatically for
    # the same reason as the Telegram chat id: there is nobody else to
    # approve a message to the owner himself.
    auto_reply_whatsapp_number: str = Field(
        default="", alias="KEMET_AUTO_REPLY_WHATSAPP_NUMBER"
    )

    # One conversation per person across the app, WhatsApp and Telegram:
    # a question asked on any surface is answered once and delivered on all
    # of that person's channels. On by default, and KEMET_UNIFIED_CHANNELS
    # still overrides it, so an explicit false restores the old
    # per-channel behaviour without a code change.
    unified_channels: bool = Field(
        default=True, alias="KEMET_UNIFIED_CHANNELS"
    )

    # Which owners get the app as a third surface of the unified turn. Empty
    # means nobody: the app surface is new, and the owner's decision is to try
    # it on one account before anyone else. "*" opens it to every owner.
    unified_app_owners: str = Field(
        default="", alias="KEMET_UNIFIED_APP_OWNERS"
    )

    # WhatsApp credentials supplied by the environment instead of the
    # settings screen. When both are present the WhatsApp connector account
    # is provisioned at startup, so an inbound can find its account and a
    # reply has a credential to send with. Never logged, never returned.
    whatsapp_token: str = Field(default="", alias="KEMET_WHATSAPP_TOKEN")
    whatsapp_phone_number_id: str = Field(
        default="", alias="KEMET_WHATSAPP_PHONE_NUMBER_ID"
    )

    # The public https address of this server, if the host provides one.
    # KEMET_PUBLIC_URL wins; Railway sets RAILWAY_PUBLIC_DOMAIN by itself.
    # Used only to pre-fill and auto-run the Telegram webhook connection.
    public_url: str = Field(default="", alias="KEMET_PUBLIC_URL")
    railway_public_domain: str = Field(default="", alias="RAILWAY_PUBLIC_DOMAIN")

    @property
    def suggested_public_url(self) -> str:
        explicit = (self.public_url or "").strip().rstrip("/")
        if explicit.startswith("https://"):
            return explicit
        domain = (self.railway_public_domain or "").strip()
        return f"https://{domain}" if domain else ""

    # Where the app keeps its own small files: the key that encrypts the
    # settings screen's API key, and (later) media. Back this directory up
    # with the database or the saved key becomes unreadable.
    data_dir: str = Field(default="./data", alias="KEMET_DATA_DIR")
    # Text to speech for rings. Optional: see requirements-optional.txt.
    tts_voice: str = Field(default="ar-EG-SalmaNeural", alias="KEMET_TTS_VOICE")
    tts_language: str = Field(default="ar", alias="KEMET_TTS_LANGUAGE")

    # Free image generation. Off by default: the owner turns it on when he
    # wants it, and every answer says what the free path cannot do. The
    # provider chain, its credentials and its honest limits live in
    # app/image_gen.py.
    image_gen: str = Field(default="off", alias="KEMET_IMAGE_GEN")
    # app/video_gen.py: the reel maker. Off until the owner turns it on.
    video_gen: str = Field(default="off", alias="KEMET_VIDEO_GEN")
    image_provider: str = Field(default="auto", alias="KEMET_IMAGE_PROVIDER")

    # Optional. When set it is used instead of the generated key file.
    settings_secret: str = Field(default="", alias="KEMET_SETTINGS_SECRET")
    llm_timeout_seconds: float = Field(default=25.0, ge=1, le=120)
    llm_max_tokens: int = Field(default=700, ge=32, le=8000)
    llm_temperature: float = Field(default=0.4, ge=0, le=2)
    llm_extract_memory: bool = Field(
        default=True,
        alias="KEMET_LLM_MEMORY_EXTRACTION",
    )

    # How much context a draft sees.
    brain_history_turns: int = Field(default=8, ge=0, le=40)
    brain_memory_items: int = Field(default=8, ge=0, le=40)

    @property
    def brain_enabled(self) -> bool:
        """
        True only when a base URL, a model and a key are all present.

        Callers use this instead of trying a request and failing: with no
        key the app must stay fully usable and only drafting is off.
        """
        return bool(
            self.llm_base_url.strip()
            and self.llm_model.strip()
            and self.llm_api_key.strip()
        )

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        value = value.strip()
        if value.startswith("postgres://"):
            value = "postgresql://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            value = "postgresql+asyncpg://" + value[len("postgresql://"):]
        return value

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, value):
        if isinstance(value, str):
            return [
                origin.strip().rstrip("/")
                for origin in value.split(",")
                if origin.strip()
            ]
        return value

    @model_validator(mode="after")
    def reject_insecure_samesite_none(self) -> "Settings":
        """
        Browsers silently drop a SameSite=None cookie that is not Secure.
        That combination does not fail loudly at runtime: sign-in appears to
        succeed and the next request arrives unauthenticated. Refuse it here
        instead of shipping a login nobody can keep.
        """
        if self.session_samesite == "none" and not self.session_secure:
            raise ValueError(
                "KEMET_SESSION_SAMESITE=none requires "
                "KEMET_SESSION_SECURE=true; browsers discard a "
                "SameSite=None cookie that is not marked Secure."
            )

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()