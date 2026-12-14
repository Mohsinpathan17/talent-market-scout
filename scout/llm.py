"""Single place that creates the chat model, so providers can be swapped via .env.

Supported LLM_PROVIDER values: gemini (default for this project), openai, anthropic.
"""
from langchain_core.language_models import BaseChatModel

from .config import load_settings


def get_chat_model(temperature: float = 0.0) -> BaseChatModel:
    settings = load_settings()
    if settings.llm_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=settings.llm_model, temperature=temperature)
    if settings.llm_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=settings.llm_model, temperature=temperature, max_tokens=2048)
    if settings.llm_provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=settings.llm_model, temperature=temperature)
    raise ValueError(f"Unknown LLM_PROVIDER '{settings.llm_provider}'. Use gemini, openai or anthropic.")
