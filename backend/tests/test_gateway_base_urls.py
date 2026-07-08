"""
Regression tests for provider gateway base URL support.
"""
from types import SimpleNamespace

from app.services.app_settings.validation.anthropic_validator import validate_anthropic_key
from app.services.app_settings.validation.openai_validator import validate_openai_key
from app.services.integrations.claude.claude_service import ClaudeService
from app.services.integrations.openai.openai_service import OpenAIService


class TestClaudeGatewayBaseUrl:
    def test_service_passes_base_url_to_anthropic_client(self, monkeypatch):
        captured = {}

        class FakeAnthropic:
            def __init__(self, **kwargs):
                captured.update(kwargs)

        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gateway.example.com/anthropic")
        monkeypatch.setattr("app.services.integrations.claude.claude_service.anthropic.Anthropic", FakeAnthropic)

        service = ClaudeService()
        service._get_client()

        assert captured["api_key"] == "test-key"
        assert captured["base_url"] == "https://gateway.example.com/anthropic"

    def test_validator_passes_base_url_to_anthropic_client(self, monkeypatch):
        captured = {}

        class FakeMessages:
            def count_tokens(self, **kwargs):
                return SimpleNamespace(input_tokens=1)

        class FakeAnthropic:
            def __init__(self, **kwargs):
                captured.update(kwargs)
                self.messages = FakeMessages()

        monkeypatch.setattr("app.services.app_settings.validation.anthropic_validator.anthropic.Anthropic", FakeAnthropic)

        is_valid, message = validate_anthropic_key(
            "test-key",
            base_url="https://gateway.example.com/anthropic",
        )

        assert is_valid is True
        assert "Valid Anthropic API key" in message
        assert captured["api_key"] == "test-key"
        assert captured["base_url"] == "https://gateway.example.com/anthropic"


class TestOpenAIGatewayBaseUrl:
    def test_service_passes_base_url_to_openai_client(self, monkeypatch):
        captured = {}

        class FakeOpenAI:
            def __init__(self, **kwargs):
                captured.update(kwargs)

        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://gateway.example.com/openai")
        monkeypatch.setattr("app.services.integrations.openai.openai_service.OpenAI", FakeOpenAI)

        service = OpenAIService()
        service._get_client()

        assert captured["api_key"] == "test-key"
        assert captured["base_url"] == "https://gateway.example.com/openai"

    def test_validator_passes_base_url_to_openai_client(self, monkeypatch):
        captured = {}

        class FakeEmbeddings:
            def create(self, **kwargs):
                return SimpleNamespace(data=[SimpleNamespace(embedding=[0.1])])

        class FakeOpenAI:
            def __init__(self, **kwargs):
                captured.update(kwargs)
                self.embeddings = FakeEmbeddings()

        monkeypatch.setattr("app.services.app_settings.validation.openai_validator.openai.OpenAI", FakeOpenAI)

        is_valid, message = validate_openai_key(
            "test-key",
            base_url="https://gateway.example.com/openai",
        )

        assert is_valid is True
        assert "Valid OpenAI API key" in message
        assert captured["api_key"] == "test-key"
        assert captured["base_url"] == "https://gateway.example.com/openai"
