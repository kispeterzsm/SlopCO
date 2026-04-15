"""Subtitle helpers — build SRT documents from word-level timestamps."""

from __future__ import annotations


def build_srt(
    word_timestamps: list[dict],
    words_per_cue: int = 7,
) -> str:
    """Return an SRT document grouping words into fixed-size chunks.

    Each input entry must have 'word', 'start', 'end'. An empty input
    returns an empty string.
    """
    if not word_timestamps:
        return ""
    if words_per_cue < 1:
        raise ValueError("words_per_cue must be >= 1")

    blocks: list[str] = []
    index = 1
    for i in range(0, len(word_timestamps), words_per_cue):
        chunk = word_timestamps[i : i + words_per_cue]
        start = float(chunk[0]["start"])
        end = float(chunk[-1]["end"])
        text = " ".join(str(ts["word"]) for ts in chunk)
        blocks.append(
            f"{index}\n"
            f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}\n"
            f"{text}\n"
        )
        index += 1
    return "\n".join(blocks) + "\n"


def format_srt_timestamp(seconds: float) -> str:
    """Format a float second value as 'HH:MM:SS,mmm'."""
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    hours, rem_ms = divmod(total_ms, 3600 * 1000)
    minutes, rem_ms = divmod(rem_ms, 60 * 1000)
    secs, millis = divmod(rem_ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
