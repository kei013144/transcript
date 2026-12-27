"""各処理で受け渡すデータ。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Segment:
    """開始・終了時刻（秒）付きのテキスト。"""

    start: float
    end: float
    text: str

    def to_dict(self) -> dict[str, Any]:
        return {"start": self.start, "end": self.end, "text": self.text}


@dataclass(slots=True)
class TranscriptResult:
    """バックエンドが返す文字起こし結果。"""

    text: str
    segments: list[Segment]
    language: str | None = None
    source: str = ""


@dataclass(slots=True)
class VideoMetadata:
    """yt-dlp で取得した動画情報。"""

    video_id: str
    original_url: str
    title: str | None
    duration: int | None
    uploader: str | None
    upload_date: str | None
    language: str | None
    # yt-dlp の取得結果。ダウンロード時に再利用する
    raw_info: dict[str, Any] | None = field(default=None, repr=False)
