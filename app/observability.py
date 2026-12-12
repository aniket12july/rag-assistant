"""In-process request and stage metrics for RAG operations."""

import json
import logging
import threading
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from time import perf_counter
from uuid import uuid4

logger = logging.getLogger("rag_assistant")


class Observability:
    """Collect bounded, process-local metrics without storing prompts or document text."""

    def __init__(self, max_traces: int = 100) -> None:
        self._lock = threading.Lock()
        self._request_count = 0
        self._stages: dict[str, dict[str, float | int]] = {}
        self._traces: deque[dict[str, object]] = deque(maxlen=max_traces)

    @contextmanager
    def measure(self, timings: dict[str, float], stage: str) -> Iterator[None]:
        started = perf_counter()
        failed = False
        try:
            yield
        except Exception:
            failed = True
            raise
        finally:
            elapsed_ms = round((perf_counter() - started) * 1000, 3)
            timings[stage] = elapsed_ms
            with self._lock:
                stats = self._stages.setdefault(stage, {"count": 0, "errors": 0, "total_ms": 0.0})
                stats["count"] += 1
                stats["total_ms"] += elapsed_ms
                if failed:
                    stats["errors"] += 1

    def finish(
        self,
        request_id: str,
        timings: dict[str, float],
        source_refs: list[dict[str, int | float]],
        error: str | None = None,
        error_type: str | None = None,
    ) -> None:
        trace = {
            "request_id": request_id,
            "stage_ms": dict(timings),
            "total_ms": round(sum(timings.values()), 3),
            "source_count": len(source_refs),
            "sources": source_refs,
            "error_stage": error,
            "error_type": error_type,
        }
        with self._lock:
            self._request_count += 1
            self._traces.append(trace)
        logger.info("rag_request_trace %s", json.dumps(trace, separators=(",", ":")))

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            stages = {
                name: {
                    **values,
                    "average_ms": round(values["total_ms"] / values["count"], 3)
                    if values["count"]
                    else 0.0,
                    "total_ms": round(values["total_ms"], 3),
                }
                for name, values in self._stages.items()
            }
            return {
                "scope": "current_process",
                "request_count": self._request_count,
                "stages": stages,
                "recent_requests": list(self._traces),
            }


def new_request_id() -> str:
    return uuid4().hex
