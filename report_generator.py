"""Renderização e salvamento organizado do relatório HTML profissional."""

from __future__ import annotations

import json
import shutil
from datetime import timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from analyzer import AnalysisResult
from models import AnalyticsSnapshot

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def generate_html_report(
    snapshot: AnalyticsSnapshot,
    analysis: AnalysisResult,
    output_dir: Path,
) -> tuple[Path, Path]:
    """Gera o relatório HTML na pasta organizada por ano-mês e atualiza 'ultimo_relatorio.html'."""
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("relatorio.html")

    prev_day = snapshot.reference_date - timedelta(days=1)
    is_intraday = snapshot.reference_date >= snapshot.generated_at.date()

    html = template.render(
        site_name=snapshot.site_name,
        site_url=snapshot.site_url,
        property_id=snapshot.property_id,
        measurement_id=snapshot.measurement_id,
        is_demo=snapshot.is_demo,
        is_intraday=is_intraday,
        reference_date_br=snapshot.reference_date.strftime("%d/%m/%Y"),
        previous_date_br=prev_day.strftime("%d/%m/%Y"),
        week_range_br=(
            f"{snapshot.week_current_start.strftime('%d/%m')} a "
            f"{snapshot.week_current_end.strftime('%d/%m/%Y')}"
        ),
        prev_week_range_br=(
            f"{snapshot.week_previous_start.strftime('%d/%m')} a "
            f"{snapshot.week_previous_end.strftime('%d/%m/%Y')}"
        ),
        generated_at_br=snapshot.generated_at.strftime("%d/%m/%Y às %H:%M"),
        generated_time_br=snapshot.generated_at.strftime("%H:%M"),
        analysis=analysis,
        daily_chart_json=json.dumps(analysis.daily_chart_data, ensure_ascii=False),
    )

    month_folder = output_dir / snapshot.reference_date.strftime("%Y-%m")
    month_folder.mkdir(parents=True, exist_ok=True)

    suffix = "_demo" if snapshot.is_demo else ""
    dated_filename = f"relatorio_negociagestao_{snapshot.reference_date.strftime('%Y-%m-%d')}{suffix}.html"
    dated_path = month_folder / dated_filename
    dated_path.write_text(html, encoding="utf-8")

    latest_path = output_dir / "ultimo_relatorio.html"
    shutil.copyfile(dated_path, latest_path)

    # Mantém index.html na raiz de relatorios/ para link limpo (ex.: http://localhost:8088/)
    index_path = output_dir / "index.html"
    shutil.copyfile(dated_path, index_path)

    _append_history_index(snapshot=snapshot, analysis=analysis, report_path=dated_path, output_dir=output_dir)

    return dated_path, latest_path


def _append_history_index(
    snapshot: AnalyticsSnapshot,
    analysis: AnalysisResult,
    report_path: Path,
    output_dir: Path,
) -> None:
    """Registra histórico simples de execuções em JSON para auditoria e rastreabilidade."""
    history_file = output_dir / "historico_execucoes.json"
    entries: list[dict] = []
    if history_file.is_file():
        try:
            entries = json.loads(history_file.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            entries = []

    entries.append(
        {
            "generated_at": snapshot.generated_at.isoformat(timespec="seconds"),
            "reference_date": snapshot.reference_date.isoformat(),
            "mode": "demo" if snapshot.is_demo else "ga4",
            "day_users": snapshot.day_current.active_users,
            "week_users": snapshot.week_current.active_users,
            "week_engagement_rate": round(snapshot.week_current.engagement_rate, 2),
            "marketing_score": analysis.score,
            "status": analysis.status_label,
            "report_file": str(report_path.relative_to(output_dir)),
        }
    )
    # Mantém as últimas 180 execuções
    history_file.write_text(
        json.dumps(entries[-180:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
