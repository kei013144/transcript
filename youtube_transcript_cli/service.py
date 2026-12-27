"""URL から文字起こしファイルを作るまでの流れ。"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from .audio_cache_manager import AudioCacheManager
from .models import TranscriptResult, VideoMetadata
from .paths import VideoPaths
from .transcriber import Transcriber
from .transcript_store import TranscriptStore
from .youtube_resolver import YouTubeResolver


class TranscriptService:
    """動画情報の取得、音声の用意、文字起こし、保存を順に行う。"""

    def __init__(
        self,
        resolver: YouTubeResolver,
        audio_cache: AudioCacheManager,
        transcript_store: TranscriptStore,
        transcriber_factory: Callable[[], Transcriber],
        logger: logging.Logger | None = None,
    ) -> None:
        self.resolver = resolver
        self.audio_cache = audio_cache
        self.transcript_store = transcript_store
        # モデルの読み込みは重いので、必要になるまで生成しない
        self._transcriber_factory = transcriber_factory
        self.logger = logger or logging.getLogger(__name__)

    def run(
        self,
        url: str,
        force_download: bool = False,
        force_transcribe: bool = False,
        prefer_captions: bool = False,
    ) -> dict[str, str]:
        if not force_download and not force_transcribe:
            # すべて揃っていれば、YouTube に問い合わせずに終える
            cached = self.transcript_store.paths(self.resolver.extract_video_id(url))
            if cached.is_complete():
                self.logger.info("All files are cached: %s", cached.transcript_dir)
                return _build_output(cached)

        video = self.resolver.fetch_metadata(url)
        paths = self.transcript_store.paths(video.video_id)

        _, downloaded = self.audio_cache.get_or_download_audio(
            url=url,
            video_id=video.video_id,
            force_download=force_download,
            info=video.raw_info,
        )

        if not force_transcribe and self.transcript_store.has_transcript_cache(
            video.video_id
        ):
            self.logger.info("Transcript cache hit: %s", paths.transcript)
            if not paths.metadata.exists():
                self.transcript_store.save_metadata(
                    video.video_id,
                    _build_metadata(video, paths, audio_cached=not downloaded),
                )
            return _build_output(paths)

        if prefer_captions:
            self.logger.info(
                "--prefer-captions is enabled, but caption-based transcript is not implemented yet. Falling back to speech-to-text."
            )
        result = self._transcriber_factory().transcribe(
            audio_path=paths.audio, language=video.language
        )
        self.transcript_store.save_transcript(
            video_id=video.video_id,
            transcript_text=_build_full_text(result),
            segments=result.segments,
            metadata=_build_metadata(
                video, paths, audio_cached=not downloaded, result=result
            ),
        )
        return _build_output(paths)


def _build_output(paths: VideoPaths) -> dict[str, str]:
    return {
        "video_id": paths.video_id,
        "audio_path": str(paths.audio.resolve()),
        "transcript_path": str(paths.transcript.resolve()),
        "segments_path": str(paths.segments.resolve()),
        "metadata_path": str(paths.metadata.resolve()),
    }


def _build_metadata(
    video: VideoMetadata,
    paths: VideoPaths,
    audio_cached: bool,
    result: TranscriptResult | None = None,
) -> dict[str, Any]:
    """metadata.json の内容を作る。result がなければキャッシュ利用として記録する。"""
    return {
        "video_id": video.video_id,
        "original_url": video.original_url,
        "title": video.title,
        "duration": video.duration,
        "uploader": video.uploader,
        "upload_date": video.upload_date,
        "language": (result.language if result else None) or video.language,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "audio_path": str(paths.audio.resolve()),
        "transcript_path": str(paths.transcript.resolve()),
        "segments_path": str(paths.segments.resolve()),
        "source": result.source if result else "cache",
        "cache": {
            "audio_cached": audio_cached,
            "transcript_cached": result is None,
        },
    }


def _build_full_text(result: TranscriptResult) -> str:
    # 1セグメント1行にする。セグメントがなければ全文をそのまま使う
    lines = "\n".join(segment.text.strip() for segment in result.segments).strip()
    return lines or result.text.strip()
