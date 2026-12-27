"""文字起こしの共通インターフェースと各バックエンドの実装。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from .exceptions import TranscriptionError
from .models import Segment, TranscriptResult
from .progress import ProgressBar


class Transcriber(ABC):
    """文字起こしバックエンドの共通インターフェース。"""

    @abstractmethod
    def transcribe(
        self, audio_path: Path, language: str | None = None
    ) -> TranscriptResult:
        """音声ファイルを時刻付きのテキストに変換する。"""


class OpenAITranscriber(Transcriber):
    """OpenAI API による文字起こし。"""

    def __init__(self, model: str = "whisper-1", client: Any | None = None) -> None:
        self.model = model
        self.client = client

    def transcribe(
        self, audio_path: Path, language: str | None = None
    ) -> TranscriptResult:
        _require_audio(audio_path)
        client = self._get_client()

        request: dict[str, Any] = {
            "model": self.model,
            "response_format": "verbose_json",
            "timestamp_granularities": ["segment"],
        }
        # API が受け付けるのは2文字の言語コード。それ以外は自動判定に任せる
        language = _base_language(language)
        if language and len(language) == 2:
            request["language"] = language

        try:
            with audio_path.open("rb") as audio_file:
                response = client.audio.transcriptions.create(
                    file=audio_file, **request
                )
        except Exception as exc:
            raise TranscriptionError("OpenAI transcription request failed") from exc

        text = (response.text or "").strip()
        segments = [
            Segment(start=float(raw.start), end=float(raw.end), text=raw.text.strip())
            for raw in response.segments or []
            if raw.text.strip()
        ]
        if not segments and text:
            # 時刻が返らなかった場合も、全文は1セグメントとして残す
            segments = [Segment(start=0.0, end=0.0, text=text)]

        return _build_result(
            segments, response.language or language, f"openai:{self.model}", text
        )

    def _get_client(self) -> Any:
        if self.client is None:
            try:
                from openai import OpenAI
            except ModuleNotFoundError as exc:
                raise TranscriptionError(
                    "openai package is not installed. Install with `pip install openai`."
                ) from exc
            try:
                self.client = OpenAI()
            except Exception as exc:
                raise TranscriptionError(
                    "Failed to initialize OpenAI client. Set OPENAI_API_KEY or choose local transcriber."
                ) from exc
        return self.client


class FasterWhisperTranscriber(Transcriber):
    """faster-whisper によるローカルの文字起こし。"""

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        show_progress: bool = True,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.show_progress = show_progress
        self._model: Any | None = None

    def transcribe(
        self, audio_path: Path, language: str | None = None
    ) -> TranscriptResult:
        _require_audio(audio_path)
        model = self._get_model()

        language = _base_language(language)
        if language not in model.supported_languages:
            # 未対応のコードを渡すとエラーになるため、自動判定に任せる
            language = None

        segments: list[Segment] = []
        try:
            # raw_segments はジェネレーターで、読み進めた分だけ文字起こしが進む
            raw_segments, info = model.transcribe(
                str(audio_path), language=language, vad_filter=True
            )
            with ProgressBar(
                "Transcribing",
                "s",
                total=info.duration or None,
                enabled=self.show_progress,
            ) as progress:
                for raw in raw_segments:
                    progress.advance_to(raw.end)
                    text = raw.text.strip()
                    if text:
                        segments.append(
                            Segment(start=float(raw.start), end=float(raw.end), text=text)
                        )
                progress.complete()
        except Exception as exc:
            raise TranscriptionError("faster-whisper transcription failed") from exc

        return _build_result(
            segments, info.language or language, f"faster-whisper:{self.model_size}"
        )

    def _get_model(self) -> Any:
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ModuleNotFoundError as exc:
                raise TranscriptionError(
                    "faster-whisper is not installed. Install with `pip install faster-whisper`."
                ) from exc
            try:
                self._model = WhisperModel(
                    self.model_size, device=self.device, compute_type=self.compute_type
                )
            except Exception as exc:
                raise TranscriptionError(
                    "Failed to initialize faster-whisper model."
                ) from exc
        return self._model


def _require_audio(audio_path: Path) -> None:
    if not audio_path.exists():
        raise TranscriptionError(f"Audio file does not exist: {audio_path}")


def _base_language(language: str | None) -> str | None:
    """YouTube の "en-US" のような表記から、言語部分の "en" だけを取り出す。"""
    return language.split("-")[0].lower() if language else None


def _build_result(
    segments: list[Segment], language: str | None, source: str, text: str = ""
) -> TranscriptResult:
    text = text or " ".join(segment.text for segment in segments)
    if not text:
        raise TranscriptionError("Transcription returned empty text")
    return TranscriptResult(
        text=text, segments=segments, language=language, source=source
    )
