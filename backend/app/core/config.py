"""Application settings, read from environment variables (and `.env` in development).

Every setting the app needs is declared here and validated at startup, so a missing or
unsafe production value stops the process before it serves traffic.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "staging", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Environment = "development"
    app_name: str = "Studio Slate API"
    log_level: str = "INFO"
    log_json: bool = True

    # Database (postgresql+asyncpg://...)
    database_url: str
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_echo: bool = False

    # Web
    frontend_url: str = "http://localhost:3000"
    # Where Help & FAQ questions are emailed (the Studio Slate team); unset: they wait in /admin only.
    support_email: str | None = None
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    max_request_body_bytes: int = 1_048_576  # uploads go directly to storage, never through the API

    # Sessions and cookies (ADR 0004)
    secret_key: SecretStr
    session_cookie_name: str = "sid"
    csrf_cookie_name: str = "csrf_token"
    cookie_secure: bool = True
    cookie_domain: str | None = None
    session_max_age_days: int = 30
    session_idle_days: int = 7

    # Rate limiting
    rate_limit_enabled: bool = True

    # Local end-to-end runs only: an in-memory Google Drive stands in for studios' Drives, so photos
    # upload "straight to Drive" without a Google account. Works only where the dev tools do.
    drive_fake: bool = False

    # Messaging
    email_provider: Literal["console", "resend"] = "console"
    # Platform name shown in emails and messages (the web app reads NEXT_PUBLIC_PRODUCT_NAME)
    product_name: str = "Studio Slate"
    # Studio Slate's own Google review link, offered on guest pages (never when the studio is white-label)
    slate_review_url: str | None = None
    email_from: str = "Studio Slate <no-reply@localhost>"
    resend_api_key: SecretStr | None = None
    # "off" until a provider is approved (beta): phone sign-in is hidden and refused
    sms_provider: Literal["console", "msg91", "off"] = "console"
    msg91_auth_key: SecretStr | None = None
    msg91_otp_template_id: str | None = None
    http_timeout_seconds: float = 10.0
    # "off" until WhatsApp Business is approved: guests sign in with Google, WhatsApp sends are skipped
    whatsapp_provider: Literal["console", "meta", "off"] = "console"
    whatsapp_token: SecretStr | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_language: str = "en"
    # Automatic WhatsApp payment reminders (template messages, billed per send; owner decision O5,
    # 2026-12-08): off until the studio turns them on, then capped per studio per calendar month.
    # Which plans send them, and how many automatic WhatsApp messages a month, is plan config
    # (entitlements). This is only a platform-wide ceiling on top. Drafts are free and never counted.
    auto_reminder_monthly_cap: int = Field(default=5000, ge=0)

    # AI data entry (screenshots and pasted text into draft records). "fake" returns fixed drafts
    # for development and tests; "off" hides the feature; "anthropic" calls the Claude API.
    ai_provider: Literal["off", "fake", "anthropic"] = "fake"
    anthropic_api_key: SecretStr | None = None
    # Haiku by default: every model call spends one of the studio's AI credits, so cost per call
    # matters more than the last bit of quality.
    ai_model: str = "claude-haiku-5-5"
    assistant_provider: Literal["inherit", "off", "anthropic", "sarvam", "ollama"] = "inherit"
    sarvam_api_key: SecretStr | None = None
    sarvam_assistant_model: Literal["sarvam-105b", "sarvam-105b-conversations"] = "sarvam-105b-conversations"
    ollama_base_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:11434")
    search_embedding_url: AnyHttpUrl | None = None
    ollama_assistant_model: str = Field(default="qwen3.5:4b", min_length=1)
    ollama_assistant_keep_alive: int = Field(default=-1, ge=-1)
    # With assistant_provider=ollama: an Anthropic model that answers when the local model times out
    # or fails (needs anthropic_api_key). None = local only. ADR 0019 (proposed).
    assistant_cloud_fallback_model: str | None = None
    assistant_history_retention_days: int = Field(default=30, ge=1, le=365)
    assistant_inference_concurrency: int = Field(default=1, ge=1, le=16)
    whisper_base_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:8088")
    whisper_translation_base_url: AnyHttpUrl | None = None
    shruti_hindi_model_dir: Path | None = None

    @property
    def assistant_backend(self) -> Literal["off", "anthropic", "sarvam", "ollama"]:
        if self.assistant_provider == "inherit":
            return "anthropic" if self.ai_provider == "anthropic" else "off"
        return self.assistant_provider

    # Google sign-in
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    api_public_url: str = "http://localhost:3000"  # origin the browser uses to reach /api

    # Object storage (ADR 0005 / STORAGE_DESIGN.md)
    storage_provider: Literal["local", "r2"] = "local"
    storage_local_dir: str = ".local/storage"
    # Local storage only: the origin uploads are PUT to. Empty = api_public_url. In development set
    # it to the API itself (http://localhost:8000) so photo bytes skip the Next.js dev proxy, which
    # cuts request bodies off at 10 MB and then fails with a 500 (R2 upload links never use it).
    storage_local_upload_url: str | None = None
    r2_account_id: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: SecretStr | None = None
    r2_bucket: str | None = None
    signed_url_ttl_seconds: int = 600

    # Encryption at rest for third-party tokens (Fernet key); required in production
    encryption_key: SecretStr | None = None

    # Google Drive (originals; ADR 0005). Uses the Google OAuth client above.
    drive_root_folder_name: str = "Studio Photos"
    google_api_key: str | None = None  # browser key for Google Picker (Drive import)

    # Face AI (ADR 0006/0012). mock = deterministic, for development and tests only.
    face_provider: Literal["mock", "onnx"] = "mock"
    face_detector_model: str | None = None  # YuNet .onnx
    face_embedder_model: str | None = None  # AuraFace-v1 / fine-tuned .onnx (112x112 in, 512-d out)
    face_model_version: str = "auraface-v1"  # stored with every faceprint; fine-tuned: "alash-face-r2"
    # Thresholds are floors: each event calibrates its own (faces in one photo are different people)
    # and is never looser than these. Fine-tuned round 2 model on held-out weddings: 0.62 / 0.44.
    face_threshold_sure: float = 0.45  # cosine similarity for "Your photos"
    face_threshold_maybe: float = 0.33  # lower bound for "Maybe you"
    face_min_size: int = 20  # smaller detections are ignored
    # FaceFinder detector (face benchmark winner: mirror + box fusion + native-resolution tiles)
    face_work_side: int = 2048
    face_tile: int = 960
    face_tile_overlap: int = 160
    face_tile_small_px: int = 64  # tiles only add faces smaller than this at work size
    # Tiles are ~90% of detection compute. "adaptive" tiles only group shots: the full pass finds
    # >= face_tile_group_faces faces, or any face smaller than face_tile_small_px at work size.
    face_tile_mode: Literal["adaptive", "always", "never"] = "adaptive"
    face_tile_group_faces: int = 6
    face_tile_trigger_score: float = 0.5  # full-pass candidates this confident count for the trigger
    face_mirror: bool = True  # mirrored full pass (cheap, kept)
    face_mirror_tiles: bool = False  # mirrored tiles double the tile cost for ~1% recall
    face_fuse_iou: float = 0.45
    face_det_score: float = 0.6  # YuNet makes junk boxes on decor below ~0.5 at full resolution
    # Quality gate: faces failing it are kept but can only appear under "Maybe you"
    face_match_px: int = 24
    face_min_blur: float = 15.0
    face_min_quality: float = 0.25
    # Event search
    face_group_link: float = 0.62  # people groups never link faces below this (relatives look alike)
    face_group_boost: bool = True  # a person's group can promote their darker / side-angle photos
    face_calibrate: bool = True
    # Per-event cut-offs = percentiles of same-photo (different-person) similarity. 99.9 / 99.5 measured on
    # a checked 3,865-photo wedding: every photo above the 99.5% level was the right person (2026-11-29).
    # People groups keep the stricter 99.99% + 0.02 level so relatives are not merged.
    face_sure_quantile: float = 99.9
    face_sure_margin: float = 0.0
    face_maybe_quantile: float = 99.5
    # Family-only galleries (face-only, no Spotlight): days after the couple submits before the 2048 px
    # copies of photos nobody picked are deleted (thumbnails stay; originals stay in Drive)
    gallery_trim_after_days: int = Field(default=14, ge=0)
    # Couple downloads of originals straight from the studio's Drive (never through our servers):
    # copies of picks or favourites are binned after drive_copy_days; at most drive_copy_sets_per_day
    # new copy sets per selector a day, each at most drive_copy_max_photos photos
    drive_copy_days: int = Field(default=7, ge=1)
    drive_copy_sets_per_day: int = Field(default=4, ge=1)
    drive_copy_max_photos: int = Field(default=1500, ge=1)
    # The export's Selected copies (duplicates of picked originals) go to the Drive bin this many
    # days after the last export, with reminders 7 days and 1 day before
    selected_copies_keep_days: int = Field(default=30, ge=2)

    # Payments (ADR 0011) and the platform's own GST details for subscription invoices
    razorpay_key_id: str | None = None
    razorpay_key_secret: SecretStr | None = None
    razorpay_webhook_secret: SecretStr | None = None
    trial_days: int = 14
    # The plan a new studio's trial runs on (its features and limits); falls back to the top public plan.
    trial_plan_code: str = "premium"
    # Days a studio keeps access after a failed renewal while Razorpay retries the charge
    subscription_grace_days: int = 7
    platform_legal_name: str = "Studio Platform"
    platform_gstin: str | None = None
    platform_state_code: str = "23"
    platform_address: str | None = None

    # Header holding the real client IP, set by the edge and impossible for clients to forge on
    # that path (Cloudflare: cf-connecting-ip). Empty = the socket peer (uvicorn proxy headers).
    client_ip_header: str | None = None

    # Optional error reporting (app/core/observability.py); empty = off
    sentry_dsn: SecretStr | None = None

    # Media
    upload_max_bytes: int = 200 * 1024 * 1024  # per original file (RAW files can be large)
    # How long an unfinished upload can be resumed (after a reload, shutdown or lost connection)
    upload_resume_seconds: int = 7 * 24 * 3600

    # Background jobs (ADR 0003). Eager runs jobs inside the request: development and tests only.
    jobs_eager: bool = False
    # With JOBS_EAGER: false waits for each job inside the request (tests); true runs it in the
    # background on the API process, a few at a time like a worker (development: fast requests).
    jobs_eager_background: bool = False
    jobs_eager_concurrency: int = 2

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def phone_sign_in_enabled(self) -> bool:
        return self.sms_provider != "off"

    @property
    def whatsapp_enabled(self) -> bool:
        return self.whatsapp_provider != "off"

    @property
    def dev_tools_enabled(self) -> bool:
        """Dev-only helpers (e.g. the console outbox) never run in staging or production."""
        return self.env in ("development", "test") and self.email_provider == "console"

    @model_validator(mode="after")
    def _check_safe_production(self) -> Settings:
        if self.env not in ("production", "staging"):
            return self
        problems: list[str] = []
        if len(self.secret_key.get_secret_value()) < 32:
            problems.append("SECRET_KEY must be at least 32 characters")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true")
        if self.jobs_eager:
            problems.append("JOBS_EAGER must be false")
        if "*" in self.cors_origins:
            problems.append("CORS_ORIGINS must not contain '*'")
        if self.email_provider == "console":
            problems.append("EMAIL_PROVIDER must not be console")
        if self.sms_provider == "console":
            problems.append("SMS_PROVIDER must not be console")
        if self.whatsapp_provider == "console":
            problems.append("WHATSAPP_PROVIDER must not be console")
        if self.drive_fake:
            problems.append("DRIVE_FAKE must be false")
        if self.whatsapp_provider == "meta" and not (self.whatsapp_token and self.whatsapp_phone_number_id):
            problems.append("WHATSAPP_TOKEN and WHATSAPP_PHONE_NUMBER_ID are required")
        if self.ai_provider == "fake":
            # Fixed drafts would be wrong data in production: the feature stays hidden instead.
            self.ai_provider = "off"
        if self.assistant_provider == "sarvam" and not self.sarvam_api_key:
            problems.append("SARVAM_API_KEY is required when ASSISTANT_PROVIDER=sarvam")
        if (
            self.assistant_provider == "anthropic"
            and not self.anthropic_api_key
            and self.ai_provider != "anthropic"
        ):
            problems.append("ANTHROPIC_API_KEY is required when ASSISTANT_PROVIDER=anthropic")
        if self.ai_provider == "anthropic" and not self.anthropic_api_key:
            problems.append("ANTHROPIC_API_KEY is required when AI_PROVIDER=anthropic")
        if self.storage_provider == "local":
            problems.append("STORAGE_PROVIDER must be r2")
        if not self.encryption_key:
            problems.append("ENCRYPTION_KEY is required")
        if self.face_provider == "mock":
            problems.append("FACE_PROVIDER must be onnx")
        if self.face_provider == "onnx" and not (self.face_detector_model and self.face_embedder_model):
            problems.append("FACE_DETECTOR_MODEL and FACE_EMBEDDER_MODEL are required")
        if self.email_provider == "resend" and not self.resend_api_key:
            problems.append("RESEND_API_KEY is required")
        if self.sms_provider == "msg91" and not (self.msg91_auth_key and self.msg91_otp_template_id):
            problems.append("MSG91_AUTH_KEY and MSG91_OTP_TEMPLATE_ID are required")
        if self.storage_provider == "r2" and not (
            self.r2_account_id and self.r2_access_key_id and self.r2_secret_access_key and self.r2_bucket
        ):
            problems.append("R2_* settings are required")
        if problems:
            raise ValueError("Unsafe configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
