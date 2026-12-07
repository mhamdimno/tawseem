"""The AI model Tawseem's agents use, built with Pydantic AI.

Primary: **tokenharbor** (https://tokenharbor.ai/v1, an OpenAI-compatible API) running **DeepSeek V4.1 Flash**.
Then two fallbacks so a run never dies with a single provider: OpenRouter (free models), then OpenAI.

The keys are read from the project's .env file (TOKENHARBOR_API_KEY, OPENROUTER_API_KEY, optional OPENAI_API_KEY);
if TOKENHARBOR_API_KEY is not set, the tokenharbor key file (~/.secrets/tokenharbor-key) is used. When a provider
is busy or rate-limited, the call waits a little and tries again.

Change models without editing code, e.g. in .env:
    TOKENHARBOR_MODEL=deepseek-v4.1-flash:free
    TOKENHARBOR_BACKUP_MODEL=deepseek-v4-flash:free
"""

import os

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")  # hide pydantic-ai's advert banner

import asyncio
import threading
import time
from functools import cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_ai.exceptions import ModelRateLimitError, ModelServerError, ModelUnavailableError
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.openrouter import OpenRouterModel, OpenRouterProvider
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.openrouter import OpenRouterModelProfile
from pydantic_ai.settings import ModelSettings

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


# --- tokenharbor: the primary provider (OpenAI-compatible) -----------------------------
TOKENHARBOR_URL = os.getenv("TOKENHARBOR_BASE_URL", "https://tokenharbor.ai/v1")
TOKENHARBOR_MODELS = [
    os.getenv("TOKENHARBOR_MODEL", "deepseek-v4.1-flash:free"),
    os.getenv("TOKENHARBOR_BACKUP_MODEL", "deepseek-v4-flash:free"),
]


def _tokenharbor_key():
    """TOKENHARBOR_API_KEY from .env, else the local key file (~/.secrets/tokenharbor-key)."""
    key = os.getenv("TOKENHARBOR_API_KEY")
    if key:
        return key.strip()
    path = Path.home() / ".secrets" / "tokenharbor-key"
    return path.read_text().strip() if path.exists() else None


TOKENHARBOR_KEY = _tokenharbor_key()

# --- optional fallbacks -----------------------------------------------------------------
# OpenRouter's ':free' models cost nothing. Override with OPENROUTER_MODEL / OPENROUTER_BACKUP_MODEL in .env.
OPENROUTER_MODELS = [
    os.getenv("OPENROUTER_MODEL", "baidu/ernie-5.5-flash-preview:free"),
    os.getenv("OPENROUTER_BACKUP_MODEL", "nvidia/nemotron-3.5-super-vl:free"),
]
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")

OPENROUTER_KEY, OPENAI_KEY = os.getenv("OPENROUTER_API_KEY"), os.getenv("OPENAI_API_KEY")
READY = bool(TOKENHARBOR_KEY or OPENROUTER_KEY or OPENAI_KEY)
NO_KEY = ("No AI key set. Put TOKENHARBOR_API_KEY in the .env file (or create ~/.secrets/tokenharbor-key), "
          "then restart: python start_integration.py")


# OpenRouter doesn't advertise its free models' JSON-schema support to Pydantic AI, so turn it on:
# ai.py's reader agent asks for the answer as the model's native JSON output (NativeOutput).
# https://openrouter.ai/docs/guides/structured-outputs
OPENROUTER_PROFILE = OpenRouterModelProfile(supports_json_schema_output=True)


# Give up on a call after 30 seconds (then the next model is tried), so a run never hangs.
SETTINGS = ModelSettings(timeout=int(os.getenv("MODEL_TIMEOUT", "30")))
# Seconds to wait before each new try when the AI service is busy or rate-limited.
RETRY_WAITS = [5, 10, 20, 30]
# The errors worth a new try: too many requests (429), busy (503), other server errors.
RETRYABLE = (ModelRateLimitError, ModelUnavailableError, ModelServerError)


# Builds the AI model once: tokenharbor (DeepSeek V4.1 Flash) first, then OpenRouter, then OpenAI.
@cache
def model():
    if not READY:
        raise RuntimeError(NO_KEY)
    chain = []
    if TOKENHARBOR_KEY:
        provider = OpenAIProvider(base_url=TOKENHARBOR_URL, api_key=TOKENHARBOR_KEY)
        chain += [OpenAIChatModel(name, provider=provider) for name in TOKENHARBOR_MODELS if name]
    if OPENROUTER_KEY:
        provider = OpenRouterProvider(api_key=OPENROUTER_KEY)
        chain += [
            OpenRouterModel(name, provider=provider, profile=OPENROUTER_PROFILE)
            for name in OPENROUTER_MODELS
            if name
        ]
    if OPENAI_KEY:
        chain.append(OpenAIChatModel(OPENAI_MODEL))
    return FallbackModel(*chain)


# ONE background event loop runs every AI call. The pipeline reads many e-mails at once from several threads,
# and the model's internet connection must always be used from the same loop.
_loop = asyncio.new_event_loop()
threading.Thread(target=_loop.run_forever, daemon=True).start()


# Sends a prompt to an AI agent and returns its answer; tries again when the AI service is busy or rate-limited.
def run(agent, prompt):
    for wait in RETRY_WAITS + [None]:
        try:
            return asyncio.run_coroutine_threadsafe(agent.run(prompt), _loop).result()
        except (*RETRYABLE, ExceptionGroup) as e:
            if wait is None or not _retryable(e):
                raise
            time.sleep(wait)


# True when the AI failed only because it was busy or rate-limited, so trying again makes sense.
def _retryable(e):
    """FallbackModel wraps the errors of all its models in a group: retry only if every model failed that way."""
    if isinstance(e, ExceptionGroup):
        return all(_retryable(x) for x in e.exceptions)
    return isinstance(e, RETRYABLE)
