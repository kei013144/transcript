"""Audio cache handling and YouTube audio download."""

from __future__ import annotations

import logging
from pathlib import Path
from shutil import which
from typing import Any

import yt_dlp

from .exceptions import AudioDownloadError
from .paths import VideoPaths

try:
    from tqdm import tqdm
except ModuleNotFoundError:  # pragma: no cover - optional dependency guard
    tqdm = None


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
        self._progress_warning_emitted = False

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
        progress_bar: Any | None = None

        if self.show_progress and tqdm is None and not self._progress_warning_emitted:
            self.logger.warning(
                "tqdm is not installed. Progress bars are disabled. Run `pip install -r requirements.txt`."
            )
            self._progress_warning_emitted = True

        def _progress_hook(status: dict[str, Any]) -> None:
            nonlocal progress_bar
            if not self.show_progress or tqdm is None:
                return

            state = status.get("status")
            if state == "downloading":
                downloaded = int(status.get("downloaded_bytes") or 0)
                total_raw = status.get("total_bytes") or status.get(
                    "total_bytes_estimate"
                )
                total = int(total_raw) if total_raw else None

                if progress_bar is None:
                    progress_bar = tqdm(
                        total=total,
                        desc="Downloading audio",
                        unit="B",
                        unit_scale=True,
                        dynamic_ncols=True,
                        leave=False,
                    )
                elif total and progress_bar.total != total:
                    progress_bar.total = total

                delta = downloaded - int(progress_bar.n)
                if delta > 0:
                    progress_bar.update(delta)

            if state == "finished" and progress_bar is not None:
                progress_bar.set_description("Processing audio")
                if progress_bar.total and progress_bar.n < progress_bar.total:
                    progress_bar.update(progress_bar.total - progress_bar.n)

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
            "progress_hooks": [_progress_hook],
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except Exception as exc:  # pragma: no cover - external dependency errors
            raise AudioDownloadError(
                "Audio download failed. Ensure yt-dlp and ffmpeg are installed."
            ) from exc
        finally:
            if progress_bar is not None:
                progress_bar.close()

        if target_path.exists():
            return target_path, True

        candidates = sorted(paths.audio_dir.glob("source.*"))
        if len(candidates) == 1 and candidates[0].suffix.lower() == ".m4a":
            candidates[0].replace(target_path)
            return target_path, True

        raise AudioDownloadError(
            f"Download completed but expected audio file was not found: {target_path}"
        )
