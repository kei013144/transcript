"""音声のダウンロードとキャッシュ管理。"""

from __future__ import annotations

import logging
from pathlib import Path
from shutil import which
from typing import Any

import yt_dlp

from .exceptions import AudioDownloadError
from .paths import VideoPaths
from .progress import ProgressBar


class AudioCacheManager:
    """video_id ごとに音声をキャッシュする。"""

    def __init__(
        self,
        output_root: Path,
        logger: logging.Logger | None = None,
        show_progress: bool = True,
    ) -> None:
        self.output_root = output_root
        self.logger = logger or logging.getLogger(__name__)
        self.show_progress = show_progress

    def get_or_download_audio(
        self, url: str, video_id: str, force_download: bool = False
    ) -> tuple[Path, bool]:
        """音声のパスと、今回ダウンロードしたかどうかを返す。"""
        paths = VideoPaths(self.output_root, video_id)

        if paths.audio.exists() and not force_download:
            self.logger.info("Audio cache hit: %s", paths.audio)
            return paths.audio, False

        # 既存の音声を消す前に、変換に必要な ffmpeg があることを確かめる
        if which("ffmpeg") is None:
            raise AudioDownloadError(
                "ffmpeg not found in PATH. Install ffmpeg before downloading audio."
            )

        self.logger.info("Downloading audio with yt-dlp for video_id=%s", video_id)
        paths.audio_dir.mkdir(parents=True, exist_ok=True)
        # 同名のファイルが残っていると、yt-dlp はダウンロードを省略してしまう
        paths.audio.unlink(missing_ok=True)

        try:
            self._download(url, paths.audio_dir)
        except Exception as exc:
            raise AudioDownloadError(
                "Audio download failed. Ensure yt-dlp and ffmpeg are installed."
            ) from exc

        if not paths.audio.exists():
            raise AudioDownloadError(
                f"Download completed but expected audio file was not found: {paths.audio}"
            )
        return paths.audio, True

    def _download(self, url: str, audio_dir: Path) -> None:
        def on_progress(status: dict[str, Any]) -> None:
            if status.get("status") == "downloading":
                total = status.get("total_bytes") or status.get("total_bytes_estimate")
                progress.advance_to(status.get("downloaded_bytes") or 0, total)
            elif status.get("status") == "finished":
                # このあと ffmpeg による音声の抽出が続く
                progress.complete("Processing audio")

        options = {
            "format": "bestaudio/best",
            "outtmpl": str(audio_dir / "source.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "m4a",
                    "preferredquality": "192",
                }
            ],
            "progress_hooks": [on_progress],
        }

        with (
            ProgressBar(
                "Downloading audio", "B", unit_scale=True, enabled=self.show_progress
            ) as progress,
            yt_dlp.YoutubeDL(options) as ydl,
        ):
            ydl.download([url])
