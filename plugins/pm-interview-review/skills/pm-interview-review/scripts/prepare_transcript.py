from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


TURN_PATTERN = re.compile(
    r"^(?P<speaker>.+?)\s+(?P<timestamp>\d{2}:\d{2})\s*$"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_text(path: Path) -> tuple[str, str]:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return path.read_text(encoding=encoding), encoding
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError(
        "unknown",
        b"",
        0,
        1,
        f"Could not decode transcript: {path}",
    )


def parse_turns(text: str) -> tuple[list[str], list[dict[str, object]]]:
    metadata: list[str] = []
    turns: list[dict[str, object]] = []
    current_speaker: str | None = None
    current_timestamp: str | None = None
    current_text: list[str] = []
    in_transcript = False

    def flush() -> None:
        nonlocal current_speaker, current_timestamp, current_text
        if current_speaker is None:
            return
        content = "\n".join(line for line in current_text if line).strip()
        if content:
            turn_id = f"T{len(turns) + 1:05d}"
            turns.append(
                {
                    "transcript_evidence_id": turn_id,
                    "speaker": current_speaker,
                    "timestamp": current_timestamp,
                    "text": content,
                }
            )
        current_speaker = None
        current_timestamp = None
        current_text = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line == "文字记录:":
            in_transcript = True
            continue
        if not in_transcript:
            if line:
                metadata.append(line)
            continue

        match = TURN_PATTERN.match(line)
        if match:
            flush()
            current_speaker = match.group("speaker").strip()
            current_timestamp = match.group("timestamp")
            continue

        if current_speaker is not None and line:
            current_text.append(line)

    flush()
    return metadata, turns


def prepare(input_path: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    text, encoding = read_text(input_path)
    metadata, turns = parse_turns(text)
    if not turns:
        raise SystemExit(
            "No speaker turns found. Expected headers such as '说话人 1 06:26'."
        )

    markdown_lines = ["# 面试逐字稿（证据编号版）", ""]
    for turn in turns:
        markdown_lines.extend(
            [
                (
                    f"## [{turn['transcript_evidence_id']}] "
                    f"{turn['speaker']} {turn['timestamp']}"
                ),
                "",
                str(turn["text"]),
                "",
            ]
        )

    manifest = {
        "schema_version": "1.0",
        "source_path": str(input_path.resolve()),
        "source_sha256": sha256(input_path),
        "source_encoding": encoding,
        "metadata": metadata,
        "turn_count": len(turns),
        "numbered_transcript_path": str(
            (output_dir / "transcript_numbered.md").resolve()
        ),
        "evidence_path": str((output_dir / "transcript_evidence.json").resolve()),
    }

    (output_dir / "transcript_numbered.md").write_text(
        "\n".join(markdown_lines), encoding="utf-8"
    )
    (output_dir / "transcript_evidence.json").write_text(
        json.dumps(turns, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "transcript_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Assign stable evidence IDs to speaker turns in a transcript."
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    if not args.input.is_file():
        raise SystemExit(f"Transcript not found: {args.input}")
    prepare(args.input, args.output_dir)


if __name__ == "__main__":
    main()




