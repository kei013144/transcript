"""Audio cache handling and YouTube audio download."""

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
    """Manage cached audio files keyed by YouTube video_id."""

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
        """
        Return cached audio when available.

        Returns:
            tuple[path, downloaded_now]
        """
        paths = VideoPaths(self.output_root, video_id)
        paths.audio_dir.mkdir(parents=True, exist_ok=True)
        target_path = paths.audio

        if target_path.exists() and not force_download:
            self.logger.info("Audio cache hit: %s", target_path)
            return target_path, False

        if force_download and target_path.exists():
            target_path.unlink(missing_ok=True)

        self.logger.info("Downloading audio with yt-dlp for video_id=%s", video_id)
        if which("ffmpeg") is None:
            raise AudioDownloadError(
                "ffmpeg not found in PATH. Install ffmpeg before downloading audio."
            )

        outtmpl = str(paths.audio_dir / "source.%(ext)s")

        def on_progress(status: dict[str, Any]) -> None:
            if status.get("status") == "downloading":
                total = status.get("total_bytes") or status.get("total_bytes_estimate")
                progress.advance_to(status.get("downloaded_bytes") or 0, total)
            elif status.get("status") == "finished":
                # このあと ffmpeg による音声の抽出が続く
                progress.complete("Processing audio")

        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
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

        try:
            with (
                ProgressBar(
                    "Downloading audio", "B", unit_scale=True, enabled=self.show_progress
                ) as progress,
                yt_dlp.YoutubeDL(ydl_opts) as ydl,
            ):
                ydl.download([url])
        except Exception as exc:  # pragma: no cover - external dependency errors
            raise AudioDownloadError(
                "Audio download failed. Ensure yt-dlp and ffmpeg are installed."
            ) from exc

        if target_path.exists():
            return target_path, True

        candidates = sorted(paths.audio_dir.glob("source.*"))
        if len(candidates) == 1 and candidates[0].suffix.lower() == ".m4a":
            candidates[0].replace(target_path)
            return target_path, True

        raise AudioDownloadError(
            f"Download completed but expected audio file was not found: {target_path}"
        )
