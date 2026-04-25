import os
import time
from typing import Optional, Any
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import google.genai.errors
from src.logger import get_logger

load_dotenv()

logger = get_logger("llm_factory")

# Rate limiting 설정
class RateLimiter:
    """간단한 rate limiter"""
    def __init__(self, requests_per_minute: int = 10):
        self.requests_per_minute = requests_per_minute
        self.last_request_time = 0
        self.min_interval = 60.0 / requests_per_minute  # 초 단위

    def wait_if_needed(self):
        """필요시 요청 사이에 대기"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time

        if time_since_last < self.min_interval:
            wait_time = self.min_interval - time_since_last
            time.sleep(wait_time)

        self.last_request_time = time.time()

# 글로벌 rate limiter 인스턴스
rate_limiter = RateLimiter(requests_per_minute=5)  # 분당 5개 요청 (보수적으로)

def is_rate_limit_error(exception):
    """Rate limit 관련 에러인지 확인"""
    if isinstance(exception, google.genai.errors.ClientError):
        return "RESOURCE_EXHAUSTED" in str(exception) or "429" in str(exception)
    return False

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=60),
    retry=retry_if_exception_type(google.genai.errors.ClientError),
    before_sleep=lambda retry_state: logger.warning(
        "Rate limit hit, retrying in %.1fs... (attempt %d/3)",
        retry_state.next_action.sleep,
        retry_state.attempt_number,
    )
)
def _call_with_retry(llm_instance, messages, **kwargs):
    """Rate limit 처리를 포함한 LLM 호출"""
    try:
        # Rate limiting 적용
        rate_limiter.wait_if_needed()

        # 실제 호출
        return llm_instance.invoke(messages, **kwargs)
    except google.genai.errors.ClientError as e:
        if is_rate_limit_error(e):
            logger.warning("Rate limit exceeded: %s", e)
            raise  # tenacity가 재시도 처리
        else:
            raise  # 다른 에러는 즉시 실패

class RateLimitedLLM:
    """Rate limiting이 적용된 LLM wrapper"""
    def __init__(self, llm_instance):
        self.llm = llm_instance

    def invoke(self, messages, **kwargs):
        return _call_with_retry(self.llm, messages, **kwargs)

    def __getattr__(self, name):
        """원본 LLM의 다른 메소드들도 접근 가능하도록"""
        return getattr(self.llm, name)

def get_fallback_model():
    """Rate limit 초과 시 사용할 fallback 모델"""
    # 현재 모델이 gemini-3-flash라면 gemini-1.5-flash로 전환
    current_model = os.getenv("LLM_MODEL", "").lower()
    if "gemini-3" in current_model or "gemini-2" in current_model:
        logger.info("Switching to fallback model: gemini-2.0-flash")
        return ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=os.getenv("GEMINI_API_KEY"),
            convert_system_message_to_human=True
        )
    return None

def get_llm():
    """향상된 LLM factory with rate limiting and fallback"""
    provider = os.getenv("LLM_PROVIDER", "").lower()
    model_name = os.getenv("LLM_MODEL", "")

    if provider == "google":
        try:
            llm = ChatGoogleGenerativeAI(
                model=model_name or "gemini-2.0-flash",
                google_api_key=os.getenv("GEMINI_API_KEY"),
                convert_system_message_to_human=True
            )
            # Rate limiting wrapper 적용
            return RateLimitedLLM(llm)
        except Exception as e:
            logger.error("Failed to initialize Google LLM: %s", e)
            # Fallback 시도
            fallback = get_fallback_model()
            if fallback:
                logger.info("Using fallback model due to initialization error")
                return RateLimitedLLM(fallback)
            raise

    elif provider == "anthropic":
        try:
            llm = ChatAnthropic(
                model=model_name or "claude-3-5-sonnet-20240620",
                anthropic_api_key=os.getenv("ANTHROPIC_API_KEY")
            )
            # Anthropic도 rate limiting 적용 (더 느슨하게)
            rate_limiter.requests_per_minute = 50  # 분당 50개
            return RateLimitedLLM(llm)
        except Exception as e:
            logger.error("Failed to initialize Anthropic LLM: %s", e)
            raise

    else:
        raise ValueError(f"Unsupported LLM provider: {provider}. Supported: google, anthropic")

def get_llm_without_rate_limit():
    """Rate limiting 없이 LLM 인스턴스 반환 (테스트용)"""
    provider = os.getenv("LLM_PROVIDER", "").lower()
    model_name = os.getenv("LLM_MODEL", "")

    if provider == "google":
        return ChatGoogleGenerativeAI(
            model=model_name or "gemini-1.5-flash",
            google_api_key=os.getenv("GEMINI_API_KEY"),
            convert_system_message_to_human=True
        )
    elif provider == "anthropic":
        return ChatAnthropic(
            model=model_name or "claude-3-5-sonnet-20240620",
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY")
        )
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")
