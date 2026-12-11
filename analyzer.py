"""Motor de análise executiva: variações, funil NegocIA Gestão e diagnóstico de marketing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from models import AnalyticsSnapshot, ChannelMetrics

WEEKDAYS_PT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
WEEKDAYS_FULL_PT = [
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
]

CHANNEL_LABELS_PT = {
    "Paid Search": "Pesquisa Paga (Google Ads)",
    "Organic Search": "Busca Orgânica (Google)",
    "Paid Social": "Mídia Paga Social (Meta/Instagram)",
    "Organic Social": "Redes Sociais Orgânicas",
    "Direct": "Tráfego Direto",
    "Referral": "Referência (Outros Sites)",
    "Email": "E-mail Marketing",
    "Display": "Rede de Display",
    "Paid Video": "Vídeo Pago (YouTube Ads)",
    "Cross-network": "Campanhas Performance Max",
    "Unassigned": "Não Atribuído",
}

PAID_CHANNELS = {
    "Paid Search",
    "Paid Social",
    "Paid Video",
    "Paid Shopping",
    "Paid Other",
    "Display",
    "Cross-network",
}

DEVICE_LABELS_PT = {
    "mobile": "Celular (Mobile)",
    "desktop": "Computador (Desktop)",
    "tablet": "Tablet",
}

SECTION_META_PT = {
    "hero": ("Hero (1ª Dobra)", "Topo da página e proposta de valor"),
    "plataforma": ("Plataforma", "Apresentação dos recursos do sistema"),
    "calculadora": ("Calculadora", "Simulador interativo de retorno"),
    "plano": ("Plano & Preço", "Oferta, trial de 15 dias e assinatura"),
    "faq": ("FAQ", "Perguntas frequentes e quebra de objeções"),
}

MICRO_CONVERSION_META_PT = [
    ("cta_click", "Cliques em CTA", "Botões de chamada para ação na Landing Page"),
    ("calculator_used", "Calculadora Usada", "Interações com o simulador de ganhos"),
    ("faq_open", "FAQ Aberto", "Dúvidas expandidas pelos visitantes"),
    ("whatsapp_click", "Cliques no WhatsApp", "Início de contato direto pelo WhatsApp"),
]


def pct_change(current: float, previous: float) -> float | None:
    """Calcula variação percentual de current em relação a previous."""
    if previous == 0:
        if current == 0:
            return 0.0
        return None
    return ((current - previous) / previous) * 100.0


def format_int(value: int | float) -> str:
    return f"{int(round(value)):,}".replace(",", ".")


def format_pct(value: float, decimals: int = 1) -> str:
    return f"{value:.{decimals}f}%".replace(".", ",")


def format_delta_pct(delta: float | None) -> str:
    if delta is None:
        return "Novo"
    sign = "+" if delta > 0 else ""
    return f"{sign}{delta:.1f}%".replace(".", ",")


def format_delta_pp(current: float, previous: float) -> str:
    diff = current - previous
    sign = "+" if diff > 0 else ""
    num = f"{sign}{diff:.1f}".replace(".", ",")
    return f"{num} p.p."


def format_duration(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    mins, secs = divmod(total, 60)
    if mins >= 60:
        hrs, mins = divmod(mins, 60)
        return f"{hrs}h {mins:02d}m"
    return f"{mins}m {secs:02d}s"


def format_currency_brl(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def delta_direction(delta: float | None, threshold: float = 1.5) -> str:
    if delta is None:
        return "up"
    if delta >= threshold:
        return "up"
    if delta <= -threshold:
        return "down"
    return "flat"


@dataclass
class AnalysisResult:
    """Resultado consolidado pronto para renderização no relatório HTML."""

    status_label: str
    status_tone: str  # "positive" | "neutral" | "warning"
    score: int  # 0..100
    headline: str
    subheadline: str
    day_kpis: list[dict[str, Any]]
    week_kpis: list[dict[str, Any]]
    paid_summary: dict[str, Any]
    funnel_enriched: list[dict[str, Any]]
    section_engagement: dict[str, Any]
    micro_conversions: dict[str, Any]
    channels_enriched: list[dict[str, Any]]
    pages_enriched: list[dict[str, Any]]
    devices_enriched: list[dict[str, Any]]
    cities_enriched: list[dict[str, Any]]
    daily_chart_data: list[dict[str, Any]]
    insights: list[dict[str, str]]
    investment_metrics: dict[str, Any] | None


def analyze_snapshot(snapshot: AnalyticsSnapshot) -> AnalysisResult:
    """Executa análise completa de performance diária, semanal, funil e canais de marketing."""
    dc = snapshot.day_current
    dp = snapshot.day_previous
    wc = snapshot.week_current
    wp = snapshot.week_previous

    # Variações principais
    day_users_delta = pct_change(dc.active_users, dp.active_users)
    day_new_delta = pct_change(dc.new_users, dp.new_users)
    day_sessions_delta = pct_change(dc.sessions, dp.sessions)
    day_eng_diff = dc.engagement_rate - dp.engagement_rate
    day_dur_delta = pct_change(dc.avg_engagement_seconds, dp.avg_engagement_seconds)

    week_users_delta = pct_change(wc.active_users, wp.active_users)
    week_new_delta = pct_change(wc.new_users, wp.new_users)
    week_sessions_delta = pct_change(wc.sessions, wp.sessions)
    week_eng_diff = wc.engagement_rate - wp.engagement_rate
    week_views_delta = pct_change(wc.screen_page_views, wp.screen_page_views)

    # Análise de Tráfego Pago vs Orgânico/Outros
    paid_curr = sum(c.users_current for c in snapshot.channels if c.channel in PAID_CHANNELS)
    paid_prev = sum(c.users_previous for c in snapshot.channels if c.channel in PAID_CHANNELS)
    organic_curr = sum(
        c.users_current for c in snapshot.channels if c.channel not in PAID_CHANNELS
    )
    organic_prev = sum(
        c.users_previous for c in snapshot.channels if c.channel not in PAID_CHANNELS
    )
    total_ch_users = max(1, paid_curr + organic_curr)
    paid_share = (paid_curr / total_ch_users) * 100.0
    organic_share = 100.0 - paid_share
    paid_delta = pct_change(paid_curr, paid_prev)
    organic_delta = pct_change(organic_curr, organic_prev)

    # Enriquecimento do Funil NegocIA Gestão (5 etapas)
    funnel_enriched: list[dict[str, Any]] = []
    stage_by_key = {s.key: s for s in snapshot.funnel_stages}
    top_funnel_users = max(
        (s.users_current for s in snapshot.funnel_stages),
        default=0,
    )
    prev_stage_users: int | None = None
    for idx, st in enumerate(snapshot.funnel_stages):
        delta = pct_change(st.users_current, st.users_previous)
        if idx == 0:
            step_rate_fmt = "Topo do funil"
        elif prev_stage_users and prev_stage_users > 0:
            raw_conv = (st.users_current / prev_stage_users) * 100.0
            if st.key == "app_usage" and raw_conv > 100.0:
                step_rate_fmt = "Inclui usuários recorrentes"
            else:
                conv = min(100.0, raw_conv)
                step_rate_fmt = f"{format_pct(conv)} da etapa anterior"
        else:
            step_rate_fmt = "—"

        bar_pct = (
            max(8.0, round((st.users_current / top_funnel_users) * 100.0, 1))
            if top_funnel_users > 0 and st.users_current > 0
            else 0.0
        )

        funnel_enriched.append(
            {
                "step_num": idx + 1,
                "key": st.key,
                "label": st.label,
                "routes_label": st.routes_label,
                "source_type": getattr(st, "source_type", "page"),
                "is_conversion": st.key == "signup_completed",
                "users_current": format_int(st.users_current),
                "users_current_raw": st.users_current,
                "users_previous": format_int(st.users_previous),
                "views_current": format_int(st.views_current),
                "delta": format_delta_pct(delta),
                "direction": delta_direction(delta),
                "step_rate": step_rate_fmt,
                "bar_pct": bar_pct,
            }
        )
        prev_stage_users = st.users_current

    # Engajamento por Seção da Landing Page (evento section_view -> section_name)
    landing_stage = stage_by_key.get("landing")
    landing_users_raw = landing_stage.users_current if landing_stage else 0
    signup_open_stage = stage_by_key.get("signup_open") or stage_by_key.get("signup")
    signup_open_users_raw = signup_open_stage.users_current if signup_open_stage else 0

    raw_sections = snapshot.section_views
    top_section_users = max((s.users_current for s in raw_sections), default=0)
    sections_enriched: list[dict[str, Any]] = []
    biggest_drop: dict[str, Any] | None = None
    biggest_drop_idx: int | None = None
    best_drop_score: tuple[float, int] = (-1.0, -1)

    prev_sec_users: int | None = None
    prev_sec_label: str = ""
    prev_sec_key: str = ""

    for idx, sec in enumerate(raw_sections):
        sec_key = sec.section_name.strip().lower()
        sec_label, sec_desc = SECTION_META_PT.get(
            sec_key,
            (sec_key.replace("_", " ").replace("-", " ").title(), "Bloco da Landing Page"),
        )
        sec_delta = pct_change(sec.users_current, sec.users_previous)
        reach_pct = (
            min(100.0, (sec.users_current / top_section_users) * 100.0)
            if top_section_users > 0
            else 0.0
        )

        dropoff_users = 0
        dropoff_pct: float | None = None
        dropoff_fmt = "Início da página" if idx == 0 else "—"
        retention_fmt = "100,0%" if idx == 0 and sec.users_current > 0 else "—"

        if idx > 0 and prev_sec_users and prev_sec_users > 0:
            dropoff_users = max(0, prev_sec_users - sec.users_current)
            dropoff_pct = (dropoff_users / prev_sec_users) * 100.0
            retention_pct = min(100.0, (sec.users_current / prev_sec_users) * 100.0)
            retention_fmt = format_pct(retention_pct)
            if dropoff_users > 0:
                dropoff_fmt = f"-{format_pct(dropoff_pct)} (-{format_int(dropoff_users)})"
                score_pair = (dropoff_pct, dropoff_users)
                if score_pair > best_drop_score:
                    best_drop_score = score_pair
                    biggest_drop_idx = idx
                    biggest_drop = {
                        "from_key": prev_sec_key,
                        "from_label": prev_sec_label,
                        "to_key": sec_key,
                        "to_label": sec_label,
                        "from_users": format_int(prev_sec_users),
                        "to_users": format_int(sec.users_current),
                        "lost_users": format_int(dropoff_users),
                        "drop_pct_raw": round(dropoff_pct, 1),
                        "drop_pct_fmt": format_pct(dropoff_pct),
                        "headline": (
                            f"Maior queda de rolagem: {prev_sec_label} → {sec_label} "
                            f"(-{format_pct(dropoff_pct)})"
                        ),
                        "detail": (
                            f"{format_int(dropoff_users)} de {format_int(prev_sec_users)} usuários "
                            f"pararam antes de visualizar a seção {sec_label}."
                        ),
                    }
            else:
                dropoff_fmt = "Sem queda"

        sections_enriched.append(
            {
                "order": idx + 1,
                "key": sec_key,
                "label": sec_label,
                "description": sec_desc,
                "users_current": format_int(sec.users_current),
                "users_current_raw": sec.users_current,
                "users_previous": format_int(sec.users_previous),
                "events_current": format_int(sec.events_current),
                "events_current_raw": sec.events_current,
                "delta": format_delta_pct(sec_delta),
                "direction": delta_direction(sec_delta),
                "reach_pct": round(reach_pct, 1),
                "reach_fmt": format_pct(reach_pct) if top_section_users > 0 else "—",
                "retention_fmt": retention_fmt,
                "dropoff_fmt": dropoff_fmt,
                "dropoff_pct_raw": round(dropoff_pct, 1) if dropoff_pct is not None else 0.0,
                "is_biggest_drop": False,
            }
        )
        prev_sec_users = sec.users_current
        prev_sec_label = sec_label
        prev_sec_key = sec_key

    if biggest_drop_idx is not None:
        sections_enriched[biggest_drop_idx]["is_biggest_drop"] = True

    section_engagement = {
        "dimension_registered": snapshot.section_dimension_registered,
        "total_users": format_int(snapshot.section_view_total_users),
        "total_users_raw": snapshot.section_view_total_users,
        "total_events": format_int(snapshot.section_view_total_events),
        "total_events_raw": snapshot.section_view_total_events,
        "has_section_data": top_section_users > 0,
        "biggest_drop": biggest_drop,
        "sections": sections_enriched,
    }

    # Resumo de Micro-conversões e Erros de Cadastro
    ev_by_name = {ev.event_name: ev for ev in snapshot.custom_events}
    micro_items: list[dict[str, Any]] = []
    total_micro_events = 0
    for ev_name, ev_label, ev_hint in MICRO_CONVERSION_META_PT:
        ev = ev_by_name.get(ev_name)
        u_curr = ev.users_current if ev else 0
        u_prev = ev.users_previous if ev else 0
        e_curr = ev.events_current if ev else 0
        e_prev = ev.events_previous if ev else 0
        total_micro_events += e_curr
        ev_delta = pct_change(u_curr, u_prev)
        rate_str = (
            f"{format_pct(min(100.0, (u_curr / landing_users_raw) * 100.0))} da Landing"
            if landing_users_raw > 0
            else "—"
        )
        micro_items.append(
            {
                "event_name": ev_name,
                "label": ev_label,
                "hint": ev_hint,
                "users_current": format_int(u_curr),
                "users_current_raw": u_curr,
                "users_previous": format_int(u_prev),
                "events_current": format_int(e_curr),
                "events_current_raw": e_curr,
                "events_previous": format_int(e_prev),
                "delta": format_delta_pct(ev_delta),
                "direction": delta_direction(ev_delta),
                "rate_of_landing": rate_str,
            }
        )

    err_ev = ev_by_name.get("signup_step1_error")
    err_u_curr = err_ev.users_current if err_ev else 0
    err_u_prev = err_ev.users_previous if err_ev else 0
    err_e_curr = err_ev.events_current if err_ev else 0
    err_e_prev = err_ev.events_previous if err_ev else 0
    err_delta = pct_change(err_e_curr, err_e_prev)
    if err_e_curr == 0 and err_e_prev == 0:
        err_direction = "flat"
    elif err_delta is None or err_delta > 0:
        err_direction = "down"  # aumento de erros é negativo
    elif err_delta < 0:
        err_direction = "up"  # redução de erros é positivo
    else:
        err_direction = "flat"

    err_rate_fmt = (
        format_pct(min(100.0, (err_u_curr / signup_open_users_raw) * 100.0))
        if signup_open_users_raw > 0
        else "—"
    )
    signup_errors = {
        "event_name": "signup_step1_error",
        "label": "Erros no Cadastro — Etapa 1",
        "users_current": format_int(err_u_curr),
        "users_current_raw": err_u_curr,
        "users_previous": format_int(err_u_prev),
        "events_current": format_int(err_e_curr),
        "events_current_raw": err_e_curr,
        "events_previous": format_int(err_e_prev),
        "delta": format_delta_pct(err_delta),
        "direction": err_direction,
        "tone": "danger" if err_e_curr > 0 else "positive",
        "status_label": "Fricção Detectada" if err_e_curr > 0 else "Sem Erros na Etapa 1",
        "error_rate_fmt": err_rate_fmt,
        "summary_text": (
            f"{format_int(err_u_curr)} usuário(s) encontraram {format_int(err_e_curr)} erro(s) na Etapa 1 do cadastro nos últimos 7 dias."
            if err_e_curr > 0
            else "Nenhum erro de validação ou submissão registrado no evento signup_step1_error nos últimos 7 dias."
        ),
    }

    micro_conversions = {
        "items": micro_items,
        "total_events": format_int(total_micro_events),
        "total_events_raw": total_micro_events,
        "signup_errors": signup_errors,
    }

    # Cálculo do Score de Performance de Marketing (0 a 100)
    score = 52
    if week_users_delta is not None:
        score += max(-22, min(20, int(round(week_users_delta * 0.75))))
    elif wc.active_users > 0:
        score += 12

    if week_new_delta is not None:
        score += max(-8, min(8, int(round(week_new_delta * 0.35))))

    if wc.engagement_rate >= 70.0:
        score += 12
    elif wc.engagement_rate >= 60.0:
        score += 7
    elif wc.engagement_rate >= 50.0:
        score += 3
    elif wc.engagement_rate < 42.0:
        score -= 12

    if week_eng_diff >= 3.0:
        score += 5
    elif week_eng_diff >= 1.0:
        score += 2
    elif week_eng_diff <= -3.0:
        score -= 8

    curr_week_points = (
        snapshot.daily_series[-7:]
        if len(snapshot.daily_series) >= 7
        else snapshot.daily_series
    )
    avg_daily_users_week = (
        sum(p.active_users for p in curr_week_points) / len(curr_week_points)
        if curr_week_points
        else 0.0
    )
    if avg_daily_users_week > 0 and dc.active_users >= avg_daily_users_week:
        score += 3

    score = max(0, min(100, score))

    # Veredito Executivo
    if wc.active_users == 0:
        status_label = "Sem Dados Coletados"
        status_tone = "warning"
        headline = "Nenhum usuário registrado na semana de referência."
        subheadline = (
            f"Verifique a tag {snapshot.measurement_id} em {snapshot.site_url} — "
            "se foi instalada hoje, aguarde 24h para o fechamento do primeiro dia."
        )
    elif score >= 70:
        status_label = "Performance Positiva"
        status_tone = "positive"
        if week_users_delta is None:
            headline = (
                f"{format_int(wc.active_users)} usuários registrados nesta primeira semana de coleta, "
                f"com engajamento de {format_pct(wc.engagement_rate)}."
            )
        else:
            growth_txt = format_delta_pct(week_users_delta)
            headline = (
                f"O tráfego cresceu {growth_txt} na semana com engajamento de "
                f"{format_pct(wc.engagement_rate)}."
            )
        subheadline = (
            "As campanhas estão trazendo público qualificado para o NegocIA Gestão e "
            "ampliando a entrada no funil frente aos 7 dias anteriores."
        )
    elif score >= 48:
        status_label = "Performance Estável"
        status_tone = "neutral"
        growth_txt = format_delta_pct(week_users_delta)
        headline = (
            f"Volume semanal estável ({growth_txt} em usuários) com engajamento de "
            f"{format_pct(wc.engagement_rate)}."
        )
        subheadline = (
            "O site mantém consistência de acessos. Vale testar criativos, segmentações e "
            "a conversão da Landing Page para /cadastro."
        )
    else:
        status_label = "Ponto de Atenção"
        status_tone = "warning"
        growth_txt = format_delta_pct(week_users_delta)
        headline = (
            f"Retração semanal de {growth_txt} em usuários — revise campanhas e canais."
        )
        subheadline = (
            "O ritmo de aquisição perdeu tração frente à semana anterior. Avalie anúncios, "
            "segmentação e taxa de passagem até /cadastro."
        )

    # KPIs Diários
    day_kpis = [
        {
            "label": "Usuários no Dia",
            "value": format_int(dc.active_users),
            "previous": f"Anterior: {format_int(dp.active_users)}",
            "delta": format_delta_pct(day_users_delta),
            "direction": delta_direction(day_users_delta),
            "hint": f"Média diária da semana: {format_int(avg_daily_users_week)}",
        },
        {
            "label": "Novos Usuários",
            "value": format_int(dc.new_users),
            "previous": f"Anterior: {format_int(dp.new_users)}",
            "delta": format_delta_pct(day_new_delta),
            "direction": delta_direction(day_new_delta),
            "hint": f"{format_pct(dc.new_users_share)} do total do dia",
        },
        {
            "label": "Sessões no Dia",
            "value": format_int(dc.sessions),
            "previous": f"Anterior: {format_int(dp.sessions)}",
            "delta": format_delta_pct(day_sessions_delta),
            "direction": delta_direction(day_sessions_delta),
            "hint": f"{dc.pages_per_session:.2f} págs/sessão".replace(".", ","),
        },
        {
            "label": "Taxa de Engajamento",
            "value": format_pct(dc.engagement_rate),
            "previous": f"Anterior: {format_pct(dp.engagement_rate)}",
            "delta": format_delta_pp(dc.engagement_rate, dp.engagement_rate),
            "direction": delta_direction(day_eng_diff, threshold=1.0),
            "hint": f"Rejeição estimada: {format_pct(dc.bounce_rate)}",
        },
        {
            "label": "Tempo Médio Engajado",
            "value": format_duration(dc.avg_engagement_seconds),
            "previous": f"Anterior: {format_duration(dp.avg_engagement_seconds)}",
            "delta": format_delta_pct(day_dur_delta),
            "direction": delta_direction(day_dur_delta),
            "hint": f"{format_int(dc.screen_page_views)} visualizações",
        },
    ]

    # KPIs Semanais
    week_kpis = [
        {
            "label": "Usuários na Semana",
            "value": format_int(wc.active_users),
            "previous": f"Sem. anterior: {format_int(wp.active_users)}",
            "delta": format_delta_pct(week_users_delta),
            "direction": delta_direction(week_users_delta),
            "hint": f"{format_int(wc.returning_users)} recorrentes",
        },
        {
            "label": "Novos Usuários (7d)",
            "value": format_int(wc.new_users),
            "previous": f"Sem. anterior: {format_int(wp.new_users)}",
            "delta": format_delta_pct(week_new_delta),
            "direction": delta_direction(week_new_delta),
            "hint": f"{format_pct(wc.new_users_share)} da audiência semanal",
        },
        {
            "label": "Sessões na Semana",
            "value": format_int(wc.sessions),
            "previous": f"Sem. anterior: {format_int(wp.sessions)}",
            "delta": format_delta_pct(week_sessions_delta),
            "direction": delta_direction(week_sessions_delta),
            "hint": f"{format_int(wc.engaged_sessions)} sessões engajadas",
        },
        {
            "label": "Engajamento Semanal",
            "value": format_pct(wc.engagement_rate),
            "previous": f"Sem. anterior: {format_pct(wp.engagement_rate)}",
            "delta": format_delta_pp(wc.engagement_rate, wp.engagement_rate),
            "direction": delta_direction(week_eng_diff, threshold=1.0),
            "hint": f"Tempo médio: {format_duration(wc.avg_engagement_seconds)}",
        },
        {
            "label": "Visualizações de Página",
            "value": format_int(wc.screen_page_views),
            "previous": f"Sem. anterior: {format_int(wp.screen_page_views)}",
            "delta": format_delta_pct(week_views_delta),
            "direction": delta_direction(week_views_delta),
            "hint": f"{wc.pages_per_session:.2f} págs/sessão".replace(".", ","),
        },
    ]

    # Enriquecimento de Canais
    channels_enriched: list[dict[str, Any]] = []
    for ch in snapshot.channels:
        share = (ch.users_current / total_ch_users) * 100.0
        delta = pct_change(ch.users_current, ch.users_previous)
        is_paid = ch.channel in PAID_CHANNELS
        channels_enriched.append(
            {
                "raw_name": ch.channel,
                "label": CHANNEL_LABELS_PT.get(ch.channel, ch.channel),
                "is_paid": is_paid,
                "category": "Mídia Paga" if is_paid else "Orgânico / Direto",
                "users_current": format_int(ch.users_current),
                "users_current_raw": ch.users_current,
                "users_previous": format_int(ch.users_previous),
                "delta": format_delta_pct(delta),
                "direction": delta_direction(delta),
                "share_pct": share,
                "share_fmt": format_pct(share),
                "sessions": format_int(ch.sessions_current),
                "engagement_rate": format_pct(ch.engagement_rate),
                "avg_duration": format_duration(ch.avg_engagement_seconds),
                "key_events": format_int(ch.key_events),
            }
        )

    # Enriquecimento de Páginas
    max_page_users = max((p.active_users for p in snapshot.top_pages), default=1)
    pages_enriched: list[dict[str, Any]] = []
    for page in snapshot.top_pages:
        pages_enriched.append(
            {
                "path": page.page_path,
                "title": page.page_title,
                "users": format_int(page.active_users),
                "views": format_int(page.screen_page_views),
                "engagement_rate": format_pct(page.engagement_rate),
                "engagement_raw": round(page.engagement_rate, 1),
                "avg_duration": format_duration(page.avg_engagement_seconds),
                "bar_pct": round((page.active_users / max_page_users) * 100.0, 1)
                if max_page_users > 0
                else 0.0,
            }
        )

    # Enriquecimento de Dispositivos
    total_dev_users = max(1, sum(d.active_users for d in snapshot.devices))
    devices_enriched: list[dict[str, Any]] = []
    for dev in snapshot.devices:
        share = (dev.active_users / total_dev_users) * 100.0
        devices_enriched.append(
            {
                "label": DEVICE_LABELS_PT.get(dev.device.lower(), dev.device.title()),
                "users": format_int(dev.active_users),
                "sessions": format_int(dev.sessions),
                "share_pct": round(share, 1),
                "share_fmt": format_pct(share),
                "engagement_rate": format_pct(dev.engagement_rate),
            }
        )

    # Enriquecimento de Cidades / Localidades
    total_city_users = max(1, sum(c.active_users for c in snapshot.cities))
    max_city_users = max((c.active_users for c in snapshot.cities), default=1)
    cities_enriched: list[dict[str, Any]] = []
    for item in snapshot.cities:
        raw_city = (item.city or "").strip()
        city_label = (
            "Não identificada"
            if not raw_city or raw_city.lower() == "(not set)"
            else raw_city
        )
        raw_region = (item.region or "").strip()
        region_clean = "" if raw_region.lower() == "(not set)" else raw_region.replace("State of ", "")
        raw_country = (item.country or "").strip()
        country_clean = "" if raw_country.lower() == "(not set)" else raw_country
        if country_clean == "Brazil":
            country_clean = "Brasil"
        location_sub = " • ".join(part for part in (region_clean, country_clean) if part) or "—"

        share = (item.active_users / total_city_users) * 100.0
        cities_enriched.append(
            {
                "city": city_label,
                "location_sub": location_sub,
                "users": format_int(item.active_users),
                "sessions": format_int(item.sessions),
                "share_pct": round(share, 1),
                "share_fmt": format_pct(share),
                "engagement_rate": format_pct(item.engagement_rate),
                "bar_pct": round((item.active_users / max_city_users) * 100.0, 1)
                if max_city_users > 0
                else 0.0,
            }
        )

    # Dados para o Gráfico Interativo de 14 dias
    daily_chart_data: list[dict[str, Any]] = []
    for idx, pt in enumerate(snapshot.daily_series):
        is_current_week = pt.day >= snapshot.week_current_start
        daily_chart_data.append(
            {
                "index": idx,
                "date_iso": pt.day.strftime("%Y-%m-%d"),
                "date_short": pt.day.strftime("%d/%m"),
                "weekday": WEEKDAYS_PT[pt.day.weekday()],
                "weekday_full": WEEKDAYS_FULL_PT[pt.day.weekday()],
                "is_current_week": is_current_week,
                "users": pt.active_users,
                "new_users": pt.new_users,
                "sessions": pt.sessions,
                "engagement_rate": round(pt.engagement_rate, 1),
                "views": pt.screen_page_views,
            }
        )

    # Métricas de Investimento (caso o usuário configure WEEKLY_MARKETING_INVESTMENT > 0)
    investment_metrics = None
    if snapshot.weekly_marketing_investment > 0:
        inv = snapshot.weekly_marketing_investment
        signup_stage = (
            stage_by_key.get("signup_completed")
            or stage_by_key.get("signup_open")
            or stage_by_key.get("signup")
        )
        signup_users = signup_stage.users_current if signup_stage else 0
        cost_per_user = inv / wc.active_users if wc.active_users > 0 else 0.0
        cost_per_engaged = inv / wc.engaged_sessions if wc.engaged_sessions > 0 else 0.0
        cost_per_paid_user = inv / paid_curr if paid_curr > 0 else 0.0
        cost_per_signup = inv / signup_users if signup_users > 0 else None
        investment_metrics = {
            "investment_fmt": format_currency_brl(inv),
            "cost_per_user": format_currency_brl(cost_per_user),
            "cost_per_engaged": format_currency_brl(cost_per_engaged),
            "cost_per_paid_user": format_currency_brl(cost_per_paid_user)
            if paid_curr > 0
            else "—",
            "cost_per_signup": format_currency_brl(cost_per_signup)
            if cost_per_signup is not None
            else "—",
        }

    insights = _build_insights(
        snapshot=snapshot,
        day_users_delta=day_users_delta,
        paid_curr=paid_curr,
        paid_delta=paid_delta,
        paid_share=paid_share,
        avg_daily_users_week=avg_daily_users_week,
        stage_by_key=stage_by_key,
        section_engagement=section_engagement,
        micro_conversions=micro_conversions,
    )

    paid_summary = {
        "paid_users": format_int(paid_curr),
        "paid_delta": format_delta_pct(paid_delta),
        "paid_direction": delta_direction(paid_delta),
        "paid_share_pct": round(paid_share, 1),
        "paid_share_fmt": format_pct(paid_share),
        "organic_users": format_int(organic_curr),
        "organic_delta": format_delta_pct(organic_delta),
        "organic_direction": delta_direction(organic_delta),
        "organic_share_pct": round(organic_share, 1),
        "organic_share_fmt": format_pct(organic_share),
        "has_paid": paid_curr > 0,
    }

    return AnalysisResult(
        status_label=status_label,
        status_tone=status_tone,
        score=score,
        headline=headline,
        subheadline=subheadline,
        day_kpis=day_kpis,
        week_kpis=week_kpis,
        paid_summary=paid_summary,
        funnel_enriched=funnel_enriched,
        section_engagement=section_engagement,
        micro_conversions=micro_conversions,
        channels_enriched=channels_enriched,
        pages_enriched=pages_enriched,
        devices_enriched=devices_enriched,
        cities_enriched=cities_enriched,
        daily_chart_data=daily_chart_data,
        insights=insights,
        investment_metrics=investment_metrics,
    )


def _build_insights(
    snapshot: AnalyticsSnapshot,
    day_users_delta: float | None,
    paid_curr: int,
    paid_delta: float | None,
    paid_share: float,
    avg_daily_users_week: float,
    stage_by_key: dict[str, Any],
    section_engagement: dict[str, Any],
    micro_conversions: dict[str, Any],
) -> list[dict[str, str]]:
    insights: list[dict[str, str]] = []
    wc = snapshot.week_current
    dc = snapshot.day_current

    # 1. Conversão do funil Landing -> Abriu Cadastro -> Cadastro Concluído (sign_up)
    landing = stage_by_key.get("landing")
    signup_open = stage_by_key.get("signup_open") or stage_by_key.get("signup")
    signup_done = stage_by_key.get("signup_completed")
    checkout = stage_by_key.get("checkout")
    if landing and signup_open and landing.users_current > 0:
        lp_to_open = (signup_open.users_current / landing.users_current) * 100.0
        open_delta = pct_change(signup_open.users_current, signup_open.users_previous)
        done_users = signup_done.users_current if signup_done else 0
        tone = "positive" if (done_users > 0 or lp_to_open >= 8.0) else "info"

        completion_note = ""
        if signup_done is not None:
            if signup_open.users_current > 0:
                open_to_done = min(100.0, (done_users / signup_open.users_current) * 100.0)
                completion_note = (
                    f" Destes, {format_int(done_users)} concluíram o cadastro (evento sign_up — "
                    f"{format_pct(open_to_done)} de conclusão)."
                )
            else:
                completion_note = f" Cadastros concluídos (sign_up): {format_int(done_users)}."

        checkout_note = ""
        if checkout and checkout.users_current > 0:
            checkout_note = (
                f" Na ponta final, {format_int(checkout.users_current)} usuários chegaram em /checkout."
            )

        insights.append(
            {
                "tag": "Funil NegocIA Gestão",
                "tone": tone,
                "title": (
                    f"{format_pct(lp_to_open)} dos visitantes da Landing abriram /cadastro"
                ),
                "body": (
                    f"Foram {format_int(signup_open.users_current)} usuários em /cadastro "
                    f"({format_delta_pct(open_delta)} vs semana anterior) a partir de "
                    f"{format_int(landing.users_current)} visitantes na página inicial."
                    f"{completion_note}{checkout_note}"
                ),
            }
        )

    # 2. Alerta de erro na Etapa 1 do cadastro (signup_step1_error)
    signup_err = micro_conversions.get("signup_errors", {})
    if signup_err.get("events_current_raw", 0) > 0:
        insights.append(
            {
                "tag": "Fricção no Cadastro",
                "tone": "warning",
                "title": (
                    f"{signup_err['events_current']} erro(s) na Etapa 1 do cadastro "
                    f"({signup_err['users_current']} usuário(s))"
                ),
                "body": (
                    f"O evento signup_step1_error atingiu {signup_err['error_rate_fmt']} dos visitantes de /cadastro. "
                    "Revise validações de formulário, máscaras de campo e mensagens de erro para evitar abandono antes do sign_up."
                ),
            }
        )

    # 3. Maior queda de rolagem na Landing Page (section_view)
    biggest_drop = section_engagement.get("biggest_drop")
    if biggest_drop:
        insights.append(
            {
                "tag": "Rolagem na Landing Page",
                "tone": "warning" if biggest_drop.get("drop_pct_raw", 0) >= 35.0 else "info",
                "title": biggest_drop["headline"],
                "body": (
                    f"{biggest_drop['detail']} Avalie clareza da transição entre "
                    f"{biggest_drop['from_label']} e {biggest_drop['to_label']} e posicione CTAs antes da maior perda."
                ),
            }
        )

    # 4. Ritmo do dia vs média semanal (evita falso alerta de queda quando o dia ainda está em andamento)
    is_intraday = snapshot.reference_date >= snapshot.generated_at.date()
    if avg_daily_users_week > 0:
        ratio = ((dc.active_users - avg_daily_users_week) / avg_daily_users_week) * 100.0
        if ratio >= 10:
            day_prefix = "Parcial de hoje já supera" if is_intraday else "Último dia fechou"
            insights.append(
                {
                    "tag": "Destaque Diário",
                    "tone": "positive",
                    "title": f"{day_prefix} em {format_delta_pct(ratio)} a média semanal",
                    "body": (
                        f"O dia {snapshot.reference_date.strftime('%d/%m/%Y')} registra "
                        f"{format_int(dc.active_users)} usuários contra a média de "
                        f"{format_int(avg_daily_users_week)} usuários/dia da semana ({format_delta_pct(day_users_delta)} vs dia anterior)."
                    ),
                }
            )
        elif ratio <= -15 and not is_intraday:
            insights.append(
                {
                    "tag": "Oscilação Diária",
                    "tone": "warning",
                    "title": f"Último dia ficou {format_delta_pct(ratio)} abaixo da média da semana",
                    "body": (
                        f"Foram {format_int(dc.active_users)} usuários em {snapshot.reference_date.strftime('%d/%m/%Y')} "
                        f"(média semanal de {format_int(avg_daily_users_week)}/dia). Confirme se houve pausa de campanha ou efeito de fim de semana."
                    ),
                }
            )

    # 5. Impacto do Tráfego Pago vs Orgânico
    if paid_curr > 0:
        paid_tone = "positive" if (paid_delta is None or paid_delta >= 0) else "warning"
        insights.append(
            {
                "tag": "Investimento em Mídia",
                "tone": paid_tone,
                "title": f"Mídia paga respondeu por {format_pct(paid_share)} dos usuários ({format_delta_pct(paid_delta)})",
                "body": (
                    f"Canais pagos trouxeram {format_int(paid_curr)} usuários na semana. "
                    "Use UTMs consistentes nos anúncios do Meta Ads e Google Ads para medir exatamente qual campanha gera mais cadastros."
                ),
            }
        )
    elif snapshot.channels:
        top_ch: ChannelMetrics = snapshot.channels[0]
        top_name = CHANNEL_LABELS_PT.get(top_ch.channel, top_ch.channel)
        insights.append(
            {
                "tag": "Origem Principal",
                "tone": "info",
                "title": f"{top_name} liderou a aquisição na semana",
                "body": (
                    "Não houve tráfego classificado como mídia paga no GA4 nesta semana. "
                    "Se você está rodando anúncios (Meta/Google), confira o uso de parâmetros UTM na URL para separar mídia paga do orgânico."
                ),
            }
        )

    # 6. Qualidade do tráfego / Engajamento
    if wc.engagement_rate >= 60.0:
        pages_per_sess_fmt = f"{wc.pages_per_session:.2f}".replace(".", ",")
        insights.append(
            {
                "tag": "Qualidade do Tráfego",
                "tone": "positive",
                "title": f"Alto engajamento médio ({format_pct(wc.engagement_rate)})",
                "body": (
                    f"Os visitantes permanecem em média {format_duration(wc.avg_engagement_seconds)} no site "
                    f"e navegam por {pages_per_sess_fmt} páginas por sessão — indicando boa aderência entre os anúncios e a proposta de valor."
                ),
            }
        )
    elif wc.active_users > 0:
        insights.append(
            {
                "tag": "Oportunidade de Otimização",
                "tone": "warning",
                "title": f"Taxa de engajamento em {format_pct(wc.engagement_rate)} pode melhorar",
                "body": (
                    "Quando o engajamento fica abaixo de 60%, parte do orçamento de marketing pode estar indo para cliques pouco qualificados. "
                    "Revise a segmentação dos anúncios e a primeira dobra da Landing Page no celular."
                ),
            }
        )

    return insights[:6]
