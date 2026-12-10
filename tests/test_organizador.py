"""Testes automatizados para o Organizador de Arquivos CLI."""

import json
import tempfile
import unittest
from pathlib import Path

from organizador.categories import load_categories
from organizador.cli import main
from organizador.core import (
    HISTORY_FILENAME,
    find_duplicates,
    format_size,
    organize_directory,
    remove_duplicates,
    undo_last_organization,
)


class TestOrganizador(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_organize_by_category_and_undo(self) -> None:
        (self.base / "foto.png").write_bytes(b"img-data")
        (self.base / "curriculo.pdf").write_bytes(b"pdf-data")
        (self.base / "script.py").write_text("print('ok')", encoding="utf-8")
        (self.base / "desconhecido.xyz").write_text("abc", encoding="utf-8")

        ext_map = load_categories()
        report = organize_directory(self.base, ext_map)

        self.assertEqual(report.total_files, 4)
        self.assertTrue((self.base / "Imagens" / "foto.png").exists())
        self.assertTrue((self.base / "Documentos" / "curriculo.pdf").exists())
        self.assertTrue((self.base / "Codigo" / "script.py").exists())
        self.assertTrue((self.base / "Outros" / "desconhecido.xyz").exists())
        self.assertTrue((self.base / HISTORY_FILENAME).exists())

        restored = undo_last_organization(self.base)
        self.assertEqual(restored, 4)
        self.assertTrue((self.base / "foto.png").exists())
        self.assertTrue((self.base / "curriculo.pdf").exists())
        self.assertFalse((self.base / "Imagens").exists())
        self.assertFalse((self.base / HISTORY_FILENAME).exists())

    def test_dry_run_does_not_move_files(self) -> None:
        sample = self.base / "planilha.xlsx"
        sample.write_bytes(b"12345")

        report = organize_directory(self.base, load_categories(), dry_run=True)

        self.assertTrue(report.dry_run)
        self.assertEqual(report.total_files, 1)
        self.assertTrue(sample.exists())
        self.assertFalse((self.base / "Planilhas").exists())

    def test_collision_resolution_preserves_existing_files(self) -> None:
        (self.base / "Documentos").mkdir()
        (self.base / "Documentos" / "relatorio.pdf").write_text("antigo", encoding="utf-8")
        (self.base / "relatorio.pdf").write_text("novo", encoding="utf-8")

        organize_directory(self.base, load_categories())

        self.assertEqual((self.base / "Documentos" / "relatorio.pdf").read_text(encoding="utf-8"), "antigo")
        self.assertEqual((self.base / "Documentos" / "relatorio (1).pdf").read_text(encoding="utf-8"), "novo")

    def test_organize_by_date(self) -> None:
        (self.base / "anotacoes.txt").write_text("ola", encoding="utf-8")

        report = organize_directory(self.base, load_categories(), by_date=True)

        self.assertEqual(report.total_files, 1)
        dest = Path(report.operations[0].destination)
        self.assertTrue(dest.exists())
        self.assertEqual(len(dest.parent.name), 2)  # MM
        self.assertEqual(len(dest.parent.parent.name), 4)  # AAAA

    def test_find_duplicates_sha256(self) -> None:
        (self.base / "a.txt").write_text("conteudo-igual", encoding="utf-8")
        (self.base / "sub").mkdir()
        (self.base / "sub" / "copia_de_a.txt").write_text("conteudo-igual", encoding="utf-8")
        (self.base / "diferente.txt").write_text("outro-conteudo", encoding="utf-8")

        dups = find_duplicates(self.base)
        self.assertEqual(len(dups), 1)
        group = next(iter(dups.values()))
        self.assertEqual(len(group), 2)

    def test_custom_config_json(self) -> None:
        cfg = self.base / "regras.json"
        cfg.write_text(json.dumps({"Design": [".fig", ".psd"]}), encoding="utf-8")
        (self.base / "layout.fig").write_bytes(b"fig")

        ext_map = load_categories(cfg)
        organize_directory(self.base, ext_map)

        self.assertTrue((self.base / "Design" / "layout.fig").exists())

    def test_cli_end_to_end(self) -> None:
        (self.base / "musica.mp3").write_bytes(b"mp3-bytes")
        exit_code = main([str(self.base), "--dry-run"])
        self.assertEqual(exit_code, 0)
        self.assertTrue((self.base / "musica.mp3").exists())

    def test_remove_duplicates_keeps_original(self) -> None:
        original = self.base / "doc.txt"
        copia = self.base / "doc_copia.txt"
        unico = self.base / "unico.txt"
        original.write_text("mesmo-conteudo", encoding="utf-8")
        copia.write_text("mesmo-conteudo", encoding="utf-8")
        unico.write_text("outro", encoding="utf-8")

        # Dry run não remove nada
        plan = remove_duplicates(self.base, dry_run=True)
        self.assertEqual(len(plan.removed), 1)
        self.assertTrue(original.exists() and copia.exists())

        # Remoção real mantém 1 original e apaga apenas a cópia
        result = remove_duplicates(self.base, dry_run=False)
        self.assertEqual(len(result.removed), 1)
        self.assertEqual(len(result.kept), 1)
        self.assertTrue(result.kept[0].exists())
        self.assertFalse(result.removed[0].exists())
        self.assertTrue(unico.exists())

    def test_cli_remove_duplicates_with_sim_flag(self) -> None:
        (self.base / "a.bin").write_bytes(b"123456")
        (self.base / "b.bin").write_bytes(b"123456")

        exit_code = main([str(self.base), "--limpar-duplicados", "--sim"])
        self.assertEqual(exit_code, 0)
        remaining = list(self.base.glob("*.bin"))
        self.assertEqual(len(remaining), 1)

    def test_format_size(self) -> None:
        self.assertEqual(format_size(512), "512 B")
        self.assertEqual(format_size(2048), "2.0 KB")


if __name__ == "__main__":
    unittest.main()
