import asyncio
import os
import time
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception
import google.genai.errors
from src.logger import get_logger

load_dotenv()

logger = get_logger("llm_factory")

# --------------------------------------------------------------------------- #
# Rate limiter
# --------------------------------------------------------------------------- #

class RateLimiter:
    def __init__(self, requests_per_minute: int = 5):
        self.min_interval = 60.0 / requests_per_minute
        self.last_request_time = 0.0

    async def wait_if_needed(self):
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            await asyncio.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()

    def wait_if_needed_sync(self):
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()

rate_limiter = RateLimiter(requests_per_minute=5)

# --------------------------------------------------------------------------- #
# 에러 분류
# --------------------------------------------------------------------------- #

def _is_retryable_error(e: Exception) -> bool:
    """429 rate limit — 같은 모델에서 재시도"""
    if isinstance(e, google.genai.errors.ClientError):
        return "RESOURCE_EXHAUSTED" in str(e) or "429" in str(e)
    return False

def _is_fallback_error(e: Exception) -> bool:
    """503 unavailable — 다음 모델로 전환"""
    if isinstance(e, google.genai.errors.ServerError):
        return "503" in str(e) or "UNAVAILABLE" in str(e)
    return False

# --------------------------------------------------------------------------- #
# 단일 모델 재시도 래퍼
# --------------------------------------------------------------------------- #

@retry(
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception(lambda e: _is_retryable_error(e) or _is_fallback_error(e)),
    before_sleep=lambda s: logger.warning(
        "Retry %d/2 in %.1fs... (%s)",
        s.attempt_number, s.next_action.sleep, type(s.outcome.exception()).__name__,
    ),
    reraise=True,
)
def _invoke_single(llm_instance, messages, **kwargs):
    rate_limiter.wait_if_needed_sync()
    return llm_instance.invoke(messages, **kwargs)


@retry(
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception(lambda e: _is_retryable_error(e) or _is_fallback_error(e)),
    before_sleep=lambda s: logger.warning(
        "Retry %d/2 in %.1fs... (%s)",
        s.attempt_number, s.next_action.sleep, type(s.outcome.exception()).__name__,
    ),
    reraise=True,
)
async def _ainvoke_single(llm_instance, messages, **kwargs):
    await rate_limiter.wait_if_needed()
    return await llm_instance.ainvoke(messages, **kwargs)

# --------------------------------------------------------------------------- #
# Model Pool
# --------------------------------------------------------------------------- #

# Google 모델 우선순위 (primary는 환경변수로 덮어씀)
_GOOGLE_FALLBACK_MODELS = ["gemini-1.5-flash", "gemini-1.5-flash-8b"]
_ANTHROPIC_FALLBACK_MODEL = "claude-3-5-haiku-20241022"


def _build_model_pool() -> list:
    """사용 가능한 API 키 기반으로 모델 인스턴스 리스트를 구성한다."""
    pool = []
    gemini_key = os.getenv("GEMINI_API_KEY")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    primary_provider = os.getenv("LLM_PROVIDER", "google").lower()
    primary_model = os.getenv("LLM_MODEL", "")

    if gemini_key:
        google_models = [primary_model or "gemini-2.0-flash"] + _GOOGLE_FALLBACK_MODELS
        seen: set[str] = set()
        for m in google_models:
            if m and m not in seen:
                seen.add(m)
                pool.append(ChatGoogleGenerativeAI(
                    model=m,
                    google_api_key=gemini_key,
                    convert_system_message_to_human=True,
                ))

    if anthropic_key:
        a_model = primary_model if primary_provider == "anthropic" else _ANTHROPIC_FALLBACK_MODEL
        pool.append(ChatAnthropic(model=a_model, anthropic_api_key=anthropic_key))

    if not pool:
        raise ValueError("No LLM API key configured. Set GEMINI_API_KEY or ANTHROPIC_API_KEY.")

    names = [getattr(m, "model", "?") for m in pool]
    logger.info("Model pool ready: %s", " → ".join(names))
    return pool


class ModelPoolLLM:
    """여러 모델을 순차 시도하는 LLM 풀. 503 발생 시 자동으로 다음 모델로 전환."""

    def __init__(self, models: list):
        self.models = models

    def invoke(self, messages, **kwargs):
        last_exc: Exception | None = None
        for i, model in enumerate(self.models):
            model_name = getattr(model, "model", f"model[{i}]")
            try:
                result = _invoke_single(model, messages, **kwargs)
                if i > 0:
                    logger.info("[pool] recovered with %s", model_name)
                return result
            except Exception as e:
                last_exc = e
                if _is_fallback_error(e) or _is_retryable_error(e):
                    logger.warning("[pool] %s failed (%s), trying next...", model_name, type(e).__name__)
                    continue
                raise  # 인증 오류 등 비복구 에러는 즉시 실패
        logger.error("[pool] all %d models failed. last error: %s", len(self.models), last_exc)
        raise last_exc  # type: ignore[misc]

    async def ainvoke(self, messages, **kwargs):
        last_exc: Exception | None = None
        for i, model in enumerate(self.models):
            model_name = getattr(model, "model", f"model[{i}]")
            try:
                result = await _ainvoke_single(model, messages, **kwargs)
                if i > 0:
                    logger.info("[pool] recovered with %s", model_name)
                return result
            except Exception as e:
                last_exc = e
                if _is_fallback_error(e) or _is_retryable_error(e):
                    logger.warning("[pool] %s failed (%s), trying next...", model_name, type(e).__name__)
                    continue
                raise
        logger.error("[pool] all %d models failed. last error: %s", len(self.models), last_exc)
        raise last_exc  # type: ignore[misc]

    def bind_tools(self, tools):
        bound = [m.bind_tools(tools) for m in self.models]
        return ModelPoolLLM(bound)

    def __getattr__(self, name):
        return getattr(self.models[0], name)


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #

_pool_cache: ModelPoolLLM | None = None


def get_llm() -> ModelPoolLLM:
    """프로세스당 1회 모델 풀을 구성하고 반환한다."""
    global _pool_cache
    if _pool_cache is None:
        _pool_cache = ModelPoolLLM(_build_model_pool())
    return _pool_cache


def get_llm_without_rate_limit():
    """테스트용 — rate limit 없이 첫 번째 모델 반환."""
    pool = _build_model_pool()
    return pool[0] if pool else None


def get_cheap_llm():
    """skill/tool 선택용 빠르고 저렴한 LLM. Groq → Gemini flash-8b → 메인 풀 순서."""
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=os.getenv("GROQ_ROUTER_MODEL", "llama-3.1-8b-instant"),
            api_key=groq_key,
            temperature=0,
            max_tokens=256,
        )
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        return ChatGoogleGenerativeAI(
            model="gemini-1.5-flash-8b",
            google_api_key=gemini_key,
            convert_system_message_to_human=True,
            temperature=0,
        )
    return get_llm().models[0]
