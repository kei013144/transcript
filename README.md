# YouTube Raw Transcript CLI

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![faster-whisper](https://img.shields.io/badge/faster--whisper-1.1.0%2B-orange)
![OpenAI API](https://img.shields.io/badge/OpenAI%20API-optional-black)
![yt-dlp](https://img.shields.io/badge/yt--dlp-2025.1.15%2B-red)
![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?logo=ffmpeg&logoColor=white)

A command-line tool that turns a YouTube URL into raw transcript data, ready to pass to an LLM such as Claude or GPT.
It only produces the transcript. Summaries and Q&A are left to the next step.

```bash
python main.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

- Runs locally with faster-whisper by default, with no API key
- Switches to the OpenAI API with a single option
- Saves plain text, timestamped segments and video metadata as separate files
- Accepts `watch`, `youtu.be`, `shorts`, `embed` and `live` URLs
- Caches audio by video ID, so different URLs for the same video share one download
- Fetches the video information once and reuses it for the download
- Uses the language reported by YouTube when there is one, and detects it otherwise
- Skips silence with voice activity detection when running locally
- Shows progress bars for the download and the local transcription
- Keeps backends behind one interface, so another engine can be added

## Table of Contents

- [Requirements](#requirements)
- [Getting Started](#getting-started)
- [Usage](#usage)
- [Options](#options)
- [Output](#output)
- [How It Works](#how-it-works)
- [URL Parsing](#url-parsing)
- [Audio Download and Cache](#audio-download-and-cache)
- [Local Transcription](#local-transcription)
- [OpenAI Transcription](#openai-transcription)
- [Adding a Backend](#adding-a-backend)
- [Troubleshooting](#troubleshooting)
- [Folder Structure](#folder-structure)

## Requirements

| Item | Details |
| --- | --- |
| Python | 3.11 or later |
| FFmpeg | `ffmpeg` available in `PATH`, used to extract the audio |
| OpenAI API key | Only for `--transcriber openai` |

Python packages are listed in [`requirements.txt`](requirements.txt).

| Package | Version | Purpose |
| --- | --- | --- |
| `yt-dlp` | 2025.1.15 or later | Video metadata and audio download |
| `faster-whisper` | 1.1.0 or later | Local transcription |
| `openai` | 1.40.0 or later | Transcription through the OpenAI API |
| `tqdm` | 4.66.0 or later | Progress bars |

## Getting Started

1. Clone the repository and create a virtual environment.

```bash
git clone https://github.com/kei013144/transcript.git
cd transcript
python -m venv .venv
```

2. Activate it.

```bash
source .venv/bin/activate    # macOS / Linux
.venv\Scripts\activate       # Windows
```

3. Install the packages and run the tool.

```bash
pip install -r requirements.txt
python main.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

The first local run also downloads the Whisper model, so it takes longer than later runs.

When it finishes, the video ID and the absolute path of each file are printed to standard output.

```text
video_id=VIDEO_ID
audio_path=/path/to/transcript/data/youtube/VIDEO_ID/audio/source.m4a
transcript_path=/path/to/transcript/data/youtube/VIDEO_ID/transcript/transcript.txt
segments_path=/path/to/transcript/data/youtube/VIDEO_ID/transcript/segments.json
metadata_path=/path/to/transcript/data/youtube/VIDEO_ID/transcript/metadata.json
```

Logs and progress bars go to standard error, so the output is easy to read from a script. The exit code is `0` on success and `1` on failure.

## Usage

**Use a larger local model**

```bash
python main.py "https://youtu.be/VIDEO_ID" --whisper-model medium
```

**Run on an NVIDIA GPU**

```bash
python main.py "https://youtu.be/VIDEO_ID" --whisper-device cuda --whisper-compute-type float16
```

**Use the OpenAI API**

```bash
export OPENAI_API_KEY="YOUR_KEY"     # macOS / Linux
$env:OPENAI_API_KEY="YOUR_KEY"       # Windows PowerShell
python main.py "https://youtu.be/VIDEO_ID" --transcriber openai
```

**Reuse an existing transcript**

```bash
python main.py "https://youtu.be/VIDEO_ID" --no-force-transcribe
```

**Start over from the download**

```bash
python main.py "https://youtu.be/VIDEO_ID" --force-download
```

## Options

| Option | Default | Description |
| --- | --- | --- |
| `--transcriber` | `faster-whisper` | Backend, `faster-whisper` or `openai` |
| `--whisper-model` | `small` | Model size for faster-whisper |
| `--whisper-device` | `cpu` | Device for faster-whisper |
| `--whisper-compute-type` | `int8` | Numeric precision for faster-whisper |
| `--openai-model` | `whisper-1` | Model for the OpenAI API |
| `--output-root` | `data` | Folder where the results are saved |
| `--force-download` | Off | Downloads the audio again even when it is cached |
| `--force-transcribe` / `--no-force-transcribe` | On | Transcribes again even when a transcript exists |
| `--progress` / `--no-progress` | On | Shows progress bars |
| `--log-level` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `--prefer-captions` | Off | Reserved for a caption-first mode. For now it falls back to speech-to-text |

## Output

```text
data/
  youtube/
    <video_id>/
      audio/
        source.m4a
      transcript/
        transcript.txt
        segments.json
        metadata.json
```

The values below are examples that show the format.

**`transcript.txt`**: the full text, with one segment per line.

```text
Hello and welcome.
Today we will look at compute shaders.
```

**`segments.json`**: the same text with start and end times in seconds.

```json
[
  {
    "start": 0.0,
    "end": 2.4,
    "text": "Hello and welcome."
  },
  {
    "start": 2.4,
    "end": 5.8,
    "text": "Today we will look at compute shaders."
  }
]
```

**`metadata.json`**: where the transcript came from and how it was made.

| Key | Content |
| --- | --- |
| `video_id`, `original_url` | Video ID and the URL that was passed in |
| `title`, `uploader` | Title and channel name |
| `duration` | Length in seconds |
| `upload_date` | Upload date as `YYYY-MM-DD` |
| `language` | Language returned by the backend, or the one reported by YouTube |
| `created_at` | Processing time in UTC |
| `audio_path`, `transcript_path`, `segments_path` | Absolute path of each file |
| `source` | Backend and model, such as `faster-whisper:small` |
| `cache` | Whether the audio and the transcript came from the cache |

All files are UTF-8, and non-ASCII text such as Japanese is written as is.

## How It Works

```mermaid
flowchart LR
    A[YouTube URL] --> B[YouTubeResolver]
    B --> C[AudioCacheManager]
    C --> D{Transcriber}
    D --> E[faster-whisper]
    D --> F[OpenAI API]
    E --> G[TranscriptStore]
    F --> G
```

1. `YouTubeResolver`: extracts the video ID and fetches the metadata
2. `AudioCacheManager`: returns the cached audio, or downloads it
3. `Transcriber`: turns the audio into timestamped segments
4. `TranscriptStore`: writes the three result files

`TranscriptService` runs these steps in order. The transcriber is created only when it is needed, so reusing a transcript never loads the Whisper model.

- Python: [`main.py`](main.py), [`service.py`](youtube_transcript_cli/service.py), [`transcript_store.py`](youtube_transcript_cli/transcript_store.py), [`paths.py`](youtube_transcript_cli/paths.py), [`models.py`](youtube_transcript_cli/models.py)

## URL Parsing

The video ID is read from the URL and must be 11 characters long. URLs outside YouTube are rejected before any network access.

| Format | Example |
| --- | --- |
| Watch page | `https://www.youtube.com/watch?v=VIDEO_ID` |
| Short link | `https://youtu.be/VIDEO_ID` |
| Shorts | `https://www.youtube.com/shorts/VIDEO_ID` |
| Live | `https://www.youtube.com/live/VIDEO_ID` |
| Embed | `https://www.youtube-nocookie.com/embed/VIDEO_ID` |

When a watch URL also contains a playlist, only that one video is processed.

- Python: [`youtube_resolver.py`](youtube_transcript_cli/youtube_resolver.py)

## Audio Download and Cache

yt-dlp downloads the best available audio, and FFmpeg extracts it as `source.m4a`. The video information fetched in the first step is passed to the download, so YouTube is not queried twice. If that information no longer works, it is fetched again.

```python
ydl.process_ie_result(
    ydl.sanitize_info(info, remove_private_keys=True), download=True
)
```

The audio and the transcript are cached separately.

| Command | Audio | Transcript |
| --- | --- | --- |
| Default | Reused | Created again |
| `--no-force-transcribe` | Reused | Reused |
| `--force-download` | Downloaded again | Created again |
| `--force-download --no-force-transcribe` | Downloaded again | Reused |

A transcript is reused only when both `transcript.txt` and `segments.json` exist. With `--no-force-transcribe`, the tool finishes without any network access when the audio and all three result files exist. The cache does not record which backend or model was requested, so keep the default when you compare models.

- Python: [`audio_cache_manager.py`](youtube_transcript_cli/audio_cache_manager.py)

## Local Transcription

faster-whisper runs on the CPU with `int8` precision by default. Voice activity detection removes silent parts before transcription.

```python
raw_segments, info = model.transcribe(
    str(audio_path), language=language, vad_filter=True
)
```

YouTube sometimes reports a regional language code such as `en-US`. Only the language part is passed to the model, and unsupported languages are left to automatic detection.

Segments arrive one at a time, and the progress bar advances to the end time of each one.

- Python: [`transcriber.py`](youtube_transcript_cli/transcriber.py) (`FasterWhisperTranscriber`)

## OpenAI Transcription

The audio is sent to the OpenAI API, which returns the text with segment times.

```python
request: dict[str, Any] = {
    "model": self.model,
    "response_format": "verbose_json",
    "timestamp_granularities": ["segment"],
}
```

The model passed to `--openai-model` must support `verbose_json`. The audio is sent as a single file, so the upload size limit of the API applies to long videos. API usage is billed to your OpenAI account.

- Python: [`transcriber.py`](youtube_transcript_cli/transcriber.py) (`OpenAITranscriber`)

## Adding a Backend

A backend is a class that implements one method of `Transcriber`.

```python
class MyTranscriber(Transcriber):
    def transcribe(
        self, audio_path: Path, language: str | None = None
    ) -> TranscriptResult:
        ...
        return TranscriptResult(
            text=text, segments=segments, language=language, source="my-backend"
        )
```

Add its name to the choices of `--transcriber` in [`main.py`](main.py) and create it in `build_service`. The download, cache and output code stay the same.

## Troubleshooting

| Message | Solution |
| --- | --- |
| `Missing dependency: ...` | Activate the virtual environment and run `pip install -r requirements.txt` |
| `ffmpeg not found in PATH` | Install FFmpeg and open a new terminal |
| `Failed to fetch video metadata` | Check that the video is public, then update with `pip install -U yt-dlp` |
| `Audio download failed` | Update yt-dlp and check that FFmpeg works |
| `Failed to initialize OpenAI client` | Set `OPENAI_API_KEY`, or use the local backend |
| `Failed to initialize faster-whisper model` | Check the model name, device and compute type |
| `Transcription returned empty text` | No speech was found. Check that the video contains speech |

## Folder Structure

| Path | Content |
| --- | --- |
| [`main.py`](main.py) | Command-line options and entry point |
| [`requirements.txt`](requirements.txt) | Python packages |
| [`youtube_transcript_cli/service.py`](youtube_transcript_cli/service.py) | Runs the whole process |
| [`youtube_transcript_cli/youtube_resolver.py`](youtube_transcript_cli/youtube_resolver.py) | URL parsing and video metadata |
| [`youtube_transcript_cli/audio_cache_manager.py`](youtube_transcript_cli/audio_cache_manager.py) | Audio download and cache |
| [`youtube_transcript_cli/transcriber.py`](youtube_transcript_cli/transcriber.py) | Transcription backends |
| [`youtube_transcript_cli/transcript_store.py`](youtube_transcript_cli/transcript_store.py) | Saves the results |
| [`youtube_transcript_cli/paths.py`](youtube_transcript_cli/paths.py) | Output file locations |
| [`youtube_transcript_cli/progress.py`](youtube_transcript_cli/progress.py) | Progress bar |
| [`youtube_transcript_cli/models.py`](youtube_transcript_cli/models.py) | Shared data classes |
| [`youtube_transcript_cli/exceptions.py`](youtube_transcript_cli/exceptions.py) | Error types |
| `data/` | Results, created on the first run and ignored by Git |

Code comments are written in Japanese.
