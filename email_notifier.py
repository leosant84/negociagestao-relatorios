"""Envio de e-mail executivo diário ('Desempenho Analytcs') com link do relatório HTML."""

from __future__ import annotations

import smtplib
import ssl
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from analyzer import AnalysisResult, format_int, format_pct
from config import AppConfig
from models import AnalyticsSnapshot
from publisher import PublishResult


def build_email_html(
    snapshot: AnalyticsSnapshot,
    analysis: AnalysisResult,
    publish_result: PublishResult,
) -> str:
    """Monta corpo HTML responsivo e executivo do e-mail na identidade NegocIA Gestão."""
    ref_date_br = snapshot.reference_date.strftime("%d/%m/%Y")
    is_intraday = snapshot.reference_date >= snapshot.generated_at.date()
    day_badge_label = (
        f"Hoje (parcial até {snapshot.generated_at.strftime('%H:%M')})"
        if is_intraday
        else "Dia fechado"
    )
    week_range = (
        f"{snapshot.week_current_start.strftime('%d/%m')} a "
        f"{snapshot.week_current_end.strftime('%d/%m/%Y')}"
    )

    badge_colors = {
        "positive": ("#ecfdf5", "#059669", "#a7f3d0"),
        "neutral": ("#eff6ff", "#2563eb", "#bfdbfe"),
        "warning": ("#fffbeb", "#d97706", "#fde68a"),
    }
    badge_bg, badge_fg, badge_bd = badge_colors.get(
        analysis.status_tone, ("#ecfdf5", "#059669", "#a7f3d0")
    )

    top_cities = analysis.cities_enriched[:5]
    if top_cities:
        cities_rows = "".join(
            f"""
            <tr>
              <td style="padding:7px 0;border-bottom:1px solid #f1f5f9;font-size:13px;color:#0f172a;font-weight:600;">{c['city']}</td>
              <td style="padding:7px 0;border-bottom:1px solid #f1f5f9;font-size:12px;color:#64748b;">{c['location_sub']}</td>
              <td style="padding:7px 0;border-bottom:1px solid #f1f5f9;font-size:13px;color:#0f172a;text-align:right;font-weight:700;">{c['users']}</td>
            </tr>
            """
            for c in top_cities
        )
        cities_block = f"""
        <div style="margin-top:20px;padding:16px 18px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;">
          <div style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#475569;margin-bottom:8px;">
            Principais Cidades (7 dias)
          </div>
          <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
            {cities_rows}
          </table>
        </div>
        """
    else:
        cities_block = ""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Desempenho Analytcs</title>
</head>
<body style="margin:0;padding:24px 12px;background-color:#f1f5f9;font-family:'Segoe UI',Arial,sans-serif;color:#0f172a;">
  <table width="100%" cellpadding="0" cellspacing="0" style="max-width:620px;margin:0 auto;background:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #e2e8f0;">
    <tr>
      <td style="background:linear-gradient(135deg,#0f172a 0%,#065f46 100%);padding:26px 28px;color:#ffffff;">
        <div style="font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#a7f3d0;margin-bottom:6px;">
          Relatório Diário • Google Analytics 4 ({snapshot.measurement_id})
        </div>
        <h1 style="margin:0;font-size:22px;font-weight:800;line-height:1.25;">
          Desempenho Analytcs — Negoc<span style="color:#34d399;">IA</span> Gestão
        </h1>
        <div style="margin-top:8px;font-size:13px;color:rgba(255,255,255,0.85);">
          {day_badge_label}: <strong>{ref_date_br}</strong> &nbsp;•&nbsp; Últimos 7d: <strong>{week_range}</strong>
        </div>
      </td>
    </tr>

    <tr>
      <td style="padding:26px 28px;">
        <div style="display:inline-block;padding:4px 12px;border-radius:999px;font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;background:{badge_bg};color:{badge_fg};border:1px solid {badge_bd};margin-bottom:10px;">
          {analysis.status_label} • Score {analysis.score}/100
        </div>

        <h2 style="margin:0 0 8px;font-size:18px;font-weight:700;color:#0f172a;line-height:1.35;">
          {analysis.headline}
        </h2>
        <p style="margin:0 0 22px;font-size:14px;color:#475569;line-height:1.55;">
          {analysis.subheadline}
        </p>

        <!-- Resumo em 4 KPIs -->
        <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:separate;border-spacing:8px 0;margin:0 -8px 20px;">
          <tr>
            <td width="25%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 10px;text-align:center;">
              <div style="font-size:11px;color:#64748b;font-weight:600;">Usuários (Dia)</div>
              <div style="font-size:22px;font-weight:800;color:#0f172a;margin-top:4px;">{format_int(snapshot.day_current.active_users)}</div>
            </td>
            <td width="25%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 10px;text-align:center;">
              <div style="font-size:11px;color:#64748b;font-weight:600;">Usuários (7d)</div>
              <div style="font-size:22px;font-weight:800;color:#0f172a;margin-top:4px;">{format_int(snapshot.week_current.active_users)}</div>
            </td>
            <td width="25%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 10px;text-align:center;">
              <div style="font-size:11px;color:#64748b;font-weight:600;">Sessões (7d)</div>
              <div style="font-size:22px;font-weight:800;color:#0f172a;margin-top:4px;">{format_int(snapshot.week_current.sessions)}</div>
            </td>
            <td width="25%" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 10px;text-align:center;">
              <div style="font-size:11px;color:#64748b;font-weight:600;">Engajamento</div>
              <div style="font-size:22px;font-weight:800;color:#059669;margin-top:4px;">{format_pct(snapshot.week_current.engagement_rate)}</div>
            </td>
          </tr>
        </table>

        <!-- CTA com o link principal -->
        <div style="text-align:center;margin:24px 0 14px;">
          <a href="{publish_result.dated_url}" target="_blank" rel="noopener noreferrer"
             style="display:inline-block;background:#059669;color:#ffffff;text-decoration:none;font-weight:700;font-size:15px;padding:14px 28px;border-radius:10px;">
            Abrir Relatório Completo HTML &rarr;
          </a>
        </div>

        <div style="text-align:center;font-size:12px;color:#64748b;line-height:1.6;">
          Link do dia: <a href="{publish_result.dated_url}" style="color:#059669;">{publish_result.dated_url}</a><br/>
          Painel sempre atualizado: <a href="{publish_result.public_url}" style="color:#059669;">{publish_result.public_url}</a>
        </div>

        {cities_block}
      </td>
    </tr>

    <tr>
      <td style="background:#f8fafc;border-top:1px solid #e2e8f0;padding:16px 28px;font-size:11.5px;color:#64748b;text-align:center;">
        Enviado automaticamente pelo Apache Airflow (08:00, 12:00, 16:00 e 22:00 BRT) • {snapshot.site_name} ({snapshot.site_url})
      </td>
    </tr>
  </table>
</body>
</html>"""


def build_email_plain(
    snapshot: AnalyticsSnapshot,
    analysis: AnalysisResult,
    publish_result: PublishResult,
) -> str:
    """Versão texto simples de fallback do e-mail."""
    ref_date_br = snapshot.reference_date.strftime("%d/%m/%Y")
    return (
        f"Desempenho Analytcs — {snapshot.site_name} ({ref_date_br})\n"
        f"Status: {analysis.status_label} (Score {analysis.score}/100)\n"
        f"{analysis.headline}\n\n"
        f"Usuários no Dia: {format_int(snapshot.day_current.active_users)}\n"
        f"Usuários na Semana (7d): {format_int(snapshot.week_current.active_users)}\n"
        f"Sessões (7d): {format_int(snapshot.week_current.sessions)}\n"
        f"Engajamento Semanal: {format_pct(snapshot.week_current.engagement_rate)}\n\n"
        f"Link do relatório do dia: {publish_result.dated_url}\n"
        f"Link sempre atualizado: {publish_result.public_url}\n"
    )


def send_performance_email(
    config: AppConfig,
    snapshot: AnalyticsSnapshot,
    analysis: AnalysisResult,
    publish_result: PublishResult,
    report_html_path: Path,
    dry_run: bool = False,
) -> Path | None:
    """Envia o e-mail com assunto 'Desempenho Analytcs' e link do relatório (ou salva prévia em dry_run)."""
    html_body = build_email_html(snapshot, analysis, publish_result)
    plain_body = build_email_plain(snapshot, analysis, publish_result)

    preview_path = config.output_dir / "ultimo_email_preview.html"
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    preview_path.write_text(html_body, encoding="utf-8")

    if dry_run:
        return preview_path

    if not config.is_email_configured:
        raise ValueError(
            "Configuração SMTP incompleta no arquivo .env. "
            "Preencha SMTP_HOST, SMTP_USER, SMTP_PASSWORD e EMAIL_TO."
        )

    recipients = [addr.strip() for addr in config.email_to.split(",") if addr.strip()]
    if not recipients:
        raise ValueError("EMAIL_TO está vazio no arquivo .env.")

    msg = MIMEMultipart("mixed")
    msg["Subject"] = config.email_subject
    msg["From"] = config.email_from or config.smtp_user
    msg["To"] = ", ".join(recipients)

    alternative = MIMEMultipart("alternative")
    alternative.attach(MIMEText(plain_body, "plain", "utf-8"))
    alternative.attach(MIMEText(html_body, "html", "utf-8"))
    msg.attach(alternative)

    if config.email_attach_html and report_html_path.is_file():
        attachment = MIMEApplication(
            report_html_path.read_bytes(),
            _subtype="html",
        )
        attachment.add_header(
            "Content-Disposition",
            "attachment",
            filename=report_html_path.name,
        )
        msg.attach(attachment)

    context = ssl.create_default_context()
    if config.smtp_port == 465:
        with smtplib.SMTP_SSL(config.smtp_host, config.smtp_port, context=context, timeout=30) as server:
            server.login(config.smtp_user, config.smtp_password)
            server.sendmail(msg["From"], recipients, msg.as_string())
    else:
        with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(config.smtp_user, config.smtp_password)
            server.sendmail(msg["From"], recipients, msg.as_string())

    return preview_path
