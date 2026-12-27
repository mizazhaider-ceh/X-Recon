"""The AI services X-Recon can talk to. All of them accept OpenAI-style requests."""

from dataclasses import dataclass
from urllib.parse import urlsplit

CUSTOM_ADDRESS = "XRECON_AI_BASE_URL"


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    address: str
    key_name: str = ""     # the name of its line in .env
    note: str = ""
    local: bool = False
    key_page: str = ""

    def base_url(self, settings) -> str:
        return (self.address or settings.key(CUSTOM_ADDRESS)).rstrip("/")

    def ready(self, settings) -> bool:
        """Whether it has the address and key it needs."""
        if self.id == "custom":
            return urlsplit(self.base_url(settings)).scheme in ("http", "https")  # some own servers need no key
        return self.local or bool(settings.key(self.key_name))


PROVIDERS = {provider.id: provider for provider in (
    Provider("ollama", "Ollama (on this computer)", "http://127.0.0.1:11434/v1", local=True,
             note="Nothing leaves your computer. Best for client work and private programmes."),
    Provider("gemini", "Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY",
             note="Has a free tier. Google may use free prompts to improve its products.",
             key_page="https://aistudio.google.com/apikey"),
    Provider("groq", "Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY",
             note="Has a free tier with daily limits.", key_page="https://console.groq.com/keys"),
    Provider("openrouter", "OpenRouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
             note="Many models with one key. Models that end in :free cost nothing, with daily limits.",
             key_page="https://openrouter.ai/settings/keys"),
    Provider("cerebras", "Cerebras", "https://api.cerebras.ai/v1", "CEREBRAS_API_KEY",
             note="The provider of X-Recon 3.0. Check on its site whether your account can still use it.",
             key_page="https://cloud.cerebras.ai/"),
    Provider("custom", "Another service", "", "XRECON_AI_API_KEY",
             note=f"Any service with OpenAI-style requests. Put its address in .env as {CUSTOM_ADDRESS}."),
)}
