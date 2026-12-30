from __future__ import annotations

from finance_analyst.config import Settings, configure_environment, get_settings
from finance_analyst.db import Base, make_engine, make_session_factory
from finance_analyst.llm import get_embedder, get_llm
from finance_analyst.service import FinanceService


def build_service(settings: Settings | None = None, *, llm=None, embedder=None) -> FinanceService:
    settings = settings or get_settings()
    configure_environment(settings)
    engine = make_engine(settings.database_url)
    if settings.auto_create_tables:
        Base.metadata.create_all(engine)
    return FinanceService(
        settings,
        make_session_factory(engine),
        llm or get_llm(settings),
        embedder or get_embedder(settings),
    )
