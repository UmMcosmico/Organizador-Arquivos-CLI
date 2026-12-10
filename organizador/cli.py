"""Interface de linha de comando (CLI) do Organizador de Arquivos."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from organizador import __version__
from organizador.categories import load_categories
from organizador.core import (
    find_duplicates,
    format_size,
    organize_directory,
    remove_duplicates,
    undo_last_organization,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="organizador",
        description="Organiza arquivos automaticamente por categoria ou data, detecta duplicados e permite desfazer.",
    )
    parser.add_argument(
        "pasta",
        nargs="?",
        default=".",
        help="Caminho da pasta a ser organizada (padrão: pasta atual).",
    )
    parser.add_argument(
        "--por-data",
        action="store_true",
        help="Organiza os arquivos em subpastas AAAA/MM com base na data de modificação.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula a organização e mostra o plano sem mover nenhum arquivo.",
    )
    parser.add_argument(
        "--desfazer",
        action="store_true",
        help="Reverte a última organização realizada na pasta informada.",
    )
    parser.add_argument(
        "--duplicados",
        action="store_true",
        help="Escaneia a pasta (e subpastas) em busca de arquivos duplicados via SHA-256.",
    )
    parser.add_argument(
        "--limpar-duplicados",
        action="store_true",
        help="Remove cópias duplicadas mantendo sempre 1 arquivo original por grupo (suporta --dry-run).",
    )
    parser.add_argument(
        "-y",
        "--sim",
        action="store_true",
        help="Confirma automaticamente a remoção ao usar --limpar-duplicados.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Arquivo JSON com regras personalizadas de categorias e extensões.",
    )
    parser.add_argument(
        "--incluir-ocultos",
        action="store_true",
        help="Inclui arquivos iniciados com ponto (.) na organização.",
    )
    parser.add_argument(
        "--versao",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    target = Path(args.pasta).resolve()

    try:
        if args.desfazer:
            restored = undo_last_organization(target)
            print(f"[OK] Organização desfeita com sucesso: {restored} arquivo(s) restaurado(s).")
            return 0

        if args.limpar_duplicados:
            plan = remove_duplicates(target, recursive=True, dry_run=True)
            if not plan.removed:
                print(f"[OK] Nenhum arquivo duplicado encontrado para remover em: {target}")
                return 0

            print(f"Plano de limpeza de duplicados em {target}:\n")
            for kept in plan.kept:
                print(f"  [MANTER]  {kept.relative_to(target)}")
            for rem in plan.removed:
                print(f"  [REMOVER] {rem.relative_to(target)}")

            print(
                f"\nTotal a remover: {len(plan.removed)} arquivo(s) "
                f"({format_size(plan.freed_bytes)} a liberar)"
            )

            if args.dry_run:
                print("[SIMULAÇÃO] Nenhum arquivo foi apagado.")
                return 0

            if not args.sim:
                answer = input("Confirmar remoção permanente? [s/N]: ").strip().lower()
                if answer not in ("s", "sim"):
                    print("[CANCELADO] Nenhum arquivo foi apagado.")
                    return 0

            result = remove_duplicates(target, recursive=True, dry_run=False)
            print(
                f"[OK] {len(result.removed)} arquivo(s) duplicado(s) removido(s) "
                f"({format_size(result.freed_bytes)} liberados)."
            )
            return 0

        if args.duplicados:
            duplicates = find_duplicates(target, recursive=True)
            if not duplicates:
                print(f"[OK] Nenhum arquivo duplicado encontrado em: {target}")
                return 0

            total_wasted = 0
            print(f"Arquivos duplicados encontrados em {target}:\n")
            for idx, (file_hash, paths) in enumerate(duplicates.items(), start=1):
                file_size = paths[0].stat().st_size
                total_wasted += file_size * (len(paths) - 1)
                print(f"Grupo {idx} ({format_size(file_size)} cada | sha256: {file_hash[:12]}):")
                for p in paths:
                    print(f"  - {p.relative_to(target)}")
                print()
            print(f"Espaço potencialmente recuperável: {format_size(total_wasted)}")
            return 0

        extension_map = load_categories(args.config)
        report = organize_directory(
            target,
            extension_map,
            by_date=args.por_data,
            dry_run=args.dry_run,
            include_hidden=args.incluir_ocultos,
        )

        if report.total_files == 0:
            print(f"[INFO] Nenhum arquivo para organizar em: {target}")
            return 0

        mode = "SIMULAÇÃO (nenhum arquivo foi movido)" if report.dry_run else "CONCLUÍDO"
        print(f"[{mode}] Pasta: {target}\n")

        for op in report.operations:
            src_name = Path(op.source).name
            dst_rel = Path(op.destination).relative_to(target)
            print(f"  {src_name}  ->  {dst_rel}")

        print("\nResumo por categoria:")
        for category, count in report.counts_by_category().items():
            print(f"  - {category}: {count} arquivo(s)")

        print(f"\nTotal: {report.total_files} arquivo(s) ({format_size(report.total_bytes)})")
        if not report.dry_run:
            print("Dica: use `--desfazer` para reverter esta organização.")
        return 0

    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"[ERRO] {exc}")
        return 1
