from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from typing import Iterator, Union

from docx import Document
from docx.document import Document as DocumentType
from docx.table import Table
from docx.text.paragraph import Paragraph


Block = Union[Paragraph, Table]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean(text: str) -> str:
    return " ".join(text.replace("\u00a0", " ").split())


def iter_blocks(document: DocumentType) -> Iterator[Block]:
    body = document.element.body
    for child in body.iterchildren():
        if child.tag.endswith("}p"):
            yield Paragraph(child, document)
        elif child.tag.endswith("}tbl"):
            yield Table(child, document)


def extract_media(input_path: Path, media_dir: Path) -> list[dict[str, object]]:
    media_dir.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, object]] = []
    with zipfile.ZipFile(input_path) as archive:
        names = sorted(
            name for name in archive.namelist() if name.startswith("word/media/")
        )
        for index, name in enumerate(names, start=1):
            target = media_dir / Path(name).name
            with archive.open(name) as source, target.open("wb") as destination:
                shutil.copyfileobj(source, destination)
            items.append(
                {
                    "media_id": f"M{index:04d}",
                    "archive_path": name,
                    "extracted_path": str(target.resolve()),
                    "sha256": sha256(target),
                }
            )
    return items


def extract_document(
    input_path: Path, output_dir: Path, evidence_prefix: str | None = None
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    document = Document(input_path)
    prefix = evidence_prefix or f"DOC-{sha256(input_path)[:8].upper()}"
    evidence_index = 0
    markdown_lines = [f"# {input_path.name}", ""]
    text_evidence: list[dict[str, object]] = []

    for block_index, block in enumerate(iter_blocks(document), start=1):
        if isinstance(block, Paragraph):
            text = clean(block.text)
            if not text:
                continue
            evidence_index += 1
            evidence_id = f"{prefix}-C{evidence_index:05d}"
            style = block.style.name if block.style else ""
            markdown_lines.append(f"[{evidence_id}] {text}")
            text_evidence.append(
                {
                    "evidence_id": evidence_id,
                    "block_index": block_index,
                    "block_type": "paragraph",
                    "style": style,
                    "text": text,
                }
            )
            continue

        evidence_index += 1
        table_id = f"{prefix}-C{evidence_index:05d}"
        markdown_lines.extend(["", f"## [{table_id}] 表格", ""])
        rows: list[list[str]] = []
        for row_index, row in enumerate(block.rows, start=1):
            cells = [clean(cell.text) for cell in row.cells]
            rows.append(cells)
            markdown_lines.append(
                f"[{table_id}-R{row_index:03d}] " + " | ".join(cells)
            )
        text_evidence.append(
            {
                "evidence_id": table_id,
                "block_index": block_index,
                "block_type": "table",
                "rows": rows,
            }
        )

    media_items = extract_media(input_path, output_dir / "media")
    manifest = {
        "schema_version": "1.0",
        "source_path": str(input_path.resolve()),
        "source_sha256": sha256(input_path),
        "evidence_prefix": prefix,
        "text_output": str((output_dir / "content.md").resolve()),
        "text_evidence_count": len(text_evidence),
        "media_count": len(media_items),
        "media": media_items,
        "limitations": [
            "图片内容未自动转写，需要视觉检查或OCR。",
            "复杂文本框、SmartArt和嵌入对象可能未进入段落或表格结果。",
        ],
    }

    (output_dir / "content.md").write_text(
        "\n".join(markdown_lines) + "\n", encoding="utf-8"
    )
    (output_dir / "evidence.json").write_text(
        json.dumps(text_evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract DOCX paragraphs, tables, media, hashes and evidence IDs."
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--evidence-prefix",
        help="Unique stable prefix such as TMALL or TENCENT. Defaults to a file hash.",
    )
    args = parser.parse_args()

    if not args.input.is_file():
        raise SystemExit(f"Input DOCX not found: {args.input}")
    if args.input.suffix.lower() != ".docx":
        raise SystemExit(f"Expected a .docx file: {args.input}")

    extract_document(args.input, args.output_dir, args.evidence_prefix)


if __name__ == "__main__":
    main()



