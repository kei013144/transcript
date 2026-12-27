"""動画ごとの出力先パスをまとめて管理する。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class VideoPaths:
    """<output_root>/youtube/<video_id>/ 以下のファイル配置。"""

    output_root: Path
    video_id: str

    @property
    def audio_dir(self) -> Path:
        return self.output_root / "youtube" / self.video_id / "audio"

    @property
    def transcript_dir(self) -> Path:
        return self.output_root / "youtube" / self.video_id / "transcript"

    @property
    def audio(self) -> Path:
        return self.audio_dir / "source.m4a"

    @property
    def transcript(self) -> Path:
        return self.transcript_dir / "transcript.txt"

    @property
    def segments(self) -> Path:
        return self.transcript_dir / "segments.json"

    @property
    def metadata(self) -> Path:
        return self.transcript_dir / "metadata.json"

    def is_complete(self) -> bool:
        """音声と文字起こし結果がすべて揃っているか。"""
        files = (self.audio, self.transcript, self.segments, self.metadata)
        return all(path.exists() for path in files)
