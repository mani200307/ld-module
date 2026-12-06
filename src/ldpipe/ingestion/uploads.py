"""Validated local upload storage for the Streamlit intake page."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import stat
import zipfile
from pathlib import PurePosixPath
from pathlib import Path

from ldpipe.config import RAW

UPLOAD_CATEGORIES = {"profiles", "catalogues", "schedule", "adhoc"}
ALLOWED_SUFFIXES = {".csv", ".json", ".txt", ".md"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_DATASET_UNPACKED_BYTES = 250 * 1024 * 1024
DATASET_ROOTS = {"profiles", "catalogues", "schedule", "adhoc"}


def save_upload(filename: str, content: bytes, category: str, employee_id: str | None = None) -> Path:
    """Validate and save one UTF-8 synthetic input without overwriting files."""
    safe_name = Path(filename).name
    suffix = Path(safe_name).suffix.lower()
    if category not in UPLOAD_CATEGORIES:
        raise ValueError("Choose profiles, catalogues, schedule, or adhoc.")
    if not safe_name or safe_name in {".", ".."} or suffix not in ALLOWED_SUFFIXES:
        raise ValueError("Upload a .csv, .json, .txt, or .md file with a valid filename.")
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("The file must be non-empty and no larger than 25 MB.")
    try:
        decoded = content.decode("utf-8")
        if suffix == ".json":
            json.loads(decoded)
        elif suffix == ".csv":
            if not next(csv.reader(io.StringIO(decoded)), []):
                raise ValueError("CSV must include a header row.")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("The file must contain valid UTF-8 text and valid JSON/CSV syntax.") from exc
    identity = re.sub(r"[^A-Za-z0-9_-]", "_", employee_id or "")
    digest = hashlib.sha256(content).hexdigest()
    prefix = f"{identity}__" if identity and not safe_name.startswith(identity) else ""
    destination = (RAW / category / "uploads" / f"{prefix}{digest[:12]}__{safe_name}").resolve()
    if not destination.is_relative_to(RAW.resolve()):
        raise ValueError("Upload path is outside the local input store.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        return destination
    destination.write_bytes(content)
    return destination


def save_dataset_zip(content: bytes) -> list[Path]:
    """Safely unpack one standardized company dataset into the local input tree."""
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("The ZIP must be non-empty and no larger than 25 MB.")
    written: list[Path] = []
    total = 0
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile as exc:
        raise ValueError("Upload a valid ZIP dataset.") from exc
    members = [item for item in archive.infolist() if not item.is_dir()]
    normalized: list[tuple[zipfile.ZipInfo, PurePosixPath]] = []
    for item in members:
        name = item.filename.replace("\\", "/")
        path = PurePosixPath(name)
        parts = path.parts
        if path.is_absolute() or any(part in {"", ".", ".."} for part in parts):
            raise ValueError("ZIP contains an unsafe file path.")
        if parts and parts[0] == "data":
            parts = parts[1:]
        if parts and parts[0] == "raw":
            parts = parts[1:]
        if len(parts) < 2 or parts[0] not in DATASET_ROOTS:
            raise ValueError("ZIP files must be under profiles/, catalogues/, schedule/, or adhoc/ (optionally inside data/raw/).")
        if stat.S_ISLNK(item.external_attr >> 16):
            raise ValueError("ZIP symlinks are not allowed.")
        total += item.file_size
        if total > MAX_DATASET_UNPACKED_BYTES:
            raise ValueError("Dataset ZIP expands beyond the 250 MB limit.")
        normalized.append((item, PurePosixPath(*parts)))
    if not any(path.as_posix() == "profiles/employees.csv" for _, path in normalized):
        raise ValueError("Dataset ZIP must contain profiles/employees.csv.")
    for item, relative in normalized:
        suffix = relative.suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise ValueError(f"Unsupported dataset file type: {relative.name}")
        payload = archive.read(item)
        destination = (RAW / Path(*relative.parts)).resolve()
        if not destination.is_relative_to(RAW.resolve()):
            raise ValueError("Dataset ZIP attempts to write outside the local input store.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        written.append(destination)
    return written
