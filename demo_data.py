"""Gerador de dados simulados realistas para o funil e site do NegocIA Gestão."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from config import AppConfig
from models import (
    AnalyticsSnapshot,
    ChannelMetrics,
    CityMetrics,
    CustomEventMetrics,
    DailyPoint,
    DeviceMetrics,
    FunnelStageMetrics,
    PageMetrics,
    PeriodMetrics,
    SectionViewMetrics,
)


def build_demo_snapshot(
    config: AppConfig, reference_date: date | None = None
) -> AnalyticsSnapshot:
    """Cria um snapshot realista de 14 dias com as rotas oficiais do NegocIA Gestão."""
    ref_day = reference_date or date.today()
    week_curr_end = ref_day
    week_curr_start = ref_day - timedelta(days=6)
    week_prev_end = week_curr_start - timedelta(days=1)
    week_prev_start = week_prev_end - timedelta(days=6)

    # 14 dias: 7 da semana anterior + 7 da semana atual (perfil SaaS B2B / lojistas)
    base_pattern = [
        # Semana anterior (7 dias)
        (164, 121, 208, 61.4, 382, 6),
        (182, 138, 229, 63.1, 421, 7),
        (175, 130, 219, 62.5, 406, 7),
        (158, 117, 198, 60.8, 369, 5),
        (118, 86, 146, 57.2, 261, 3),
        (104, 77, 128, 56.4, 230, 3),
        (188, 143, 238, 64.0, 444, 8),
        # Semana atual (7 dias — efeito positivo de campanhas Meta + Google)
        (206, 159, 261, 66.2, 492, 9),
        (224, 174, 286, 68.5, 538, 11),
        (218, 168, 275, 67.1, 519, 10),
        (195, 149, 244, 65.4, 461, 8),
        (139, 104, 174, 61.9, 328, 5),
        (126, 94, 156, 60.8, 296, 4),
        (238, 186, 304, 69.4, 576, 12),
    ]

    daily_series: list[DailyPoint] = []
    for idx, (users, new_u, sess, eng, views, conv) in enumerate(base_pattern):
        day_obj = week_prev_start + timedelta(days=idx)
        daily_series.append(
            DailyPoint(
                day=day_obj,
                active_users=users,
                new_users=new_u,
                sessions=sess,
                engagement_rate=eng,
                screen_page_views=views,
                key_events=conv,
            )
        )

    prev_7 = daily_series[:7]
    curr_7 = daily_series[7:]
    last_day = curr_7[-1]
    before_last_day = curr_7[-2]

    def _aggregate_week(points: list[DailyPoint], avg_eng_sec: float) -> PeriodMetrics:
        total_users = int(round(sum(p.active_users for p in points) * 0.88))
        total_new = int(round(sum(p.new_users for p in points) * 0.94))
        total_sessions = sum(p.sessions for p in points)
        weighted_eng = (
            sum(p.engagement_rate * p.sessions for p in points) / total_sessions
            if total_sessions
            else 0.0
        )
        engaged_sessions = int(round(total_sessions * (weighted_eng / 100.0)))
        total_views = sum(p.screen_page_views for p in points)
        total_conv = sum(p.key_events for p in points)
        return PeriodMetrics(
            active_users=total_users,
            new_users=min(total_users, total_new),
            sessions=total_sessions,
            engaged_sessions=engaged_sessions,
            engagement_rate=weighted_eng,
            avg_engagement_seconds=avg_eng_sec,
            screen_page_views=total_views,
            key_events=total_conv,
        )

    day_current = PeriodMetrics(
        active_users=last_day.active_users,
        new_users=last_day.new_users,
        sessions=last_day.sessions,
        engaged_sessions=int(round(last_day.sessions * (last_day.engagement_rate / 100.0))),
        engagement_rate=last_day.engagement_rate,
        avg_engagement_seconds=124.0,
        screen_page_views=last_day.screen_page_views,
        key_events=last_day.key_events,
    )

    day_previous = PeriodMetrics(
        active_users=before_last_day.active_users,
        new_users=before_last_day.new_users,
        sessions=before_last_day.sessions,
        engaged_sessions=int(
            round(before_last_day.sessions * (before_last_day.engagement_rate / 100.0))
        ),
        engagement_rate=before_last_day.engagement_rate,
        avg_engagement_seconds=101.0,
        screen_page_views=before_last_day.screen_page_views,
        key_events=before_last_day.key_events,
    )

    week_current = _aggregate_week(curr_7, avg_eng_sec=119.0)
    week_previous = _aggregate_week(prev_7, avg_eng_sec=103.0)

    channels = [
        ChannelMetrics(
            channel="Paid Social",
            users_current=462,
            users_previous=338,
            sessions_current=618,
            sessions_previous=446,
            engagement_rate=64.8,
            avg_engagement_seconds=106.0,
            key_events=26,
        ),
        ChannelMetrics(
            channel="Paid Search",
            users_current=318,
            users_previous=244,
            sessions_current=436,
            sessions_previous=328,
            engagement_rate=72.4,
            avg_engagement_seconds=138.0,
            key_events=18,
        ),
        ChannelMetrics(
            channel="Organic Search",
            users_current=214,
            users_previous=188,
            sessions_current=312,
            sessions_previous=268,
            engagement_rate=69.2,
            avg_engagement_seconds=131.0,
            key_events=9,
        ),
        ChannelMetrics(
            channel="Direct",
            users_current=148,
            users_previous=136,
            sessions_current=254,
            sessions_previous=229,
            engagement_rate=76.5,
            avg_engagement_seconds=164.0,
            key_events=5,
        ),
        ChannelMetrics(
            channel="Organic Social",
            users_current=52,
            users_previous=46,
            sessions_current=68,
            sessions_previous=59,
            engagement_rate=60.3,
            avg_engagement_seconds=84.0,
            key_events=1,
        ),
        ChannelMetrics(
            channel="Referral",
            users_current=24,
            users_previous=19,
            sessions_current=32,
            sessions_previous=25,
            engagement_rate=70.1,
            avg_engagement_seconds=128.0,
            key_events=0,
        ),
    ]

    funnel_stages = [
        FunnelStageMetrics(
            key="landing",
            label="Visitou Landing Page",
            routes_label="/",
            users_current=942,
            users_previous=768,
            views_current=1428,
            source_type="page",
        ),
        FunnelStageMetrics(
            key="signup_open",
            label="Clicou / Abriu Cadastro",
            routes_label="/cadastro",
            users_current=164,
            users_previous=126,
            views_current=212,
            source_type="page",
        ),
        FunnelStageMetrics(
            key="signup_completed",
            label="Cadastro Concluído",
            routes_label="evento sign_up",
            users_current=108,
            users_previous=84,
            views_current=112,
            source_type="event",
        ),
        FunnelStageMetrics(
            key="app_usage",
            label="Uso do App",
            routes_label="/dashboard, /fechamento, /vendas...",
            users_current=96,
            users_previous=79,
            views_current=814,
            source_type="page",
        ),
        FunnelStageMetrics(
            key="checkout",
            label="Checkout / Assinatura",
            routes_label="/checkout",
            users_current=29,
            users_previous=21,
            views_current=44,
            source_type="page",
        ),
    ]

    top_pages = [
        PageMetrics(
            page_path="/",
            page_title="NegocIA Gestão • Consultor Financeiro Inteligente",
            active_users=942,
            screen_page_views=1428,
            engagement_rate=66.8,
            avg_engagement_seconds=109.0,
        ),
        PageMetrics(
            page_path="/cadastro",
            page_title="Começar 15 dias grátis | NegocIA Gestão",
            active_users=148,
            screen_page_views=186,
            engagement_rate=74.5,
            avg_engagement_seconds=96.0,
        ),
        PageMetrics(
            page_path="/login",
            page_title="Entrar | NegocIA Gestão",
            active_users=112,
            screen_page_views=168,
            engagement_rate=71.2,
            avg_engagement_seconds=48.0,
        ),
        PageMetrics(
            page_path="/dashboard",
            page_title="Painel Principal | NegocIA Gestão",
            active_users=94,
            screen_page_views=342,
            engagement_rate=84.6,
            avg_engagement_seconds=186.0,
        ),
        PageMetrics(
            page_path="/fechamento",
            page_title="Fechamento Diário de Caixa",
            active_users=76,
            screen_page_views=214,
            engagement_rate=86.1,
            avg_engagement_seconds=174.0,
        ),
        PageMetrics(
            page_path="/agenda-financeira",
            page_title="Agenda Financeira e Previsão de Saldo",
            active_users=64,
            screen_page_views=158,
            engagement_rate=82.4,
            avg_engagement_seconds=152.0,
        ),
        PageMetrics(
            page_path="/maquininhas",
            page_title="Maquininhas e Taxas MDR",
            active_users=49,
            screen_page_views=102,
            engagement_rate=79.5,
            avg_engagement_seconds=141.0,
        ),
        PageMetrics(
            page_path="/checkout",
            page_title="Assinatura NegocIA Gestão",
            active_users=29,
            screen_page_views=44,
            engagement_rate=77.8,
            avg_engagement_seconds=118.0,
        ),
    ]

    devices = [
        DeviceMetrics(device="mobile", active_users=764, sessions=1062, engagement_rate=64.1),
        DeviceMetrics(device="desktop", active_users=394, sessions=606, engagement_rate=73.9),
        DeviceMetrics(device="tablet", active_users=26, sessions=32, engagement_rate=65.4),
    ]

    cities = [
        CityMetrics(city="São Paulo", region="State of São Paulo", country="Brazil", active_users=384, sessions=548, engagement_rate=69.4),
        CityMetrics(city="Campinas", region="State of São Paulo", country="Brazil", active_users=142, sessions=196, engagement_rate=71.2),
        CityMetrics(city="Belo Horizonte", region="State of Minas Gerais", country="Brazil", active_users=118, sessions=164, engagement_rate=66.8),
        CityMetrics(city="Curitiba", region="State of Paraná", country="Brazil", active_users=96, sessions=134, engagement_rate=68.5),
        CityMetrics(city="Rio de Janeiro", region="State of Rio de Janeiro", country="Brazil", active_users=88, sessions=121, engagement_rate=62.1),
        CityMetrics(city="Goiânia", region="State of Goiás", country="Brazil", active_users=64, sessions=88, engagement_rate=67.3),
        CityMetrics(city="Porto Alegre", region="State of Rio Grande do Sul", country="Brazil", active_users=52, sessions=74, engagement_rate=65.0),
    ]

    section_views = [
        SectionViewMetrics(section_name="hero", users_current=912, users_previous=744, events_current=1280, events_previous=1020),
        SectionViewMetrics(section_name="plataforma", users_current=648, users_previous=524, events_current=826, events_previous=664),
        SectionViewMetrics(section_name="calculadora", users_current=402, users_previous=330, events_current=518, events_previous=412),
        SectionViewMetrics(section_name="plano", users_current=318, users_previous=248, events_current=406, events_previous=318),
        SectionViewMetrics(section_name="faq", users_current=194, users_previous=152, events_current=268, events_previous=204),
    ]

    custom_events = [
        CustomEventMetrics(event_name="cta_click", users_current=186, users_previous=142, events_current=238, events_previous=178),
        CustomEventMetrics(event_name="calculator_used", users_current=142, users_previous=109, events_current=196, events_previous=146),
        CustomEventMetrics(event_name="faq_open", users_current=98, users_previous=76, events_current=214, events_previous=162),
        CustomEventMetrics(event_name="whatsapp_click", users_current=44, users_previous=31, events_current=52, events_previous=36),
        CustomEventMetrics(event_name="signup_step1_error", users_current=14, users_previous=19, events_current=18, events_previous=25),
    ]

    return AnalyticsSnapshot(
        site_name=config.site_name,
        site_url=config.site_url,
        property_id=config.ga4_property_id or "MODO-DEMO",
        measurement_id=config.ga4_measurement_id,
        reference_date=ref_day,
        generated_at=datetime.now(),
        is_demo=True,
        day_current=day_current,
        day_previous=day_previous,
        week_current=week_current,
        week_previous=week_previous,
        week_current_start=week_curr_start,
        week_current_end=week_curr_end,
        week_previous_start=week_prev_start,
        week_previous_end=week_prev_end,
        daily_series=daily_series,
        channels=channels,
        funnel_stages=funnel_stages,
        top_pages=top_pages,
        devices=devices,
        cities=cities,
        section_views=section_views,
        section_dimension_registered=True,
        section_view_total_users=912,
        section_view_total_events=3298,
        custom_events=custom_events,
        weekly_marketing_investment=config.weekly_marketing_investment,
    )
