# Organizador de Arquivos CLI

Ferramenta de linha de comando em **Python puro** (zero dependências externas) para organizar pastas bagunçadas (como `Downloads` ou `Área de Trabalho`) com segurança, rapidez e histórico reversível.

## Funcionalidades

- **Organização por categoria:** separa automaticamente arquivos em `Imagens`, `Documentos`, `Planilhas`, `Videos`, `Audios`, `Compactados`, `Codigo`, `Instaladores` e `Outros`.
- **Organização por data (`--por-data`):** agrupa arquivos em subpastas `AAAA/MM` pela data de modificação.
- **Modo simulação (`--dry-run`):** mostra exatamente o que será movido antes de alterar qualquer arquivo.
- **Reversão segura (`--desfazer`):** salva um manifesto `.organizador_historico.json` para desfazer a última execução e limpar pastas vazias.
- **Detecção e limpeza de duplicados (`--duplicados` / `--limpar-duplicados`):** compara tamanho + hash **SHA-256** para encontrar arquivos idênticos (mesmo com nomes diferentes), calcula o espaço recuperável e permite remover apenas as cópias mantendo o original com confirmação (e suporte a `--dry-run`).
- **Proteção contra sobrescrita:** resolve conflitos automaticamente (`relatorio.pdf` → `relatorio (1).pdf`).
- **Regras personalizáveis (`--config`):** aceita um arquivo JSON com suas próprias categorias e extensões.

## Requisitos

- Python **3.10+** (nenhuma biblioteca externa necessária).

## Como usar

Execute diretamente como módulo Python:

```bash
# 1. Simular a organização da pasta Downloads sem mover nada
python -m organizador ~/Downloads --dry-run

# 2. Organizar por categoria
python -m organizador ~/Downloads

# 3. Desfazer a última organização
python -m organizador ~/Downloads --desfazer

# 4. Organizar por data (AAAA/MM)
python -m organizador ~/Downloads --por-data

# 5. Encontrar arquivos duplicados (SHA-256)
python -m organizador ~/Downloads --duplicados

# 6. Simular remoção de duplicados (mantém 1 original por grupo)
python -m organizador ~/Downloads --limpar-duplicados --dry-run

# 7. Remover duplicados de verdade (pede confirmação; use --sim para confirmar direto)
python -m organizador ~/Downloads --limpar-duplicados

# 8. Usar regras personalizadas via JSON
python -m organizador ~/Downloads --config regras.json
```

### Exemplo de `regras.json`

```json
{
  "Design": [".fig", ".psd", ".ai"],
  "Livros": [".epub", ".mobi"]
}
```

### Instalação opcional como comando global

```bash
pip install -e .
organizador --help
```

## Estrutura do projeto

```text
organizador-arquivos-cli/
├── .github/workflows/tests.yml   # CI com testes automáticos no GitHub Actions
├── organizador/
│   ├── __init__.py
│   ├── __main__.py               # Entrada para `python -m organizador`
│   ├── categories.py             # Categorias padrão e leitura de config JSON
│   ├── core.py                   # Motor de organização, undo e detecção SHA-256
│   └── cli.py                    # Interface CLI com argparse
├── tests/
│   └── test_organizador.py       # Testes unitários e de integração (unittest)
├── pyproject.toml
└── README.md
```

## Executar testes

```bash
python -m unittest discover -s tests -v
```

---

Desenvolvido por [Marcos Portela](https://github.com/UmMcosmico).
