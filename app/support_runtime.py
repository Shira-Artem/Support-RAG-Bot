"""Build the established RAG pipeline without importing or starting a bot."""
import logging
from types import SimpleNamespace
from app.config import get_settings
from app.compat import build_answer_rag
from app.answer_service import AnswerService
from app.source_first_service import SourceFirstService


def build_support_runtime(store):
    settings = get_settings(require_telegram_allowlist=False)
    if settings.rag_engine != 'source_first':
        raise RuntimeError('CRM API requires the configured source_first pipeline')
    from app.runtime import validate_collection
    validate_collection(settings=settings)
    rag = build_answer_rag(settings.docs_dir)
    return SimpleNamespace(settings=settings, conversations=store,
        answer_service=AnswerService(rag, settings),
        source_first_service=SourceFirstService(rag, settings, settings.docs_dir.parent.parent, retail_glossary=True),
        logger=logging.getLogger('support.api'))
