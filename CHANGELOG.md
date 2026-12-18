# Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-18

### Added
- Watcher em tempo real para `Downloads` e `Desktop` com `watchdog` e checagem de estabilidade de arquivo.
- Motor de classificação híbrido: regras locais por extensão/palavras-chave, extração de texto de PDFs (`pymupdf`/`pypdf`), OCR opcional (`pytesseract`) e fallback opcional via Gemini API com saída JSON tipada.
- Movimentação segura com prevenção de colisão de nomes e modo **Simulação (Dry-Run)**.
- Histórico persistente em SQLite com botão **Desfazer** em 1 clique.
- Painel Web Local (`FastAPI`) + Tray Icon nativo do Windows (`pystray`) com identidade visual própria.
- Suíte de testes automatizados (`pytest`) e pipelines GitHub Actions (CI + Release `.exe`).
