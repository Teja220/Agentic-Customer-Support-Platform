"""Single place that constructs the chat model, so every node uses the same
provider/model/temperature configuration.
"""

from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import get_settings


@lru_cache
def get_chat_model(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    settings = get_settings()
    return ChatGoogleGenerativeAI(
        model=settings.model_name,
        google_api_key=settings.google_api_key,
        temperature=temperature,
        # Gemini's free tier is rate-limited (as low as 10 requests/minute on
        # some models); a single conversation turn can make 2-3 calls
        # (classify/decision/response), so transient 429s are expected under
        # any real load. Retry with backoff instead of surfacing a 500.
        max_retries=6,
    )
