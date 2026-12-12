"""Đo latency mỗi lượt hội thoại (bài nâng cao C).

``LatencyObserver`` theo dõi frame trong pipeline Pipecat và ghi vào transcript JSONL một dòng
``{"role": "latency", "seconds": ..., "since_vad_stop": ...}`` cho mỗi lượt bot trả lời:

- ``seconds``: ``UserStoppedSpeakingFrame`` → ``BotStartedSpeakingFrame`` (lượt người dùng đã
  được chốt → bot phát tiếng đầu tiên). Gồm STT cuối, LLM, tool, TTS.
- ``since_vad_stop``: tính từ ``VADUserStoppedSpeakingFrame`` (VAD vừa báo im lặng), nên gồm
  cả thời gian turn analyzer chờ. Trước mốc này người dùng đã im lặng ``VAD_STOP_SECS``, nên
  latency người dùng cảm nhận ≈ ``since_vad_stop + VAD_STOP_SECS``.

``latency_values`` / ``summarize`` là logic thuần, dùng cho lệnh ``voice-agent latency``.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed

from .transcript import TranscriptLogger

LATENCY_ROLE = "latency"


class LatencyObserver(BaseObserver):
    def __init__(self, transcript: TranscriptLogger, clock: Callable[[], float] = time.monotonic):
        # Chỉ cần thời điểm frame xuất hiện lần đầu, không cần mỗi lần processor chuyển tiếp.
        super().__init__(observe_every_push=False)
        self._transcript = transcript
        self._clock = clock
        self._user_stopped_at: float | None = None
        self._vad_stopped_at: float | None = None

    async def on_push_frame(self, data: FramePushed) -> None:
        frame = data.frame
        if isinstance(frame, VADUserStoppedSpeakingFrame):
            self._vad_stopped_at = self._clock()
        elif isinstance(frame, UserStoppedSpeakingFrame):
            # Người dùng nói nhiều đoạn trước khi bot đáp: bot trả lời đoạn cuối, lấy mốc mới nhất.
            self._user_stopped_at = self._clock()
        elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_at is not None:
            now = self._clock()
            seconds = now - self._user_stopped_at
            since_vad = now - self._vad_stopped_at if self._vad_stopped_at is not None else None
            self._transcript.write(
                LATENCY_ROLE,
                f"{seconds:.2f}s",
                seconds=round(seconds, 3),
                since_vad_stop=round(since_vad, 3) if since_vad is not None else None,
            )
            # Câu chào hay bot nói tiếp mà không có lượt người dùng mới thì không tính.
            self._user_stopped_at = self._vad_stopped_at = None


def latency_values(records: Iterable[dict], field: str = "seconds") -> list[float]:
    return [
        float(r[field])
        for r in records
        if r.get("role") == LATENCY_ROLE and isinstance(r.get(field), int | float)
    ]


def percentile(values: list[float], pct: float) -> float:
    """Percentile kiểu nearest-rank: giá trị nhỏ nhất mà ≥ pct% số mẫu không vượt quá."""
    ordered = sorted(values)
    return ordered[max(1, math.ceil(pct / 100 * len(ordered))) - 1]


def summarize(values: list[float]) -> dict[str, float]:
    if not values:
        return {"n": 0}
    return {"n": len(values), "mean": sum(values) / len(values), "p90": percentile(values, 90)}
