"""文字起こし結果の保存。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import Segment
from .paths import VideoPaths


class TranscriptStore:
    """文字起こし結果とメタデータをファイルに書き出す。"""

    def __init__(self, output_root: Path) -> None:
        self.output_root = output_root

    def paths(self, video_id: str) -> VideoPaths:
        return VideoPaths(self.output_root, video_id)

    def has_transcript_cache(self, video_id: str) -> bool:
        paths = self.paths(video_id)
        return paths.transcript.exists() and paths.segments.exists()

    def save_transcript(
        self,
        video_id: str,
        transcript_text: str,
        segments: list[Segment],
        metadata: dict[str, Any],
    ) -> None:
        paths = self.paths(video_id)
        paths.transcript_dir.mkdir(parents=True, exist_ok=True)
        paths.transcript.write_text(transcript_text.strip() + "\n", encoding="utf-8")
        _write_json(paths.segments, [segment.to_dict() for segment in segments])
        _write_json(paths.metadata, metadata)

    def save_metadata(self, video_id: str, metadata: dict[str, Any]) -> None:
        paths = self.paths(video_id)
        paths.transcript_dir.mkdir(parents=True, exist_ok=True)
        _write_json(paths.metadata, metadata)


def _write_json(path: Path, payload: Any) -> None:
    # 日本語などをエスケープせず、そのまま読める形で保存する
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
