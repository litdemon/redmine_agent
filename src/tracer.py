import time
from contextlib import asynccontextmanager
from src.logger import get_logger

_logger = get_logger("tracer")


@asynccontextmanager
async def trace_node(name: str):
    """노드 실행 시간을 측정하고 structured log를 남긴다."""
    t0 = time.monotonic()
    try:
        yield
    finally:
        ms = (time.monotonic() - t0) * 1000
        _logger.info("[trace] %-20s  elapsed=%.1fms", name, ms)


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
