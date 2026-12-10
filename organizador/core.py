"""Núcleo de organização, histórico de reversão (undo) e detecção de duplicados."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from organizador.categories import FALLBACK_CATEGORY

HISTORY_FILENAME = ".organizador_historico.json"


@dataclass
class MoveOperation:
    source: str
    destination: str
    category: str
    size_bytes: int


@dataclass
class OrganizeReport:
    target_dir: Path
    dry_run: bool
    operations: list[MoveOperation] = field(default_factory=list)
    skipped: int = 0

    @property
    def total_files(self) -> int:
        return len(self.operations)

    @property
    def total_bytes(self) -> int:
        return sum(op.size_bytes for op in self.operations)

    def counts_by_category(self) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for op in self.operations:
            counts[op.category] += 1
        return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def resolve_collision(dest_path: Path, reserved: set[Path] | None = None) -> Path:
    """Evita sobrescrever arquivos gerando nomes únicos: `arquivo (1).ext`."""
    reserved = reserved or set()
    if not dest_path.exists() and dest_path not in reserved:
        return dest_path

    stem = dest_path.stem
    suffix = dest_path.suffix
    parent = dest_path.parent
    counter = 1

    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists() and candidate not in reserved:
            return candidate
        counter += 1


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Calcula o hash SHA-256 de um arquivo em blocos."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(target_dir: Path, recursive: bool = True) -> dict[str, list[Path]]:
    """Encontra arquivos idênticos comparando tamanho primeiro e depois SHA-256."""
    files = target_dir.rglob("*") if recursive else target_dir.iterdir()
    by_size: dict[int, list[Path]] = defaultdict(list)

    for entry in files:
        if entry.is_file() and entry.name != HISTORY_FILENAME:
            try:
                by_size[entry.stat().st_size].append(entry)
            except OSError:
                continue

    duplicates: dict[str, list[Path]] = {}
    for candidates in by_size.values():
        if len(candidates) < 2:
            continue
        by_hash: dict[str, list[Path]] = defaultdict(list)
        for path in candidates:
            try:
                by_hash[compute_sha256(path)].append(path)
            except OSError:
                continue
        for file_hash, group in by_hash.items():
            if len(group) > 1:
                duplicates[file_hash] = sorted(group)

    return duplicates


@dataclass
class DuplicateCleanupReport:
    kept: list[Path] = field(default_factory=list)
    removed: list[Path] = field(default_factory=list)
    freed_bytes: int = 0
    dry_run: bool = False


def remove_duplicates(
    target_dir: Path,
    *,
    recursive: bool = True,
    dry_run: bool = False,
) -> DuplicateCleanupReport:
    """Remove cópias duplicadas mantendo sempre o arquivo original (mais antigo) de cada grupo."""
    target_dir = target_dir.resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        raise FileNotFoundError(f"Pasta não encontrada: {target_dir}")

    duplicates = find_duplicates(target_dir, recursive=recursive)
    report = DuplicateCleanupReport(dry_run=dry_run)

    for group in duplicates.values():
        ordered = sorted(
            group,
            key=lambda p: (p.stat().st_mtime, len(str(p)), str(p)),
        )
        original = ordered[0]
        copies = ordered[1:]
        report.kept.append(original)

        for copy in copies:
            size = copy.stat().st_size
            if not dry_run:
                copy.unlink()
            report.removed.append(copy)
            report.freed_bytes += size

    return report


def organize_directory(
    target_dir: Path,
    extension_map: dict[str, str],
    *,
    by_date: bool = False,
    dry_run: bool = False,
    include_hidden: bool = False,
) -> OrganizeReport:
    """Organiza os arquivos da pasta informada por categoria ou por data (AAAA/MM)."""
    target_dir = target_dir.resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        raise FileNotFoundError(f"Pasta não encontrada: {target_dir}")

    report = OrganizeReport(target_dir=target_dir, dry_run=dry_run)
    reserved_paths: set[Path] = set()

    for entry in sorted(target_dir.iterdir()):
        if not entry.is_file():
            continue
        if entry.name == HISTORY_FILENAME:
            continue
        if not include_hidden and entry.name.startswith("."):
            report.skipped += 1
            continue

        stat = entry.stat()
        if by_date:
            modified = datetime.fromtimestamp(stat.st_mtime)
            category_label = modified.strftime("%Y/%m")
            dest_folder = target_dir / modified.strftime("%Y") / modified.strftime("%m")
        else:
            category_label = extension_map.get(entry.suffix.lower(), FALLBACK_CATEGORY)
            dest_folder = target_dir / category_label

        dest_path = resolve_collision(dest_folder / entry.name, reserved_paths)
        reserved_paths.add(dest_path)

        if not dry_run:
            dest_folder.mkdir(parents=True, exist_ok=True)
            shutil.move(str(entry), str(dest_path))

        report.operations.append(
            MoveOperation(
                source=str(entry),
                destination=str(dest_path),
                category=category_label,
                size_bytes=stat.st_size,
            )
        )

    if not dry_run and report.operations:
        _save_history(target_dir, report.operations)

    return report


def _save_history(target_dir: Path, operations: list[MoveOperation]) -> None:
    history_path = target_dir / HISTORY_FILENAME
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operations": [
            {"source": op.source, "destination": op.destination}
            for op in operations
        ],
    }
    history_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def undo_last_organization(target_dir: Path) -> int:
    """Desfaz a última organização usando o manifesto `.organizador_historico.json`."""
    target_dir = target_dir.resolve()
    history_path = target_dir / HISTORY_FILENAME
    if not history_path.exists():
        raise FileNotFoundError("Nenhum histórico de organização encontrado nesta pasta.")

    payload = json.loads(history_path.read_text(encoding="utf-8"))
    operations = payload.get("operations", [])
    restored = 0
    touched_dirs: set[Path] = set()

    for op in reversed(operations):
        src = Path(op["source"])
        dst = Path(op["destination"])
        if dst.exists():
            src.parent.mkdir(parents=True, exist_ok=True)
            final_src = resolve_collision(src)
            shutil.move(str(dst), str(final_src))
            touched_dirs.add(dst.parent)
            restored += 1

    # Remove subpastas criadas que ficaram vazias
    for folder in sorted(touched_dirs, key=lambda p: len(p.parts), reverse=True):
        current = folder
        while current != target_dir and current.is_relative_to(target_dir):
            try:
                current.rmdir()
                current = current.parent
            except OSError:
                break

    history_path.unlink(missing_ok=True)
    return restored


def format_size(num_bytes: int) -> str:
    """Formata bytes em unidade legível (B, KB, MB, GB)."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{num_bytes} B"
