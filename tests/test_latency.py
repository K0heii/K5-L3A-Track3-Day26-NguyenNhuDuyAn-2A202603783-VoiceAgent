"""Bài nâng cao C: observer đo latency + lệnh voice-agent latency (offline, không cần mic)."""

from __future__ import annotations

import asyncio
import json

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import FramePushed
from pipecat.processors.frame_processor import FrameDirection

from voice_agent.cli import main
from voice_agent.latency import LatencyObserver, latency_values, percentile, summarize
from voice_agent.transcript import TranscriptLogger, read_transcript


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def push(observer: LatencyObserver, frame) -> None:
    data = FramePushed(
        source=None, destination=None, frame=frame, direction=FrameDirection.DOWNSTREAM, timestamp=0
    )
    asyncio.run(observer.on_push_frame(data))


@pytest.fixture
def setup(tmp_path):
    clock = FakeClock()
    transcript = TranscriptLogger("test", log_dir=tmp_path)
    return clock, transcript, LatencyObserver(transcript, clock=clock)


def test_observer_records_one_row_per_bot_reply(setup):
    clock, transcript, obs = setup
    push(obs, BotStartedSpeakingFrame())  # câu chào: chưa có lượt người dùng → bỏ qua
    clock.now = 10.0
    push(obs, VADUserStoppedSpeakingFrame())
    clock.now = 10.4
    push(obs, UserStoppedSpeakingFrame())
    clock.now = 11.9
    push(obs, BotStartedSpeakingFrame())
    push(obs, BotStartedSpeakingFrame())  # frame broadcast lần 2 → không ghi trùng

    rows = read_transcript(transcript.path)
    assert len(rows) == 1
    assert rows[0]["role"] == "latency"
    assert rows[0]["seconds"] == pytest.approx(1.5)
    assert rows[0]["since_vad_stop"] == pytest.approx(1.9)


def test_observer_uses_latest_user_stop_and_handles_missing_vad(setup):
    clock, transcript, obs = setup
    clock.now = 1.0
    push(obs, UserStoppedSpeakingFrame())
    clock.now = 3.0
    push(obs, UserStoppedSpeakingFrame())  # người dùng nói thêm một đoạn
    clock.now = 4.0
    push(obs, BotStartedSpeakingFrame())

    (row,) = read_transcript(transcript.path)
    assert row["seconds"] == pytest.approx(1.0)
    assert row["since_vad_stop"] is None


def test_summary_mean_and_p90():
    assert percentile([5, 1, 3, 2, 4], 90) == 5
    assert percentile([1.0], 90) == 1.0
    s = summarize([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    assert s["n"] == 10 and s["mean"] == pytest.approx(5.5) and s["p90"] == 9.0
    assert summarize([]) == {"n": 0}


def test_latency_values_ignores_other_roles_and_nulls():
    records = [
        {"role": "user", "text": "hi"},
        {"role": "latency", "seconds": 1.2, "since_vad_stop": None},
        {"role": "latency", "seconds": 2.0, "since_vad_stop": 2.5},
    ]
    assert latency_values(records) == [1.2, 2.0]
    assert latency_values(records, "since_vad_stop") == [2.5]


def test_cli_latency_reports_files_and_total(tmp_path, capsys):
    for name, values in {"a": [1.0, 3.0], "b": [2.0]}.items():
        lines = [json.dumps({"role": "user", "text": "câu hỏi"})]
        lines += [json.dumps({"role": "latency", "text": "x", "seconds": v}) for v in values]
        (tmp_path / f"transcript-{name}.jsonl").write_text("\n".join(lines), encoding="utf-8")

    assert main(["latency", str(tmp_path / "transcript-*.jsonl")]) == 0
    out = capsys.readouterr().out
    assert "transcript-a.jsonl  n=2  mean=2.00s  p90=3.00s" in out
    assert "TỔNG  n=3  mean=2.00s  p90=3.00s" in out


def test_cli_latency_fails_without_files_or_rows(tmp_path, capsys):
    assert main(["latency", str(tmp_path / "none-*.jsonl")]) == 1
    (tmp_path / "transcript-x.jsonl").write_text('{"role": "user", "text": "a"}', encoding="utf-8")
    assert main(["latency", str(tmp_path / "transcript-x.jsonl")]) == 1
    assert "chưa có dòng latency" in capsys.readouterr().out
