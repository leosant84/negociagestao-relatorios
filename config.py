"""Carregamento e validação de configurações do projeto NegocIA Gestão."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class AppConfig:
    ga4_property_id: str
    ga4_measurement_id: str
    ga4_client_email: str
    ga4_private_key: str
    ga4_service_account_json: str
    ga4_oauth_token_json: str
    credentials_path: Path
    oauth_client_path: Path
    oauth_token_path: Path
    site_name: str
    site_url: str
    output_dir: Path
    weekly_marketing_investment: float

    # Publicação Web (link enviado no e-mail)
    report_publish_mode: str  # "github_pages" | "custom_url" | "local"
    report_public_base_url: str
    report_publish_dir: Path | None
    github_pages_repo: str
    github_pages_branch: str
    github_token: str

    # Notificação por E-mail (SMTP)
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    email_from: str
    email_to: str
    email_subject: str
    email_attach_html: bool

    @property
    def has_oauth_client(self) -> bool:
        return self.oauth_client_path.is_file()

    @property
    def has_oauth_token_file(self) -> bool:
        return self.oauth_token_path.is_file()

    @property
    def has_oauth_token_env(self) -> bool:
        return bool(self.ga4_oauth_token_json)

    @property
    def has_service_account_json_env(self) -> bool:
        return bool(self.ga4_service_account_json)

    @property
    def has_env_credentials(self) -> bool:
        return bool(self.ga4_client_email and self.ga4_private_key)

    @property
    def has_json_credentials(self) -> bool:
        return self.credentials_path.is_file()

    @property
    def is_ga4_configured(self) -> bool:
        return bool(self.ga4_property_id) and (
            self.has_service_account_json_env
            or self.has_env_credentials
            or self.has_json_credentials
            or self.has_oauth_token_env
            or self.has_oauth_token_file
            or self.has_oauth_client
        )

    @property
    def is_email_configured(self) -> bool:
        return bool(
            self.smtp_host
            and self.smtp_user
            and self.smtp_password
            and self.email_to
        )


def _normalize_private_key(raw: str) -> str:
    """Normaliza quebras de linha literais (\\n) quando a chave vem de variável .env."""
    key = raw.strip()
    if (key.startswith('"') and key.endswith('"')) or (
        key.startswith("'") and key.endswith("'")
    ):
        key = key[1:-1]
    return key.replace("\\n", "\n").strip()


def _resolve_path(raw: str) -> Path:
    p = Path(raw)
    if not p.is_absolute():
        p = (BASE_DIR / p).resolve()
    return p


def _parse_bool(raw: str, default: bool = True) -> bool:
    val = (raw or "").strip().lower()
    if not val:
        return default
    return val in ("1", "true", "sim", "yes", "on")


def load_config(env_file: Path | None = None) -> AppConfig:
    """Lê variáveis do arquivo .env e retorna a configuração estruturada."""
    env_path = env_file or (BASE_DIR / ".env")
    load_dotenv(dotenv_path=env_path, override=True)

    property_id = os.getenv("GA4_PROPERTY_ID", "").strip()
    measurement_id = (
        os.getenv("GA4_MEASUREMENT_ID", "G-BWE8L92FPE").strip() or "G-BWE8L92FPE"
    )
    client_email = os.getenv("GA4_CLIENT_EMAIL", "").strip()
    private_key = _normalize_private_key(os.getenv("GA4_PRIVATE_KEY", ""))
    service_account_json = os.getenv("GA4_SERVICE_ACCOUNT_JSON", "").strip()
    oauth_token_json = os.getenv("GA4_OAUTH_TOKEN_JSON", "").strip()

    creds_path = _resolve_path(
        os.getenv(
            "GOOGLE_APPLICATION_CREDENTIALS",
            "credenciais/ga4-service-account.json",
        ).strip()
    )
    oauth_client_path = _resolve_path(
        os.getenv(
            "GA4_OAUTH_CLIENT_FILE",
            "credenciais/oauth_client.json",
        ).strip()
    )
    oauth_token_path = _resolve_path(
        os.getenv(
            "GA4_OAUTH_TOKEN_FILE",
            "credenciais/token.json",
        ).strip()
    )

    output_dir = _resolve_path(
        os.getenv("OUTPUT_DIR", "relatorios").strip() or "relatorios"
    )

    raw_investment = (
        os.getenv("WEEKLY_MARKETING_INVESTMENT", "0").strip().replace(",", ".")
    )
    try:
        investment = max(0.0, float(raw_investment or "0"))
    except ValueError:
        investment = 0.0

    raw_pub_dir = os.getenv("REPORT_PUBLISH_DIR", "").strip()
    publish_dir = _resolve_path(raw_pub_dir) if raw_pub_dir else None

    try:
        smtp_port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
    except ValueError:
        smtp_port = 587

    return AppConfig(
        ga4_property_id=property_id,
        ga4_measurement_id=measurement_id,
        ga4_client_email=client_email,
        ga4_private_key=private_key,
        ga4_service_account_json=service_account_json,
        ga4_oauth_token_json=oauth_token_json,
        credentials_path=creds_path,
        oauth_client_path=oauth_client_path,
        oauth_token_path=oauth_token_path,
        site_name=os.getenv("SITE_NAME", "NegocIA Gestão").strip() or "NegocIA Gestão",
        site_url=os.getenv("SITE_URL", "https://www.negociagestao.com.br/").strip()
        or "https://www.negociagestao.com.br/",
        output_dir=output_dir,
        weekly_marketing_investment=investment,
        report_publish_mode=os.getenv("REPORT_PUBLISH_MODE", "local").strip() or "local",
        report_public_base_url=os.getenv(
            "REPORT_PUBLIC_BASE_URL", "http://localhost:8088"
        ).strip(),
        report_publish_dir=publish_dir,
        github_pages_repo=os.getenv("GITHUB_PAGES_REPO", "").strip(),
        github_pages_branch=os.getenv("GITHUB_PAGES_BRANCH", "main").strip() or "main",
        github_token=os.getenv("GITHUB_TOKEN", "").strip(),
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com").strip() or "smtp.gmail.com",
        smtp_port=smtp_port,
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", "").strip(),
        email_from=os.getenv("EMAIL_FROM", "").strip(),
        email_to=os.getenv("EMAIL_TO", "").strip(),
        email_subject=os.getenv("EMAIL_SUBJECT", "Desempenho Analytcs").strip()
        or "Desempenho Analytcs",
        email_attach_html=_parse_bool(os.getenv("EMAIL_ATTACH_HTML", "true"), default=True),
    )
