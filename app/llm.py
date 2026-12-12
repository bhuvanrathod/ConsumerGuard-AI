
"""
llm.py
------
Calls the Gemini API and returns the model's text response.

The API key is loaded securely from the .env file.
Uses the current Google Gen AI Python SDK.

Retry behaviour:
  Transient errors (HTTP 503 UNAVAILABLE, 429 RESOURCE_EXHAUSTED) are retried
  up to MAX_RETRIES times with exponential backoff (1 s, 2 s, 4 s).
  Non-retryable errors (400 BAD_REQUEST, 404 NOT_FOUND, etc.) are raised
  immediately without retrying.
"""

import os
import time

from dotenv import load_dotenv
from google import genai

# Load environment variables from .env
load_dotenv()

_MODEL_NAME = "gemini-3.6-flash"

# Retry configuration
MAX_RETRIES = 3
_BACKOFF_BASE_SECONDS = 1  # wait 1s, 2s, 4s between attempts

# Validate API key
_api_key = os.environ.get("GEMINI_API_KEY")

if not _api_key:
    raise ValueError(
        "GEMINI_API_KEY is not set in the environment. "
        "Please check your .env file."
    )

# Initialize Gemini client
_client = genai.Client(api_key=_api_key)


def _is_retryable(exc: Exception) -> bool:
    """
    Return True if the exception represents a transient, retryable error.

    Retryable:
      - HTTP 503 / gRPC UNAVAILABLE  â€” temporary high demand or server overload
      - HTTP 429 / gRPC RESOURCE_EXHAUSTED â€” rate limit or quota exceeded

    Not retryable (return False):
      - HTTP 400 BAD_REQUEST     â€” malformed prompt; retrying will not help
      - HTTP 404 NOT_FOUND       â€” wrong model name or endpoint
      - Any other error          â€” treat as permanent until proven otherwise
    """
    msg = str(exc).upper()
    # Match common status codes and their gRPC text equivalents
    retryable_signals = ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")
    non_retryable_signals = ("400", "BAD_REQUEST", "404", "NOT_FOUND")

    if any(s in msg for s in non_retryable_signals):
        return False
    # A used-up daily quota cannot recover within a few seconds.
    if "PERDAY" in msg:
        return False
    return any(s in msg for s in retryable_signals)


def generate(prompt: str) -> str:
    """
    Send a prompt to Gemini and return the generated text.

    Retries up to MAX_RETRIES times on transient 503/429 errors with
    exponential backoff. Raises RuntimeError on failure.
    """
    last_exc: Exception | None = None

    for attempt in range(MAX_RETRIES + 1):  # attempt 0 â€¦ MAX_RETRIES
        try:
            response = _client.models.generate_content(
                model=_MODEL_NAME,
                contents=prompt,
            )

            if not response.text:
                raise RuntimeError("Gemini returned an empty response.")

            return response.text

        except RuntimeError:
            # Empty-response error from above â€” not retryable
            raise

        except Exception as exc:
            last_exc = exc

            if not _is_retryable(exc):
                # Non-transient error â€” fail immediately
                raise RuntimeError(
                    f"Gemini API call failed: {exc}\n"
                    "Check your API key, quota, and network connection."
                ) from exc

            if attempt < MAX_RETRIES:
                wait = _BACKOFF_BASE_SECONDS * (2 ** attempt)  # 1s, 2s, 4s
                time.sleep(wait)
                # Loop continues to the next attempt
            # If attempt == MAX_RETRIES, fall through to raise below

    # All retries exhausted
    raise RuntimeError(
        "AI service temporarily unavailable â€” Gemini returned a temporary error "
        f"after {MAX_RETRIES} retries ({last_exc}). "
        "Please try again in a moment."
    ) from last_exc



