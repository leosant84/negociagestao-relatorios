"""Modelos de dados estruturados para coleta e análise do GA4 — NegocIA Gestão."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class PeriodMetrics:
    """Métricas consolidadas de um período (dia ou semana)."""

    active_users: int = 0
    new_users: int = 0
    sessions: int = 0
    engaged_sessions: int = 0
    engagement_rate: float = 0.0  # percentual 0..100
    avg_engagement_seconds: float = 0.0
    screen_page_views: int = 0
    key_events: int = 0

    @property
    def returning_users(self) -> int:
        return max(0, self.active_users - self.new_users)

    @property
    def bounce_rate(self) -> float:
        return max(0.0, min(100.0, 100.0 - self.engagement_rate))

    @property
    def pages_per_session(self) -> float:
        if self.sessions <= 0:
            return 0.0
        return self.screen_page_views / self.sessions

    @property
    def new_users_share(self) -> float:
        if self.active_users <= 0:
            return 0.0
        return min(100.0, (self.new_users / self.active_users) * 100.0)


@dataclass
class DailyPoint:
    """Ponto diário da série temporal (últimos 14 dias)."""

    day: date
    active_users: int
    new_users: int
    sessions: int
    engagement_rate: float  # 0..100
    screen_page_views: int
    key_events: int = 0


@dataclass
class ChannelMetrics:
    """Desempenho semanal por canal de aquisição (atual vs semana anterior)."""

    channel: str
    users_current: int
    users_previous: int
    sessions_current: int
    sessions_previous: int
    engagement_rate: float  # 0..100
    avg_engagement_seconds: float
    key_events: int = 0


@dataclass
class PageMetrics:
    """Desempenho semanal por página do site."""

    page_path: str
    page_title: str
    active_users: int
    screen_page_views: int
    engagement_rate: float  # 0..100
    avg_engagement_seconds: float


@dataclass
class FunnelStageMetrics:
    """Etapa do funil de aquisição e conversão do NegocIA Gestão (7 dias)."""

    key: str
    label: str
    routes_label: str
    users_current: int
    users_previous: int
    views_current: int
    source_type: str = "page"  # "page" | "event"


@dataclass
class SectionViewMetrics:
    """Engajamento por seção da Landing Page (evento customizado section_view)."""

    section_name: str
    users_current: int = 0
    users_previous: int = 0
    events_current: int = 0
    events_previous: int = 0


@dataclass
class CustomEventMetrics:
    """Métricas semanais de micro-conversões e erros de cadastro no GA4."""

    event_name: str
    users_current: int = 0
    users_previous: int = 0
    events_current: int = 0
    events_previous: int = 0


@dataclass
class DeviceMetrics:
    """Distribuição semanal por categoria de dispositivo."""

    device: str
    active_users: int
    sessions: int
    engagement_rate: float  # 0..100


@dataclass
class CityMetrics:
    """Distribuição semanal por cidade/localidade dos usuários."""

    city: str
    region: str
    country: str
    active_users: int
    sessions: int
    engagement_rate: float  # 0..100


@dataclass
class AnalyticsSnapshot:
    """Fotografia completa extraída do GA4 (ou modo demonstração) para uma data de referência."""

    site_name: str
    site_url: str
    property_id: str
    measurement_id: str
    reference_date: date
    generated_at: datetime
    is_demo: bool

    # Comparativo Diário (Dia de referência vs Dia anterior)
    day_current: PeriodMetrics
    day_previous: PeriodMetrics

    # Comparativo Semanal (Últimos 7 dias fechados vs 7 dias anteriores)
    week_current: PeriodMetrics
    week_previous: PeriodMetrics
    week_current_start: date
    week_current_end: date
    week_previous_start: date
    week_previous_end: date

    # Séries e quebras detalhadas
    daily_series: list[DailyPoint] = field(default_factory=list)
    channels: list[ChannelMetrics] = field(default_factory=list)
    funnel_stages: list[FunnelStageMetrics] = field(default_factory=list)
    top_pages: list[PageMetrics] = field(default_factory=list)
    devices: list[DeviceMetrics] = field(default_factory=list)
    cities: list[CityMetrics] = field(default_factory=list)
    section_views: list[SectionViewMetrics] = field(default_factory=list)
    section_dimension_registered: bool = True
    section_view_total_users: int = 0
    section_view_total_events: int = 0
    custom_events: list[CustomEventMetrics] = field(default_factory=list)

    # Opcional: investimento semanal informado em configuração (R$)
    weekly_marketing_investment: float = 0.0
