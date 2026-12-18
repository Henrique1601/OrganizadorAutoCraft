# OrganizadorAutoCraft

Organizador automático de arquivos para **Downloads** e **Desktop** no Windows, com **Tray Icon**, **Painel Web Local**, **regras configuráveis**, **extração de texto de PDFs**, **IA Gemini opcional** e histórico com botão **Desfazer** em 1 clique.

## Como executar

```bash
pip install -r requirements.txt
python app.py
```

- O ícone aparece na bandeja do Windows e o painel abre em `http://127.0.0.1:8765`.
- Para rodar sem ícone de bandeja (ex: terminal/automação): `python app.py --no-tray --no-browser`

## Testes

```bash
pytest
```
