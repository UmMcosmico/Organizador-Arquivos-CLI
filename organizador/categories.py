"""Categorias padrão e carregamento de regras customizadas via JSON."""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_CATEGORIES: dict[str, list[str]] = {
    "Imagens": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".ico", ".heic"],
    "Documentos": [".pdf", ".doc", ".docx", ".txt", ".md", ".odt", ".rtf", ".ppt", ".pptx"],
    "Planilhas": [".xls", ".xlsx", ".csv", ".ods"],
    "Videos": [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"],
    "Audios": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
    "Compactados": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"],
    "Codigo": [
        ".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".scss",
        ".json", ".yml", ".yaml", ".xml", ".sql", ".sh", ".ps1", ".java", ".c", ".cpp", ".go", ".rs",
    ],
    "Instaladores": [".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".apk"],
}

FALLBACK_CATEGORY = "Outros"


def build_extension_map(categories: dict[str, list[str]]) -> dict[str, str]:
    """Cria um mapa invertido `{'.ext': 'Categoria'}` em minúsculas."""
    ext_map: dict[str, str] = {}
    for category, extensions in categories.items():
        for ext in extensions:
            normalized = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
            ext_map[normalized] = category
    return ext_map


def load_categories(config_path: Path | None = None) -> dict[str, str]:
    """Carrega categorias padrão ou combina com um JSON customizado."""
    merged = {cat: list(exts) for cat, exts in DEFAULT_CATEGORIES.items()}

    if config_path is not None:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("O arquivo de configuração deve ser um objeto JSON {categoria: [extensoes]}.")
        for cat, exts in raw.items():
            if not isinstance(exts, list):
                raise ValueError(f"As extensões da categoria '{cat}' devem ser uma lista.")
            merged[str(cat)] = [str(e) for e in exts]

    return build_extension_map(merged)
