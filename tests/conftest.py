import pytest
from httpx import ASGITransport, AsyncClient

from cgrc.core.config import StorageBackend, reset_settings_cache
from cgrc.services.audit_log_store import get_memory_audit_log_store
from cgrc.services.app_registry_store import get_memory_app_registry
from cgrc.services.appeal_store import get_memory_appeal_store
from cgrc.services.content_store import get_memory_store
from cgrc.services.penalty_store import get_memory_penalty_store
from cgrc.services.queue_config_store import get_memory_queue_config_store
from cgrc.services.registration_store import get_memory_registration_store
from cgrc.services.policy_registry import reset_active_rules
from cgrc.services.registration_registry import reset_registration_rules
from cgrc.services.wordlist_registry import reset_wordlist_registry
from cgrc.services.wordlist_store import get_memory_wordlist_store
from cgrc.services.reviewer_store import get_memory_reviewer_store
from cgrc.services.review_store import get_memory_review_store
from cgrc.services.routing_registry import reset_routing_config
from cgrc.services.strategy_store import get_memory_strategy_store
from cgrc.services.standard_store import get_memory_standard_store
from cgrc.services.tag_store import get_memory_tag_store
from cgrc.services.webhook_store import get_memory_webhook_store


@pytest.fixture(autouse=True)
def use_memory_storage(monkeypatch):
    """Tests use in-memory storage; no file DB side effects."""
    monkeypatch.setenv("CGRC_STORAGE__BACKEND", StorageBackend.MEMORY.value)
    reset_settings_cache()
    reset_active_rules()
    reset_routing_config()
    reset_registration_rules()
    reset_wordlist_registry()
    get_memory_store().clear()
    get_memory_penalty_store().clear()
    get_memory_appeal_store().clear()
    get_memory_registration_store().clear()
    get_memory_review_store().clear()
    get_memory_webhook_store().clear()
    get_memory_strategy_store().clear()
    get_memory_standard_store().clear()
    get_memory_queue_config_store().clear()
    get_memory_audit_log_store().clear()
    get_memory_wordlist_store().clear()
    get_memory_tag_store().clear()
    get_memory_app_registry().clear()
    get_memory_reviewer_store().clear()
    yield
    reset_settings_cache()
    reset_active_rules()
    reset_routing_config()
    reset_registration_rules()
    reset_wordlist_registry()
    get_memory_store().clear()
    get_memory_penalty_store().clear()
    get_memory_appeal_store().clear()
    get_memory_registration_store().clear()
    get_memory_review_store().clear()
    get_memory_webhook_store().clear()
    get_memory_strategy_store().clear()
    get_memory_standard_store().clear()
    get_memory_queue_config_store().clear()
    get_memory_audit_log_store().clear()
    get_memory_wordlist_store().clear()
    get_memory_tag_store().clear()
    get_memory_app_registry().clear()
    get_memory_reviewer_store().clear()


@pytest.fixture
async def client():
    from cgrc.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
