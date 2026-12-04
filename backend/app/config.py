"""All configuration comes from environment variables (see .env.example)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Saath"
    env: str = "dev"  # dev | test | prod
    database_url: str = "postgresql+psycopg://saath:saath@localhost:5432/saath"
    secret_key: str = "change-me-in-production"
    public_url: str = "http://localhost:5173"

    # Sign-in
    google_client_id: str = ""
    allowed_email_domains: str = "goa.bits-pilani.ac.in"  # comma separated; empty = any domain
    admin_emails: str = ""  # comma separated
    dev_login: bool = False  # passwordless login for local development ONLY

    # Optional email notifications (in-app notifications always work)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    frontend_dist: str = "../frontend/dist"

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        # Hosts such as Render and Heroku hand out postgres:// URLs.
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def allowed_domains(self) -> set[str]:
        return {d.strip().lower() for d in self.allowed_email_domains.split(",") if d.strip()}

    @property
    def admins(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()
