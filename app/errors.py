"""
errors.py
---------
Pipeline exceptions that carry a message safe to show to end users.

Both classes subclass RuntimeError, so existing `except RuntimeError` callers
keep working. The original exception stays attached as __cause__ for server
logs; its text is never sent to the browser.
"""


class PipelineError(RuntimeError):
    """A pipeline failure with a machine code, HTTP status and safe message."""

    def __init__(self, code: str, user_message: str, status: int = 503):
        super().__init__(user_message)
        self.code = code
        self.user_message = user_message
        self.status = status


class RetrievalError(PipelineError):
    def __init__(self, user_message: str = (
        "The legal knowledge base could not be searched. "
        "Ask an administrator to check or re-ingest the documents."
    )):
        super().__init__("retrieval_failed", user_message, 503)


class GenerationError(PipelineError):
    pass


def classify_generation_error(exc: Exception) -> GenerationError:
    """Turn a Gemini client exception into a GenerationError with safe wording."""
    # Include the chained cause: llm.generate wraps the SDK exception.
    text = f"{type(exc).__name__} {exc} {type(exc.__cause__).__name__} {exc.__cause__}".upper()

    def has(*signals: str) -> bool:
        return any(signal in text for signal in signals)

    if has("PERDAY"):
        return GenerationError(
            "daily_quota_exceeded",
            "Today's AI request limit has been used up. Try again after the daily quota "
            "resets, or ask the administrator to raise the limit.",
            429,
        )
    if has("429", "RESOURCE_EXHAUSTED", "QUOTA"):
        return GenerationError(
            "quota_exceeded",
            "The AI service quota has been reached. Wait a few minutes and try again.",
            429,
        )
    if has("API_KEY", "API KEY", "PERMISSION_DENIED", "UNAUTHENTICATED", "401 ", "403 ",
           "GEMINI_API_KEY"):
        return GenerationError(
            "ai_configuration",
            "The AI service is not configured correctly. Ask the administrator to check the API key.",
            503,
        )
    if has("CONNECTERROR", "CONNECTIONERROR", "GETADDRINFO", "TIMEOUT", "TIMED OUT",
           "NAME RESOLUTION", "NETWORK", "SSL"):
        return GenerationError(
            "network_error",
            "The AI service could not be reached. Check the internet connection and try again.",
            503,
        )
    if has("503", "UNAVAILABLE", "500 INTERNAL", "OVERLOADED"):
        return GenerationError(
            "ai_unavailable",
            "The AI service is temporarily unavailable. Please try again in a moment.",
            503,
        )
    if has("EMPTY RESPONSE"):
        return GenerationError(
            "empty_response",
            "The AI service returned an empty answer. Try rephrasing your description.",
            502,
        )
    return GenerationError(
        "ai_error",
        "The AI service could not generate an answer. Please try again.",
        502,
    )
