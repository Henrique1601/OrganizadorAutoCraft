"""Testes do motor de classificação local e fallback Gemini."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from autocraft.classifier import classify_file
from autocraft.config import AppConfig


def test_classify_boleto_by_content(tmp_path: Path) -> None:
    pdf = tmp_path / "documento_qualquer.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    cfg = AppConfig(watched_folders=[str(tmp_path)], ai_enabled=False)

    res = classify_file(pdf, cfg, text_override="Linha digitável: 23793.38128 Vencimento 20/12/2026")
    assert res.category == "Boletos"
    assert res.method == "rule"
    assert res.confidence >= 0.9


def test_classify_nota_fiscal_by_filename(tmp_path: Path) -> None:
    xml = tmp_path / "DANFE_Nota_Fiscal_123.xml"
    xml.write_text("<xml/>", encoding="utf-8")
    cfg = AppConfig(watched_folders=[str(tmp_path)])

    res = classify_file(xml, cfg, text_override="")
    assert res.category == "Notas Fiscais"
    assert res.method == "rule"


def test_classify_installer_by_extension(tmp_path: Path) -> None:
    exe = tmp_path / "vscode_setup.exe"
    exe.write_bytes(b"MZ")
    cfg = AppConfig(watched_folders=[str(tmp_path)])

    res = classify_file(exe, cfg, text_override="")
    assert res.category == "Instaladores"


def test_classify_ai_fallback_on_generic_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "scan_001.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    cfg = AppConfig(
        watched_folders=[str(tmp_path)],
        ai_enabled=True,
        gemini_api_key="fake-key",
    )

    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": '{"category": "Boletos", "reason": "Cobrança bancária identificada", "confidence": 0.91}'
                        }
                    ]
                }
            }
        ]
    }

    with patch("autocraft.classifier.httpx.post", return_value=mock_resp):
        res = classify_file(pdf, cfg, text_override="Texto genérico sem palavra chave exata")

    assert res.category == "Boletos"
    assert res.method == "ai"
    assert res.confidence == 0.91
