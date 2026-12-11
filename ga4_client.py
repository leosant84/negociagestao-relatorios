"""Cliente oficial para Google Analytics Data API v1 (GA4) — NegocIA Gestão."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import os

from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Filter,
    FilterExpression,
    FilterExpressionList,
    Metric,
    OrderBy,
    RunReportRequest,
)
from google.api_core.exceptions import GoogleAPICallError, InvalidArgument
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials as OAuthCredentials
from google_auth_oauthlib.flow import InstalledAppFlow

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

SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]

# Definição oficial das 5 etapas do funil do NegocIA Gestão
FUNNEL_DEFINITIONS = [
    {
        "key": "landing",
        "label": "Visitou Landing Page",
        "routes_label": "/",
        "filter_type": "page",
        "exact_paths": {"/"},
        "prefixes": (),
    },
    {
        "key": "signup_open",
        "label": "Clicou / Abriu Cadastro",
        "routes_label": "/cadastro",
        "filter_type": "page",
        "exact_paths": set(),
        "prefixes": ("/cadastro",),
    },
    {
        "key": "signup_completed",
        "label": "Cadastro Concluído",
        "routes_label": "evento sign_up",
        "filter_type": "event",
        "event_name": "sign_up",
    },
    {
        "key": "app_usage",
        "label": "Uso do App",
        "routes_label": "/dashboard, /fechamento, /vendas...",
        "filter_type": "page",
        "exact_paths": set(),
        "prefixes": (
            "/dashboard",
            "/fechamento",
            "/vendas",
            "/despesas",
            "/agenda-financeira",
            "/maquininhas",
            "/onboarding",
        ),
    },
    {
        "key": "checkout",
        "label": "Checkout / Assinatura",
        "routes_label": "/checkout",
        "filter_type": "page",
        "exact_paths": set(),
        "prefixes": ("/checkout",),
    },
]

# Ordem vertical oficial dos blocos da Landing Page (evento section_view -> section_name)
LANDING_SECTIONS_ORDER = [
    "hero",
    "plataforma",
    "calculadora",
    "plano",
    "faq",
]

# Micro-conversões e erros de cadastro acompanhados semanalmente
TRACKED_CUSTOM_EVENTS = [
    "cta_click",
    "calculator_used",
    "faq_open",
    "whatsapp_click",
    "signup_step1_error",
]


def _iso(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def _to_int(value: str) -> int:
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return 0


def _to_float(value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _build_credentials(config: AppConfig):
    """Cria credenciais via Service Account (ideal para CI/GitHub Actions) ou OAuth 2.0 Desktop."""
    # 1. Service Account via JSON completo em variável de ambiente (GitHub Actions Secret)
    if config.has_service_account_json_env:
        try:
            info = json.loads(config.ga4_service_account_json)
        except ValueError as exc:
            raise ValueError(
                "GA4_SERVICE_ACCOUNT_JSON não contém um JSON válido de Service Account."
            ) from exc
        return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)

    # 2. Service Account via par GA4_CLIENT_EMAIL + GA4_PRIVATE_KEY
    if config.has_env_credentials:
        info = {
            "type": "service_account",
            "client_email": config.ga4_client_email,
            "private_key": config.ga4_private_key,
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)

    # 3. Service Account via arquivo JSON local
    if config.has_json_credentials:
        return service_account.Credentials.from_service_account_file(
            str(config.credentials_path),
            scopes=SCOPES,
        )

    # 4. OAuth 2.0 via JSON do token em variável de ambiente (GitHub Actions Secret GA4_OAUTH_TOKEN_JSON)
    if config.has_oauth_token_env:
        try:
            token_info = json.loads(config.ga4_oauth_token_json)
        except ValueError as exc:
            raise ValueError(
                "GA4_OAUTH_TOKEN_JSON não contém um JSON válido."
            ) from exc
        creds = OAuthCredentials.from_authorized_user_info(token_info, SCOPES)
        if not creds.valid:
            if creds.refresh_token:
                creds.refresh(Request())
            else:
                raise RuntimeError(
                    "GA4_OAUTH_TOKEN_JSON sem refresh_token válido. "
                    "Renove o token localmente ou configure GA4_SERVICE_ACCOUNT_JSON."
                )
        return creds

    # 5. OAuth 2.0 Desktop local (credenciais/oauth_client.json + credenciais/token.json)
    if config.has_oauth_client or config.has_oauth_token_file:
        creds: OAuthCredentials | None = None
        if config.has_oauth_token_file:
            creds = OAuthCredentials.from_authorized_user_file(
                str(config.oauth_token_path),
                SCOPES,
            )

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if (
                    os.getenv("GITHUB_ACTIONS")
                    or os.getenv("AIRFLOW_CTX_DAG_ID")
                    or os.getenv("AIRFLOW_HOME")
                ):
                    raise RuntimeError(
                        "Token OAuth ausente ou expirado em ambiente headless (GitHub Actions / Airflow). "
                        "Configure o Secret GA4_SERVICE_ACCOUNT_JSON (recomendado) ou renove credenciais/token.json localmente."
                    )
                if not config.has_oauth_client:
                    raise FileNotFoundError(
                        f"Arquivo OAuth não encontrado em {config.oauth_client_path}."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(config.oauth_client_path),
                    SCOPES,
                )
                creds = flow.run_local_server(
                    port=0,
                    open_browser=True,
                    authorization_prompt_message=(
                        "Abra a janela do navegador para autorizar acesso somente leitura ao GA4:\n{url}"
                    ),
                    success_message=(
                        "Autorizacao concluida com sucesso! Pode fechar esta aba e voltar ao terminal."
                    ),
                )

            config.oauth_token_path.parent.mkdir(parents=True, exist_ok=True)
            config.oauth_token_path.write_text(creds.to_json(), encoding="utf-8")

        return creds

    raise FileNotFoundError(
        "Credenciais do GA4 não encontradas. Configure GA4_SERVICE_ACCOUNT_JSON, "
        "GA4_CLIENT_EMAIL + GA4_PRIVATE_KEY, GA4_OAUTH_TOKEN_JSON, credenciais/oauth_client.json "
        f"ou {config.credentials_path}."
    )


class GA4Client:
    """Coleta métricas diárias, semanais, canais, funil NegocIA, páginas e dispositivos no GA4."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        if not config.ga4_property_id:
            raise ValueError(
                "GA4_PROPERTY_ID não configurado no arquivo .env. "
                "Consulte o README.md ou execute com --demo para testar."
            )

        credentials = _build_credentials(config)
        self.client = BetaAnalyticsDataClient(credentials=credentials)
        self.property_resource = f"properties/{config.ga4_property_id}"

    def fetch_snapshot(self, reference_date: date | None = None) -> AnalyticsSnapshot:
        """Extrai todos os indicadores consolidados tendo reference_date (padrão: hoje) como data de referência."""
        ref_day = reference_date or date.today()
        prev_day = ref_day - timedelta(days=1)

        week_curr_end = ref_day
        week_curr_start = ref_day - timedelta(days=6)
        week_prev_end = week_curr_start - timedelta(days=1)
        week_prev_start = week_prev_end - timedelta(days=6)

        day_curr, day_prev, week_curr, week_prev = self._fetch_period_summaries(
            ref_day=ref_day,
            prev_day=prev_day,
            week_curr_start=week_curr_start,
            week_curr_end=week_curr_end,
            week_prev_start=week_prev_start,
            week_prev_end=week_prev_end,
        )

        daily_series = self._fetch_daily_series(
            start_date=week_prev_start,
            end_date=week_curr_end,
        )
        channels = self._fetch_channels(
            week_curr_start=week_curr_start,
            week_curr_end=week_curr_end,
            week_prev_start=week_prev_start,
            week_prev_end=week_prev_end,
        )
        funnel_stages = self._fetch_funnel_stages(
            week_curr_start=week_curr_start,
            week_curr_end=week_curr_end,
            week_prev_start=week_prev_start,
            week_prev_end=week_prev_end,
        )
        top_pages = self._fetch_top_pages(
            start_date=week_curr_start,
            end_date=week_curr_end,
            limit=10,
        )
        devices = self._fetch_devices(
            start_date=week_curr_start,
            end_date=week_curr_end,
        )
        cities = self._fetch_cities(
            start_date=week_curr_start,
            end_date=week_curr_end,
            limit=12,
        )
        (
            section_views,
            section_dimension_registered,
            section_view_total_users,
            section_view_total_events,
        ) = self._fetch_section_views(
            week_curr_start=week_curr_start,
            week_curr_end=week_curr_end,
            week_prev_start=week_prev_start,
            week_prev_end=week_prev_end,
        )
        custom_events = self._fetch_custom_events(
            week_curr_start=week_curr_start,
            week_curr_end=week_curr_end,
            week_prev_start=week_prev_start,
            week_prev_end=week_prev_end,
        )

        return AnalyticsSnapshot(
            site_name=self.config.site_name,
            site_url=self.config.site_url,
            property_id=self.config.ga4_property_id,
            measurement_id=self.config.ga4_measurement_id,
            reference_date=ref_day,
            generated_at=datetime.now(),
            is_demo=False,
            day_current=day_curr,
            day_previous=day_prev,
            week_current=week_curr,
            week_previous=week_prev,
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
            section_dimension_registered=section_dimension_registered,
            section_view_total_users=section_view_total_users,
            section_view_total_events=section_view_total_events,
            custom_events=custom_events,
            weekly_marketing_investment=self.config.weekly_marketing_investment,
        )

    def _run_report(self, request: RunReportRequest):
        return self.client.run_report(request)

    def _parse_period_row(self, metric_values) -> PeriodMetrics:
        active_users = _to_int(metric_values[0].value)
        new_users = _to_int(metric_values[1].value)
        sessions = _to_int(metric_values[2].value)
        engaged_sessions = _to_int(metric_values[3].value)
        engagement_rate = _to_float(metric_values[4].value) * 100.0
        total_engagement_sec = _to_float(metric_values[5].value)
        page_views = _to_int(metric_values[6].value)
        key_events = _to_int(metric_values[7].value)

        avg_eng = (total_engagement_sec / active_users) if active_users > 0 else 0.0
        return PeriodMetrics(
            active_users=active_users,
            new_users=new_users,
            sessions=sessions,
            engaged_sessions=engaged_sessions,
            engagement_rate=engagement_rate,
            avg_engagement_seconds=avg_eng,
            screen_page_views=page_views,
            key_events=key_events,
        )

    def _fetch_period_summaries(
        self,
        ref_day: date,
        prev_day: date,
        week_curr_start: date,
        week_curr_end: date,
        week_prev_start: date,
        week_prev_end: date,
    ) -> tuple[PeriodMetrics, PeriodMetrics, PeriodMetrics, PeriodMetrics]:
        request = RunReportRequest(
            property=self.property_resource,
            date_ranges=[
                DateRange(start_date=_iso(ref_day), end_date=_iso(ref_day), name="day_curr"),
                DateRange(start_date=_iso(prev_day), end_date=_iso(prev_day), name="day_prev"),
                DateRange(
                    start_date=_iso(week_curr_start),
                    end_date=_iso(week_curr_end),
                    name="week_curr",
                ),
                DateRange(
                    start_date=_iso(week_prev_start),
                    end_date=_iso(week_prev_end),
                    name="week_prev",
                ),
            ],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="newUsers"),
                Metric(name="sessions"),
                Metric(name="engagedSessions"),
                Metric(name="engagementRate"),
                Metric(name="userEngagementDuration"),
                Metric(name="screenPageViews"),
                Metric(name="keyEvents"),
            ],
        )
        response = self._run_report(request)

        buckets: dict[str, PeriodMetrics] = {
            "day_curr": PeriodMetrics(),
            "day_prev": PeriodMetrics(),
            "week_curr": PeriodMetrics(),
            "week_prev": PeriodMetrics(),
        }

        for row in response.rows:
            range_name = row.dimension_values[0].value if row.dimension_values else "day_curr"
            buckets[range_name] = self._parse_period_row(row.metric_values)

        return (
            buckets["day_curr"],
            buckets["day_prev"],
            buckets["week_curr"],
            buckets["week_prev"],
        )

    def _fetch_daily_series(self, start_date: date, end_date: date) -> list[DailyPoint]:
        request = RunReportRequest(
            property=self.property_resource,
            date_ranges=[DateRange(start_date=_iso(start_date), end_date=_iso(end_date))],
            dimensions=[Dimension(name="date")],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="newUsers"),
                Metric(name="sessions"),
                Metric(name="engagementRate"),
                Metric(name="screenPageViews"),
                Metric(name="keyEvents"),
            ],
            order_bys=[OrderBy(dimension=OrderBy.DimensionOrderBy(dimension_name="date"))],
        )
        response = self._run_report(request)

        by_day: dict[date, DailyPoint] = {}
        for row in response.rows:
            raw_date = row.dimension_values[0].value
            day_obj = datetime.strptime(raw_date, "%Y%m%d").date()
            by_day[day_obj] = DailyPoint(
                day=day_obj,
                active_users=_to_int(row.metric_values[0].value),
                new_users=_to_int(row.metric_values[1].value),
                sessions=_to_int(row.metric_values[2].value),
                engagement_rate=_to_float(row.metric_values[3].value) * 100.0,
                screen_page_views=_to_int(row.metric_values[4].value),
                key_events=_to_int(row.metric_values[5].value),
            )

        points: list[DailyPoint] = []
        cursor = start_date
        while cursor <= end_date:
            points.append(
                by_day.get(
                    cursor,
                    DailyPoint(
                        day=cursor,
                        active_users=0,
                        new_users=0,
                        sessions=0,
                        engagement_rate=0.0,
                        screen_page_views=0,
                        key_events=0,
                    ),
                )
            )
            cursor += timedelta(days=1)

        return points

    def _fetch_channels(
        self,
        week_curr_start: date,
        week_curr_end: date,
        week_prev_start: date,
        week_prev_end: date,
    ) -> list[ChannelMetrics]:
        request = RunReportRequest(
            property=self.property_resource,
            date_ranges=[
                DateRange(
                    start_date=_iso(week_curr_start),
                    end_date=_iso(week_curr_end),
                    name="curr",
                ),
                DateRange(
                    start_date=_iso(week_prev_start),
                    end_date=_iso(week_prev_end),
                    name="prev",
                ),
            ],
            dimensions=[Dimension(name="sessionDefaultChannelGroup")],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="sessions"),
                Metric(name="engagementRate"),
                Metric(name="userEngagementDuration"),
                Metric(name="keyEvents"),
            ],
            order_bys=[
                OrderBy(
                    metric=OrderBy.MetricOrderBy(metric_name="activeUsers"),
                    desc=True,
                )
            ],
            limit=30,
        )
        response = self._run_report(request)

        grouped: dict[str, dict[str, dict[str, float | int]]] = {}
        for row in response.rows:
            channel_name = row.dimension_values[0].value or "Não identificado"
            range_name = row.dimension_values[1].value if len(row.dimension_values) > 1 else "curr"
            users = _to_int(row.metric_values[0].value)
            sessions = _to_int(row.metric_values[1].value)
            eng_rate = _to_float(row.metric_values[2].value) * 100.0
            eng_sec = _to_float(row.metric_values[3].value)
            key_events = _to_int(row.metric_values[4].value)

            grouped.setdefault(channel_name, {})[range_name] = {
                "users": users,
                "sessions": sessions,
                "eng_rate": eng_rate,
                "avg_eng": (eng_sec / users) if users > 0 else 0.0,
                "key_events": key_events,
            }

        channels: list[ChannelMetrics] = []
        for ch_name, data in grouped.items():
            curr = data.get("curr", {})
            prev = data.get("prev", {})
            channels.append(
                ChannelMetrics(
                    channel=ch_name,
                    users_current=int(curr.get("users", 0)),
                    users_previous=int(prev.get("users", 0)),
                    sessions_current=int(curr.get("sessions", 0)),
                    sessions_previous=int(prev.get("sessions", 0)),
                    engagement_rate=float(curr.get("eng_rate", 0.0)),
                    avg_engagement_seconds=float(curr.get("avg_eng", 0.0)),
                    key_events=int(curr.get("key_events", 0)),
                )
            )

        channels.sort(key=lambda item: item.users_current, reverse=True)
        return channels[:12]

    def _fetch_funnel_stages(
        self,
        week_curr_start: date,
        week_curr_end: date,
        week_prev_start: date,
        week_prev_end: date,
    ) -> list[FunnelStageMetrics]:
        """Consulta usuários únicos deduplicados pelo GA4 em cada etapa do funil do NegocIA Gestão."""
        stages: list[FunnelStageMetrics] = []
        date_ranges = [
            DateRange(
                start_date=_iso(week_curr_start),
                end_date=_iso(week_curr_end),
                name="curr",
            ),
            DateRange(
                start_date=_iso(week_prev_start),
                end_date=_iso(week_prev_end),
                name="prev",
            ),
        ]

        for stage_def in FUNNEL_DEFINITIONS:
            filter_type = stage_def.get("filter_type", "page")
            if filter_type == "event":
                dim_filter = FilterExpression(
                    filter=Filter(
                        field_name="eventName",
                        string_filter=Filter.StringFilter(
                            match_type=Filter.StringFilter.MatchType.EXACT,
                            value=stage_def["event_name"],
                        ),
                    )
                )
                metrics = [
                    Metric(name="activeUsers"),
                    Metric(name="eventCount"),
                ]
            else:
                expressions: list[FilterExpression] = []
                for exact in stage_def["exact_paths"]:
                    expressions.append(
                        FilterExpression(
                            filter=Filter(
                                field_name="pagePath",
                                string_filter=Filter.StringFilter(
                                    match_type=Filter.StringFilter.MatchType.EXACT,
                                    value=exact,
                                ),
                            )
                        )
                    )
                for prefix in stage_def["prefixes"]:
                    expressions.append(
                        FilterExpression(
                            filter=Filter(
                                field_name="pagePath",
                                string_filter=Filter.StringFilter(
                                    match_type=Filter.StringFilter.MatchType.BEGINS_WITH,
                                    value=prefix,
                                ),
                            )
                        )
                    )

                dim_filter = (
                    expressions[0]
                    if len(expressions) == 1
                    else FilterExpression(
                        or_group=FilterExpressionList(expressions=expressions)
                    )
                )
                metrics = [
                    Metric(name="activeUsers"),
                    Metric(name="screenPageViews"),
                ]

            request = RunReportRequest(
                property=self.property_resource,
                date_ranges=date_ranges,
                metrics=metrics,
                dimension_filter=dim_filter,
            )
            response = self._run_report(request)

            curr_users = 0
            prev_users = 0
            curr_views = 0
            for row in response.rows:
                range_name = row.dimension_values[0].value if row.dimension_values else "curr"
                users = _to_int(row.metric_values[0].value)
                views = _to_int(row.metric_values[1].value)
                if range_name == "curr":
                    curr_users = users
                    curr_views = views
                elif range_name == "prev":
                    prev_users = users

            stages.append(
                FunnelStageMetrics(
                    key=stage_def["key"],
                    label=stage_def["label"],
                    routes_label=stage_def["routes_label"],
                    users_current=curr_users,
                    users_previous=prev_users,
                    views_current=curr_views,
                    source_type=filter_type,
                )
            )

        return stages

    def _fetch_top_pages(
        self, start_date: date, end_date: date, limit: int = 10
    ) -> list[PageMetrics]:
        request = RunReportRequest(
            property=self.property_resource,
            date_ranges=[DateRange(start_date=_iso(start_date), end_date=_iso(end_date))],
            dimensions=[Dimension(name="pagePath"), Dimension(name="pageTitle")],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="screenPageViews"),
                Metric(name="engagementRate"),
                Metric(name="userEngagementDuration"),
            ],
            order_bys=[
                OrderBy(
                    metric=OrderBy.MetricOrderBy(metric_name="activeUsers"),
                    desc=True,
                )
            ],
            limit=limit,
        )
        response = self._run_report(request)

        pages: list[PageMetrics] = []
        for row in response.rows:
            path = row.dimension_values[0].value or "/"
            title = row.dimension_values[1].value or path
            users = _to_int(row.metric_values[0].value)
            views = _to_int(row.metric_values[1].value)
            eng_rate = _to_float(row.metric_values[2].value) * 100.0
            total_eng = _to_float(row.metric_values[3].value)
            pages.append(
                PageMetrics(
                    page_path=path,
                    page_title=title,
                    active_users=users,
                    screen_page_views=views,
                    engagement_rate=eng_rate,
                    avg_engagement_seconds=(total_eng / users) if users > 0 else 0.0,
                )
            )
        return pages

    def _fetch_devices(self, start_date: date, end_date: date) -> list[DeviceMetrics]:
        request = RunReportRequest(
            property=self.property_resource,
            date_ranges=[DateRange(start_date=_iso(start_date), end_date=_iso(end_date))],
            dimensions=[Dimension(name="deviceCategory")],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="sessions"),
                Metric(name="engagementRate"),
            ],
            order_bys=[
                OrderBy(
                    metric=OrderBy.MetricOrderBy(metric_name="activeUsers"),
                    desc=True,
                )
            ],
        )
        response = self._run_report(request)

        devices: list[DeviceMetrics] = []
        for row in response.rows:
            devices.append(
                DeviceMetrics(
                    device=row.dimension_values[0].value or "other",
                    active_users=_to_int(row.metric_values[0].value),
                    sessions=_to_int(row.metric_values[1].value),
                    engagement_rate=_to_float(row.metric_values[2].value) * 100.0,
                )
            )
        return devices

    def _fetch_cities(
        self, start_date: date, end_date: date, limit: int = 12
    ) -> list[CityMetrics]:
        request = RunReportRequest(
            property=self.property_resource,
            date_ranges=[DateRange(start_date=_iso(start_date), end_date=_iso(end_date))],
            dimensions=[
                Dimension(name="city"),
                Dimension(name="region"),
                Dimension(name="country"),
            ],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="sessions"),
                Metric(name="engagementRate"),
            ],
            order_bys=[
                OrderBy(
                    metric=OrderBy.MetricOrderBy(metric_name="activeUsers"),
                    desc=True,
                )
            ],
            limit=limit,
        )
        response = self._run_report(request)

        cities: list[CityMetrics] = []
        for row in response.rows:
            cities.append(
                CityMetrics(
                    city=row.dimension_values[0].value or "(not set)",
                    region=row.dimension_values[1].value or "",
                    country=row.dimension_values[2].value or "",
                    active_users=_to_int(row.metric_values[0].value),
                    sessions=_to_int(row.metric_values[1].value),
                    engagement_rate=_to_float(row.metric_values[2].value) * 100.0,
                )
            )
        return cities

    def _fetch_section_views(
        self,
        week_curr_start: date,
        week_curr_end: date,
        week_prev_start: date,
        week_prev_end: date,
    ) -> tuple[list[SectionViewMetrics], bool, int, int]:
        """Consulta o evento section_view agrupado por customEvent:section_name (7d vs 7d ant.).

        Caso a dimensão personalizada `section_name` ainda não esteja registrada no Admin do GA4,
        captura InvalidArgument com segurança e retorna os totais de `section_view` + flag False.
        """
        event_filter = FilterExpression(
            filter=Filter(
                field_name="eventName",
                string_filter=Filter.StringFilter(
                    match_type=Filter.StringFilter.MatchType.EXACT,
                    value="section_view",
                ),
            )
        )

        # 1. Totais consolidados de section_view na semana atual (sempre válido)
        total_req = RunReportRequest(
            property=self.property_resource,
            date_ranges=[
                DateRange(
                    start_date=_iso(week_curr_start),
                    end_date=_iso(week_curr_end),
                )
            ],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="eventCount"),
            ],
            dimension_filter=event_filter,
        )
        total_resp = self._run_report(total_req)
        total_users = 0
        total_events = 0
        if total_resp.rows:
            total_users = _to_int(total_resp.rows[0].metric_values[0].value)
            total_events = _to_int(total_resp.rows[0].metric_values[1].value)

        # 2. Quebra por customEvent:section_name (requer dimensão personalizada no GA4)
        detail_req = RunReportRequest(
            property=self.property_resource,
            date_ranges=[
                DateRange(
                    start_date=_iso(week_curr_start),
                    end_date=_iso(week_curr_end),
                    name="curr",
                ),
                DateRange(
                    start_date=_iso(week_prev_start),
                    end_date=_iso(week_prev_end),
                    name="prev",
                ),
            ],
            dimensions=[Dimension(name="customEvent:section_name")],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="eventCount"),
            ],
            dimension_filter=event_filter,
            limit=30,
        )

        try:
            detail_resp = self._run_report(detail_req)
        except (InvalidArgument, GoogleAPICallError):
            empty_sections = [
                SectionViewMetrics(section_name=sec) for sec in LANDING_SECTIONS_ORDER
            ]
            return empty_sections, False, total_users, total_events

        grouped: dict[str, dict[str, dict[str, int]]] = {}
        for row in detail_resp.rows:
            raw_name = (row.dimension_values[0].value or "").strip().lower()
            if not raw_name or raw_name in ("(not set)", "not set"):
                continue
            range_name = row.dimension_values[1].value if len(row.dimension_values) > 1 else "curr"
            users = _to_int(row.metric_values[0].value)
            events = _to_int(row.metric_values[1].value)
            grouped.setdefault(raw_name, {})[range_name] = {
                "users": users,
                "events": events,
            }

        ordered_names = list(LANDING_SECTIONS_ORDER)
        for extra_name in grouped:
            if extra_name not in ordered_names:
                ordered_names.append(extra_name)

        sections: list[SectionViewMetrics] = []
        for sec_name in ordered_names:
            bucket = grouped.get(sec_name, {})
            curr = bucket.get("curr", {})
            prev = bucket.get("prev", {})
            sections.append(
                SectionViewMetrics(
                    section_name=sec_name,
                    users_current=int(curr.get("users", 0)),
                    users_previous=int(prev.get("users", 0)),
                    events_current=int(curr.get("events", 0)),
                    events_previous=int(prev.get("events", 0)),
                )
            )

        return sections, True, total_users, total_events

    def _fetch_custom_events(
        self,
        week_curr_start: date,
        week_curr_end: date,
        week_prev_start: date,
        week_prev_end: date,
    ) -> list[CustomEventMetrics]:
        """Consulta micro-conversões e erros de cadastro (7 dias atuais vs 7 anteriores)."""
        request = RunReportRequest(
            property=self.property_resource,
            date_ranges=[
                DateRange(
                    start_date=_iso(week_curr_start),
                    end_date=_iso(week_curr_end),
                    name="curr",
                ),
                DateRange(
                    start_date=_iso(week_prev_start),
                    end_date=_iso(week_prev_end),
                    name="prev",
                ),
            ],
            dimensions=[Dimension(name="eventName")],
            metrics=[
                Metric(name="activeUsers"),
                Metric(name="eventCount"),
            ],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="eventName",
                    in_list_filter=Filter.InListFilter(values=TRACKED_CUSTOM_EVENTS),
                )
            ),
            limit=20,
        )
        response = self._run_report(request)

        grouped: dict[str, dict[str, dict[str, int]]] = {}
        for row in response.rows:
            ev_name = (row.dimension_values[0].value or "").strip()
            range_name = row.dimension_values[1].value if len(row.dimension_values) > 1 else "curr"
            grouped.setdefault(ev_name, {})[range_name] = {
                "users": _to_int(row.metric_values[0].value),
                "events": _to_int(row.metric_values[1].value),
            }

        results: list[CustomEventMetrics] = []
        for ev_name in TRACKED_CUSTOM_EVENTS:
            bucket = grouped.get(ev_name, {})
            curr = bucket.get("curr", {})
            prev = bucket.get("prev", {})
            results.append(
                CustomEventMetrics(
                    event_name=ev_name,
                    users_current=int(curr.get("users", 0)),
                    users_previous=int(prev.get("users", 0)),
                    events_current=int(curr.get("events", 0)),
                    events_previous=int(prev.get("events", 0)),
                )
            )

        return results
