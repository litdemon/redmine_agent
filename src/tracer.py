import time
from contextlib import asynccontextmanager
from src.logger import get_logger

_logger = get_logger("tracer")

_SENSITIVE_FRAGMENTS = ("key", "token", "secret", "password", "credential")


def _summarize_value(value):
    if isinstance(value, list):
        return {"type": "list", "count": len(value)}
    if isinstance(value, dict):
        return {"type": "dict", "keys": sorted(value.keys())}
    if isinstance(value, str):
        return {"type": "str", "length": len(value)}
    if value is None:
        return None
    return type(value).__name__


def summarize_state(state: dict | None) -> dict:
    """State를 로그 가능한 형태로 요약한다. 원문 메시지/인증 값은 기록하지 않는다."""
    if not isinstance(state, dict):
        return {}

    summary = {}
    for key, value in state.items():
        if any(fragment in key.lower() for fragment in _SENSITIVE_FRAGMENTS):
            summary[key] = "[redacted]"
        else:
            summary[key] = _summarize_value(value)
    return summary


@asynccontextmanager
async def trace_node(name: str):
    """노드 실행 시간을 측정하고 structured log를 남긴다."""
    t0 = time.monotonic()
    try:
        yield
    finally:
        ms = (time.monotonic() - t0) * 1000
        _logger.info("[trace] %-20s  elapsed=%.1fms", name, ms)


def log_node_input(name: str, state: dict | None) -> None:
    """노드 입력 state의 구조를 추적한다."""
    _logger.info("[trace:node_input]  %s  state=%s", name, summarize_state(state))


def log_node_output(name: str, output: dict | None) -> None:
    """노드 출력 patch의 구조를 추적한다."""
    _logger.info("[trace:node_output] %s  output=%s", name, summarize_state(output))


def log_tool_selection(intent: str, selected: list[str], method: str) -> None:
    """도구 선택 결과를 기록한다 ('왜 이 도구가 선택되었는가' 추적)."""
    _logger.info(
        "[trace:tool_selection]  intent=%-15s  method=%-8s  tools=%s",
        intent, method, selected,
    )


def log_tool_execution(tool_name: str, elapsed_ms: float, ok: bool) -> None:
    """개별 도구 실행 결과를 기록한다."""
    _logger.info(
        "[trace:tool_exec]  %-40s  status=%-5s  elapsed=%.1fms",
        tool_name, "ok" if ok else "error", elapsed_ms,
    )
