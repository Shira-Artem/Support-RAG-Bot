import asyncio

from app.config import get_settings
from app.handoff import HandoffSettings
from app.telegram_transport import build_telegram_request


def test_optional_telegram_proxy_reaches_bot_api_transport(monkeypatch):
    proxy = "http://proxy.example:8080"
    monkeypatch.setenv("TELEGRAM_PROXY", proxy)
    settings = get_settings(require_telegram_allowlist=False)
    assert settings.telegram_proxy == proxy
    assert HandoffSettings.from_env().proxy_url == proxy

    request = build_telegram_request(settings.telegram_proxy)
    try:
        assert request._client_kwargs["proxy"] == proxy
    finally:
        asyncio.run(request.shutdown())


def test_empty_telegram_proxy_keeps_direct_transport(monkeypatch):
    monkeypatch.delenv("TELEGRAM_PROXY", raising=False)
    request = build_telegram_request(get_settings(require_telegram_allowlist=False).telegram_proxy)
    try:
        assert request._client_kwargs["proxy"] is None
    finally:
        asyncio.run(request.shutdown())
