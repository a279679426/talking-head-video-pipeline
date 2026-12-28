#!/usr/bin/env python3
"""Create cached caption and word-timeline artifacts with local whisper.cpp."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path


SPECIAL_TOKEN = re.compile(r"^\[_.*\]$")
SENTENCE_END = set("。！？!?；;")
SOFT_END = set("，,、：:")
DTW_PRESETS = {
    "large-v3": "large.v3",
    "large-v3-turbo": "large.v3.turbo",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Source audio or video")
    parser.add_argument("--project", required=True, help="Naive Video project directory")
    parser.add_argument("--language", default="auto", help="Whisper language code")
    parser.add_argument("--model", default="small", help="Cached whisper.cpp model name")
    parser.add_argument("--model-path", help="Explicit ggml model path")
    parser.add_argument("--force", action="store_true", help="Ignore a matching cache")
    return parser.parse_args()


def command(name: str) -> str:
    resolved = shutil.which(name)
    if not resolved:
        raise RuntimeError(f"required command not found: {name}")
    return resolved


def resolve_model(name: str, explicit: str | None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_path = os.environ.get("HYPERFRAMES_WHISPER_MODEL")
    if env_path:
        candidates.append(Path(env_path).expanduser())
    candidates.append(
        Path.home() / ".cache" / "hyperframes" / "whisper" / "models" / f"ggml-{name}.bin"
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    expected = candidates[-1]
    raise RuntimeError(
        f"Whisper model not found: {expected}. "
        f"Prime it with: hyperframes transcribe <media> --language <lang> --model {name} --json"
    )


def source_signature(path: Path) -> dict[str, int | str]:
    stat = path.stat()
    return {
        "source": str(path),
        "sourceSize": stat.st_size,
        "sourceMtimeNs": stat.st_mtime_ns,
    }


def cache_matches(path: Path, signature: dict[str, int | str]) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return all(data.get(key) == value for key, value in signature.items())


def run_whisper(
    source: Path,
    model: Path,
    language: str,
    raw_destination: Path,
) -> dict:
    ffmpeg = command("ffmpeg")
    whisper = command("whisper-cli")
    with tempfile.TemporaryDirectory(prefix="naive-whisper-") as temp_dir:
        temp = Path(temp_dir)
        wav = temp / "audio.wav"
        raw_base = temp / "whisper"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-v",
                "error",
                "-i",
                str(source),
                "-vn",
                "-ar",
                "16000",
                "-ac",
                "1",
                str(wav),
            ],
            check=True,
        )
        model_name = model.stem.removeprefix("ggml-")
        dtw = DTW_PRESETS.get(model_name, model_name)
        subprocess.run(
            [
                whisper,
                "-m",
                str(model),
                "-f",
                str(wav),
                "-l",
                language,
                "-ojf",
                "-of",
                str(raw_base),
                "-dtw",
                dtw,
                "-np",
            ],
            check=True,
        )
        raw_path = raw_base.with_suffix(".json")
        data = json.loads(raw_path.read_text(encoding="utf-8"))
        raw_destination.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return data


def punctuation_only(text: str) -> bool:
    return bool(text) and all(unicodedata.category(char).startswith("P") for char in text)


def extract_words(raw: dict) -> list[dict]:
    words: list[dict] = []
    for segment in raw.get("transcription", []):
        for token in segment.get("tokens", []):
            text = str(token.get("text", "")).strip()
            if not text or SPECIAL_TOKEN.match(text):
                continue
            offsets = token.get("offsets", {})
            try:
                start_ms = int(offsets["from"])
                end_ms = int(offsets["to"])
            except (KeyError, TypeError, ValueError):
                continue
            if end_ms <= start_ms:
                end_ms = start_ms + 10
            if punctuation_only(text) and words:
                words[-1]["text"] += text
                words[-1]["endMs"] = max(words[-1]["endMs"], end_ms)
                continue
            words.append(
                {
                    "text": text,
                    "startMs": start_ms,
                    "endMs": end_ms,
                    "confidence": round(float(token.get("p", 0.0)), 6),
                }
            )
    if not words:
        raise RuntimeError("whisper.cpp returned no timed speech tokens")
    return words


def needs_space(previous: str, current: str) -> bool:
    return bool(previous and current and previous[-1].isascii() and current[0].isascii())


def join_words(words: list[dict]) -> str:
    result = ""
    for word in words:
        text = word["text"]
        if needs_space(result, text):
            result += " "
        result += text
    return result


def group_cues(words: list[dict]) -> list[dict]:
    cues: list[dict] = []
    current: list[dict] = []
    for word in words:
        current.append(word)
        text = join_words(current)
        duration_ms = current[-1]["endMs"] - current[0]["startMs"]
        terminal = bool(text and text[-1] in SENTENCE_END)
        natural_pause = bool(
            text and text[-1] in SOFT_END and len(text) >= 6 and duration_ms >= 1200
        )
        if terminal or natural_pause or duration_ms >= 6000:
            cues.append(
                {
                    "startMs": current[0]["startMs"],
                    "endMs": current[-1]["endMs"],
                    "text": text,
                }
            )
            current = []
    if current:
        cues.append(
            {
                "startMs": current[0]["startMs"],
                "endMs": current[-1]["endMs"],
                "text": join_words(current),
            }
        )
    return cues


def timestamp(milliseconds: int) -> str:
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, millis = divmod(remainder, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def write_srt(path: Path, cues: list[dict]) -> None:
    blocks = []
    for index, cue in enumerate(cues, start=1):
        blocks.append(
            f"{index}\n{timestamp(cue['startMs'])} --> {timestamp(cue['endMs'])}\n{cue['text']}"
        )
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def write_csv(path: Path, cues: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("index", "start", "end", "duration", "text"))
        writer.writeheader()
        for index, cue in enumerate(cues, start=1):
            writer.writerow(
                {
                    "index": index,
                    "start": timestamp(cue["startMs"]),
                    "end": timestamp(cue["endMs"]),
                    "duration": f"{(cue['endMs'] - cue['startMs']) / 1000:.3f}",
                    "text": cue["text"],
                }
            )


def main() -> int:
    args = parse_args()
    source = Path(args.input).expanduser().resolve()
    project = Path(args.project).expanduser().resolve()
    if not source.is_file():
        print(f"ERROR: source not found: {source}", file=sys.stderr)
        return 2

    edit = project / "edit"
    transcripts = edit / "transcripts"
    transcripts.mkdir(parents=True, exist_ok=True)
    srt_path = edit / "script-aligned.srt"
    csv_path = edit / "caption-table.csv"
    timeline_path = edit / "word-timeline.json"
    transcript_path = transcripts / f"{source.stem}.json"
    raw_path = transcripts / f"{source.stem}.whisper-cpp.raw.json"
    signature = source_signature(source)

    if (
        not args.force
        and cache_matches(transcript_path, signature)
        and srt_path.is_file()
        and csv_path.is_file()
        and timeline_path.is_file()
    ):
        print(f"Reusing cached transcript: {transcript_path}")
        return 0

    try:
        model = resolve_model(args.model, args.model_path)
        raw = run_whisper(source, model, args.language, raw_path)
        words = extract_words(raw)
        cues = group_cues(words)
        write_srt(srt_path, cues)
        write_csv(csv_path, cues)
        timeline_path.write_text(
            json.dumps(words, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        transcript = {
            **signature,
            "adapter": "whisper.cpp",
            "language": args.language,
            "model": model.name,
            "timingPrecision": "word-level",
            "wordCount": len(words),
            "cueCount": len(cues),
            "words": words,
        }
        transcript_path.write_text(
            json.dumps(transcript, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        checker = Path(__file__).with_name("caption_check.py")
        subprocess.run([sys.executable, str(checker), str(srt_path), str(csv_path)], check=True)
    except (RuntimeError, OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Transcript: {transcript_path}")
    print(f"Word timeline: {timeline_path}")
    print(f"Captions: {srt_path}")
    print(f"Caption table: {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
