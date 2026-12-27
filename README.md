# YouTube Raw Transcript CLI

A command-line tool that takes a single YouTube URL and generates raw transcript data, ready to pass to an LLM such as Claude or GPT.

It only produces the transcript; it does not summarize or answer questions. Transcription runs locally with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) by default (no API key needed), or through the OpenAI API.

## Requirements

- Python 3.11+
- [`ffmpeg`](https://ffmpeg.org/) available in your `PATH`
- An OpenAI API key, only if you use the `openai` backend

## Installation

```bash
git clone https://github.com/kei013144/transcript.git
cd transcript
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

Transcribe a video locally:

```bash
python main.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

When it finishes, the tool prints the video ID and the paths of the audio file and the generated files.

### Using the OpenAI backend

Set your API key, then select the backend:

```bash
export OPENAI_API_KEY="YOUR_KEY"  # Windows PowerShell: $env:OPENAI_API_KEY="YOUR_KEY"
python main.py "https://www.youtube.com/watch?v=VIDEO_ID" --transcriber openai
```

### More examples

```bash
# Reuse an existing transcript instead of transcribing again
python main.py "https://www.youtube.com/watch?v=VIDEO_ID" --no-force-transcribe

# Download the audio again
python main.py "https://www.youtube.com/watch?v=VIDEO_ID" --force-download

# Change the output directory
python main.py "https://www.youtube.com/watch?v=VIDEO_ID" --output-root ./my-data
```

### Options

| Option | Default | Description |
| --- | --- | --- |
| `--transcriber` | `faster-whisper` | Transcription backend: `faster-whisper` or `openai` |
| `--whisper-model` | `small` | faster-whisper model size |
| `--whisper-device` | `cpu` | faster-whisper device |
| `--whisper-compute-type` | `int8` | faster-whisper compute type |
| `--openai-model` | `whisper-1` | OpenAI transcription model |
| `--output-root` | `data` | Root output directory |
| `--force-download` | off | Download the audio again even if it is cached |
| `--force-transcribe` / `--no-force-transcribe` | on | Transcribe again even if a transcript is cached |
| `--progress` / `--no-progress` | on | Show progress bars for download and transcription |
| `--log-level` | `INFO` | `DEBUG`, `INFO`, `WARNING`, or `ERROR` |
| `--prefer-captions` | off | Reserved for a future caption-first mode; currently falls back to speech-to-text |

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

| File | Contents |
| --- | --- |
| `source.m4a` | Downloaded audio |
| `transcript.txt` | Full transcript text |
| `segments.json` | List of segments with `start`, `end` (seconds), and `text` |
| `metadata.json` | Video details (title, uploader, duration, etc.) and processing details |

## Caching

Files are cached by `video_id`, so different URLs for the same video share one cache.

- **Audio:** reused if `source.m4a` exists. Use `--force-download` to download it again.
- **Transcript:** regenerated on every run by default. Use `--no-force-transcribe` to reuse an existing `transcript.txt` and `segments.json`.

## Project Structure

| Module | Responsibility |
| --- | --- |
| `main.py` | CLI entry point |
| `youtube_transcript_cli/service.py` | `TranscriptService`: runs the whole pipeline |
| `youtube_transcript_cli/youtube_resolver.py` | `YouTubeResolver`: parses URLs and fetches video metadata |
| `youtube_transcript_cli/audio_cache_manager.py` | `AudioCacheManager`: downloads and caches audio |
| `youtube_transcript_cli/transcriber.py` | `Transcriber` interface, with `FasterWhisperTranscriber` and `OpenAITranscriber` |
| `youtube_transcript_cli/transcript_store.py` | `TranscriptStore`: saves the output files |
| `youtube_transcript_cli/models.py` | Shared data models |
| `youtube_transcript_cli/exceptions.py` | Custom exceptions |

To add another transcription backend, implement the `Transcriber` interface and register it in `main.py`.
