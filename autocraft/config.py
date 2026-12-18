"""Configuração e regras padrão do OrganizadorAutoCraft."""

from __future__ import annotations

import json
import os
from pathlib import Path
from pydantic import BaseModel, Field


def default_data_dir() -> Path:
    """Retorna o diretório de dados persistentes do usuário (~/.autocraft)."""
    env_dir = os.environ.get("AUTOCRAFT_DATA_DIR")
    if env_dir:
        path = Path(env_dir)
    else:
        path = Path.home() / ".autocraft"
    path.mkdir(parents=True, exist_ok=True)
    return path


def default_watched_folders() -> list[str]:
    """Pastas padrão monitoradas: Downloads e Desktop do usuário."""
    home = Path.home()
    candidates = [home / "Downloads", home / "Desktop"]
    return [str(p) for p in candidates if p.exists()]


class ClassificationRule(BaseModel):
    """Regra de classificação por extensão e/ou palavras-chave."""

    id: str
    category: str
    extensions: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    priority: int = 50
    enabled: bool = True


def default_rules() -> list[ClassificationRule]:
    """Conjunto padrão de regras ordenadas por especificidade."""
    return [
        ClassificationRule(
            id="boletos",
            category="Boletos",
            extensions=[".pdf"],
            keywords=[
                "boleto",
                "linha digitável",
                "linha digitavel",
                "nosso número",
                "nosso numero",
                "ficha de compensação",
                "ficha de compensacao",
                "código de barras",
                "codigo de barras",
                "vencimento",
                "beneficiário",
                "beneficiario",
                "sacado",
                "pix copia e cola",
                "fatura",
            ],
            priority=100,
        ),
        ClassificationRule(
            id="notas-fiscais",
            category="Notas Fiscais",
            extensions=[".pdf", ".xml"],
            keywords=[
                "nota fiscal",
                "nf-e",
                "nfe",
                "nfs-e",
                "nfse",
                "danfe",
                "chave de acesso",
                "cnpj",
                "icms",
                "issqn",
                "recibo provisório",
                "comprovante fiscal",
            ],
            priority=95,
        ),
        ClassificationRule(
            id="instaladores",
            category="Instaladores",
            extensions=[".exe", ".msi", ".msix", ".dmg", ".pkg", ".deb", ".rpm", ".appimage"],
            keywords=["setup", "installer", "instalador"],
            priority=80,
        ),
        ClassificationRule(
            id="compactados",
            category="Compactados",
            extensions=[".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"],
            keywords=[],
            priority=70,
        ),
        ClassificationRule(
            id="planilhas",
            category="Planilhas",
            extensions=[".xlsx", ".xls", ".csv", ".ods"],
            keywords=[],
            priority=60,
        ),
        ClassificationRule(
            id="imagens",
            category="Imagens",
            extensions=[".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp", ".heic"],
            keywords=[],
            priority=50,
        ),
        ClassificationRule(
            id="videos",
            category="Vídeos",
            extensions=[".mp4", ".mkv", ".avi", ".mov", ".webm"],
            keywords=[],
            priority=45,
        ),
        ClassificationRule(
            id="audios",
            category="Áudios",
            extensions=[".mp3", ".wav", ".ogg", ".flac", ".m4a"],
            keywords=[],
            priority=40,
        ),
        ClassificationRule(
            id="documentos",
            category="Documentos",
            extensions=[".pdf", ".docx", ".doc", ".txt", ".md", ".rtf", ".odt", ".pptx", ".ppt"],
            keywords=[],
            priority=10,
        ),
    ]


class AppConfig(BaseModel):
    """Configuração principal persistida em JSON."""

    watched_folders: list[str] = Field(default_factory=default_watched_folders)
    rules: list[ClassificationRule] = Field(default_factory=default_rules)
    dry_run: bool = False
    auto_watch: bool = True
    ai_enabled: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ignore_extensions: list[str] = Field(
        default_factory=lambda: [".crdownload", ".part", ".tmp", ".download", ".ini", ".lnk"]
    )
    port: int = 8765

    def effective_api_key(self) -> str:
        """Retorna a chave Gemini configurada ou da variável de ambiente."""
        return (self.gemini_api_key or os.environ.get("GEMINI_API_KEY", "")).strip()


def load_config(config_path: Path | None = None) -> AppConfig:
    """Carrega config.json ou cria com valores padrão."""
    path = config_path or (default_data_dir() / "config.json")
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return AppConfig.model_validate(data)
    cfg = AppConfig()
    save_config(cfg, path)
    return cfg


def save_config(cfg: AppConfig, config_path: Path | None = None) -> Path:
    """Salva config.json formatado."""
    path = config_path or (default_data_dir() / "config.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
    return path
