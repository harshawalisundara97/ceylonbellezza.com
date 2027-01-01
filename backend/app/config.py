from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    test_database_url: str = ""
    jwt_secret_key: str
    # The old JWT_SECRET_KEY, for a while after changing it: see "If a secret leaks" in docs/RELEASE.md.
    two_step_previous_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    google_maps_api_key: str = ""
    resend_api_key: str = ""
    # Resend's shared test sender only delivers to the Resend account's own address.
    # Set a sender on a verified domain before real clients use the site.
    email_from: str = "Ceylon Bellezza <onboarding@resend.dev>"
    # Where to report server errors. Empty turns the reports off.
    alert_email: str = ""
    # Vercel sends it with its scheduled requests. Empty turns the reminders off.
    cron_secret: str = ""
    anthropic_api_key: str = ""
    # For the whole site, because every answer of the chat assistant costs money.
    chat_messages_per_day: int = 500
    frontend_url: str = "http://localhost:3000"
    # Raw database panel at /admin and the public API docs. Off unless asked for.
    enable_sqladmin: bool = False
    sqladmin_allow_edits: bool = False
    sqladmin_session_secret: str = ""
    enable_api_docs: bool = False
    # Vercel sets VERCEL=1 on its servers. It decides whether x-real-ip can be trusted.
    vercel: str = ""
    # Set by Vercel too. /health/ready shows it, so a release can be checked.
    vercel_git_commit_sha: str = ""

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
