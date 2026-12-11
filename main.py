"""Ponto de entrada da automação de performance Google Analytics 4 — NegocIA Gestão."""

from __future__ import annotations

import argparse
import sys
import webbrowser
from datetime import date, datetime, timedelta

from analyzer import analyze_snapshot, format_int, format_pct
from config import load_config
from demo_data import build_demo_snapshot
from email_notifier import send_performance_email
from publisher import publish_report
from report_generator import generate_html_report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Coleta indicadores diários, semanais, funil e cidades do Google Analytics 4 para "
            "negociagestao.com.br, gera o relatório HTML, publica na web e envia por e-mail."
        )
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Executa com dados simulados realistas para validação visual.",
    )
    parser.add_argument(
        "--date",
        dest="reference_date",
        default=None,
        help="Data de referência no formato AAAA-MM-DD. Padrão: hoje (acompanhamento no decorrer do dia).",
    )
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Publica o relatório HTML conforme REPORT_PUBLISH_MODE (github_pages, custom_url ou local).",
    )
    parser.add_argument(
        "--send-email",
        action="store_true",
        help="Envia o e-mail com o assunto configurado ('Desempenho Analytcs') e link do relatório.",
    )
    parser.add_argument(
        "--email-preview",
        action="store_true",
        help="Gera apenas a prévia HTML do e-mail em relatorios/ultimo_email_preview.html sem enviar SMTP.",
    )
    parser.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        help="Abre automaticamente o relatório HTML no navegador padrão após gerar.",
    )
    return parser.parse_args()


def _parse_reference_date(raw: str | None) -> date:
    if not raw:
        return date.today()
    try:
        return datetime.strptime(raw.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise SystemExit(
            f"Data inválida '{raw}'. Use o formato AAAA-MM-DD (ex: 2026-12-08)."
        ) from exc


def main() -> int:
    args = parse_args()
    config = load_config()
    ref_date = _parse_reference_date(args.reference_date)
    ref_label = "Dia em andamento (parcial)" if ref_date == date.today() else "Dia de referência (fechado)"

    print("=" * 68)
    print(f"  Automação Google Analytics 4 — {config.site_name}")
    print(f"  Site: {config.site_url} ({config.ga4_measurement_id})")
    print(f"  {ref_label}: {ref_date.strftime('%d/%m/%Y')}")
    print("=" * 68)

    if args.demo:
        print("[MODO DEMO] Gerando snapshot simulado do funil NegocIA Gestão...")
        snapshot = build_demo_snapshot(config=config, reference_date=ref_date)
    else:
        if not config.is_ga4_configured:
            print("\n[ATENÇÃO] Credenciais do Google Analytics 4 ainda não configuradas.")
            if not config.ga4_property_id:
                print("  - Falta definir GA4_PROPERTY_ID no arquivo .env")
            if not (
                config.has_service_account_json_env
                or config.has_env_credentials
                or config.has_json_credentials
                or config.has_oauth_token_env
                or config.has_oauth_token_file
                or config.has_oauth_client
            ):
                print(
                    "  - Configure GA4_SERVICE_ACCOUNT_JSON, GA4_OAUTH_TOKEN_JSON, "
                    "credenciais/oauth_client.json, GA4_CLIENT_EMAIL + GA4_PRIVATE_KEY "
                    f"ou {config.credentials_path}"
                )
            return 1

        print("[GA4] Conectando à Google Analytics Data API v1...")
        from ga4_client import GA4Client

        client = GA4Client(config)
        snapshot = client.fetch_snapshot(reference_date=ref_date)

    print("[ANÁLISE] Processando comparativos diários, semanais, funil, canais e cidades...")
    analysis = analyze_snapshot(snapshot)

    print("[HTML] Renderizando relatório profissional...")
    dated_path, latest_path = generate_html_report(
        snapshot=snapshot,
        analysis=analysis,
        output_dir=config.output_dir,
    )

    pub_result = None
    if args.publish or args.send_email or args.email_preview:
        print(f"[PUBLICAÇÃO] Modo '{config.report_publish_mode}'...")
        pub_result = publish_report(config, dated_path=dated_path, latest_path=latest_path)
        print(f"  • Link do dia     : {pub_result.dated_url}")
        print(f"  • Link atualizado : {pub_result.public_url}")

    if args.send_email or args.email_preview:
        assert pub_result is not None
        dry_run = bool(args.email_preview and not args.send_email)
        label = "PRÉVIA" if dry_run else "ENVIO SMTP"
        print(f"[E-MAIL - {label}] Assunto: '{config.email_subject}'...")
        preview_path = send_performance_email(
            config=config,
            snapshot=snapshot,
            analysis=analysis,
            publish_result=pub_result,
            report_html_path=dated_path,
            dry_run=dry_run,
        )
        print(f"  • Prévia salva em : {preview_path}")
        if not dry_run:
            print(f"  • Enviado para    : {config.email_to}")

    print("\nResumo da Execução:")
    print(f"  • Status de Marketing : {analysis.status_label} (Score {analysis.score}/100)")
    print(f"  • Usuários no Dia     : {format_int(snapshot.day_current.active_users)}")
    print(f"  • Usuários na Semana  : {format_int(snapshot.week_current.active_users)}")
    print(f"  • Engajamento Semanal : {format_pct(snapshot.week_current.engagement_rate)}")
    print(f"\nRelatório salvo em:")
    print(f"  • Histórico : {dated_path}")
    print(f"  • Mais atual: {latest_path}")

    if args.open_browser:
        webbrowser.open(latest_path.resolve().as_uri())

    return 0


if __name__ == "__main__":
    sys.exit(main())
