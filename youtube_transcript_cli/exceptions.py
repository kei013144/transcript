"""この CLI で使う例外。"""


class TranscriptCliError(Exception):
    """すべての例外の基底クラス。"""


class InvalidYouTubeUrlError(TranscriptCliError):
    """YouTube の URL として解釈できない。"""


class VideoMetadataFetchError(TranscriptCliError):
    """動画情報を取得できない。"""


class AudioDownloadError(TranscriptCliError):
    """音声のダウンロードまたは変換に失敗した。"""


class TranscriptionError(TranscriptCliError):
    """文字起こしに失敗した。"""
