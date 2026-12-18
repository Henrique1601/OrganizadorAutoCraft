<p align="center">
  <img src="./autocraft/assets/icon.png" width="180" alt="OrganizadorAutoCraft Logo" />
</p>

<h1 align="center">OrganizadorAutoCraft</h1>

<p align="center">
  <strong>Organizador automático de arquivos para Windows (Downloads &amp; Desktop) com Tray Icon, Painel Web Local, leitura de PDF, IA Gemini opcional e Desfazer em 1 clique.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/License-MIT-10B981?style=flat-square" alt="MIT License" />
  <img src="https://img.shields.io/badge/Version-1.0.0-38BDF8?style=flat-square" alt="Version 1.0.0" />
</p>

---

## Problema & Solução

Pastas como `Downloads` e `Desktop` acumulam boletos, notas fiscais, instaladores e documentos misturados. O **OrganizadorAutoCraft** monitora essas pastas em segundo plano, lê nome, extensão e conteúdo de PDFs (ou usa Gemini IA como fallback opcional), move cada arquivo para sua subpasta organizada e mantém um histórico completo em SQLite com botão **Desfazer** para restaurar qualquer arquivo ao local original sem risco de perda.

## Arquitetura

```mermaid
flowchart LR
    W["Watchdog (Downloads / Desktop)"] --> E["Extractor (PDF / Texto / OCR)"]
    E --> C["Classifier (Regras Locais + Gemini Tipado)"]
    C --> O["Organizer (Move Seguro / Dry-Run)"]
    O --> DB["SQLite HistoryStore"]
    UI["Painel Web (FastAPI) &amp; Tray Icon"] <--> DB
    UI -->|Desfazer 1 Clique| O
```

## Instalação & Execução

```bash
pip install -r requirements.txt
python app.py
```

- O ícone aparece na bandeja do Windows e o painel abre em `http://127.0.0.1:8765`.
- Para rodar apenas servidor + watcher (sem bandeja):
  ```bash
  python app.py --no-tray --no-browser
  ```
- **IA Opcional:** defina `GEMINI_API_KEY` no ambiente ou configure pelo Painel Web na aba **Pastas & IA**.

## Testes

```bash
pytest -v
```

## Licença

Distribuído sob a licença MIT. Veja [LICENSE](./LICENSE) para mais informações.
