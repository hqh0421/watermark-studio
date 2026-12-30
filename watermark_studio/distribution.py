"""Local-only recipient distribution with visible IDs and private manifest.

An ID maps a generated copy to a recipient; this is not proof of who leaked it.
There is no network access, hidden watermark, key, or central service here.
"""
import csv
import hashlib
import json
import os
import unicodedata
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from .engine import add_watermark
from .models import TaskResult, WatermarkOptions
from .utils import resolve_font

TRACE_EXTENSIONS = frozenset({
    ".pdf", ".docx", ".xlsx", ".pptx",
    ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff",
})
MAX_RECIPIENTS = 500
MAX_COPIES = 1000
MAX_CSV_BYTES = 256 * 1024


def _validate_label(value: str, max_len: int) -> str:
    value = value.strip()
    if not value or len(value) > max_len or any(
            unicodedata.category(c).startswith("C") or c in "\r\n" for c in value):
        raise ValueError("Use nonempty single-line text without control characters")
    return value


def load_recipients(csv_path: Path) -> list[str]:
    """Read UTF-8/BOM CSV; only the recipient (or 接收方) column is retained."""
    path = Path(csv_path)
    if not path.is_file() or path.stat().st_size > MAX_CSV_BYTES:
        raise ValueError("Recipient CSV is missing or too large (256 KiB maximum)")
    result = []
    seen = set()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        table = csv.DictReader(stream, strict=True)
        headers = table.fieldnames or []
        keys = [h for h in ("recipient", "接收方") if headers.count(h) == 1]
        if len(keys) != 1 or len(set(headers)) != len(headers):
            raise ValueError("CSV must have exactly one recipient or 接收方 column")
        key = keys[0]
        for row in table:
            if None in row or row[key] is None:
                raise ValueError("Invalid recipient CSV row")
            value = _validate_label(row[key], 48)
            normalized = unicodedata.normalize("NFC", value).casefold()
            if normalized in seen:
                raise ValueError("Duplicate recipient in CSV")
            seen.add(normalized)
            result.append(value)
            if len(result) > MAX_RECIPIENTS:
                raise ValueError(f"At most {MAX_RECIPIENTS} recipients per batch")
    if not result:
        raise ValueError("Recipient CSV is empty")
    return result


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _save_manifest(path: Path, data: dict) -> None:
    # Atomic manifest update; if the process stops midway, previous pending record survives.
    temp = path.with_name(".manifest.tmp")
    try:
        with temp.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


@dataclass
class DistributionReport:
    batch_dir: Path
    manifest: Path
    results: list[TaskResult]


def distribute(files, options: WatermarkOptions, recipients_csv: Path) -> DistributionReport:
    """Generate one independently traceable copy per source/recipient.

    The visible mark always contains its ID, recipient and UTC time.
    The selected output directory gets a fresh batch folder; never overwrite existing data.
    """
    recipients = load_recipients(recipients_csv)
    if options.output_dir is None:
        raise ValueError("Select an explicit output directory for recipient distribution")
    paths = list(dict.fromkeys(Path(f).resolve(strict=True) for f in files))
    if not paths or any(not p.is_file() or p.suffix.lower() not in TRACE_EXTENSIONS for p in paths):
        raise ValueError("Trace distribution supports PDF, DOCX, XLSX, PPTX and common static images only")
    if len(paths) * len(recipients) > MAX_COPIES:
        raise ValueError(f"At most {MAX_COPIES} output copies per batch")
    text = _validate_label(options.style.content, 64)
    if not 0.10 <= options.style.opacity <= 1 or not 8 <= options.style.font_size <= 144:
        raise ValueError("Trace watermark requires opacity 0.10–1 and font size 8–144")
    if not resolve_font():
        raise ValueError("Configure a supported Chinese font before distribution")

    initial_hashes = {p: _sha256(p) for p in paths}
    batch_id = uuid.uuid4().hex
    batch = Path(options.output_dir).resolve() / f"wm-distribution-{batch_id}"
    batch.mkdir(parents=True, exist_ok=False)
    manifest = batch / "manifest.json"
    now = datetime.now(timezone.utc)
    created = now.isoformat(timespec="seconds").replace("+00:00", "Z")
    visible_time = now.strftime("%Y%m%d-%H%MZ")
    data = {"schema_version": 1, "batch_id": batch_id, "created_at": created,
            "status": "in_progress", "expected_copies": len(paths) * len(recipients),
            "items": []}
    _save_manifest(manifest, data)

    used_ids = set()
    results = []
    for recipient_index, recipient in enumerate(recipients, 1):
        folder = batch / "copies" / f"recipient-{recipient_index:03d}"
        folder.mkdir(parents=True, exist_ok=False)
        for src in paths:
            trace_id = uuid.uuid4().hex[:16].upper()
            while trace_id in used_ids:
                trace_id = uuid.uuid4().hex[:16].upper()
            used_ids.add(trace_id)
            item = {"id": trace_id, "recipient": recipient, "source_name": src.name,
                    "source_sha256": initial_hashes[src], "status": "pending",
                    "output": None, "output_sha256": None}
            data["items"].append(item)
            _save_manifest(manifest, data)  # Never make a copy with no planned record.
            mark = f"ID {trace_id}\n{recipient} | {visible_time}\n{text}"
            copy_options = replace(
                options, style=replace(options.style, content=mark),
                output_dir=folder, name_template="{name}-" + trace_id + "{ext}",
                overwrite=False, max_workers=1, progress_callback=None,
            )
            result = TaskResult(input=src)
            try:
                if _sha256(src) != initial_hashes[src]:
                    result.error = "source_changed"
                else:
                    result = add_watermark([src], copy_options)[0]
                    if result.success:
                        try:
                            if _sha256(src) != initial_hashes[src]:
                                raise ValueError("source_changed")
                            output_hash = _sha256(result.output)
                            item.update(output=result.output.relative_to(batch).as_posix(),
                                        output_sha256=output_hash, status="created")
                        except (OSError, ValueError):
                            # Only delete this batch's output, never an existing source.
                            if result.output:
                                result.output.unlink(missing_ok=True)
                            result.success = False
                            result.error = "source_changed_or_hash_error"
            except (OSError, ValueError, RuntimeError):
                result.success = False
                result.error = "processing_error"
            if not result.success:
                known = {"encrypted", "signed_document", "protected_document", "corrupt", "unsupported",
                         "not_found", "no_font", "image_too_large", "multi_frame", "mark_too_small",
                         "source_changed", "source_changed_or_hash_error", "output_conflict"}
                item.update(status="failed", error=result.error if result.error in known else "processing_error")
                result.output = None
            results.append(result)
            _save_manifest(manifest, data)
            if options.progress_callback:
                try:
                    options.progress_callback(len(results), data["expected_copies"])
                except Exception:
                    pass

    data["status"] = "complete" if all(r.success for r in results) else "partial"
    _save_manifest(manifest, data)
    return DistributionReport(batch, manifest, results)
