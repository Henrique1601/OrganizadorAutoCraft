"""Motor de classificação híbrido: regras locais determinísticas + fallback Gemini tipado."""

from __future__ import annotations

import json
from pathlib import Path
import httpx
from pydantic import BaseModel, Field

from autocraft.config import AppConfig, ClassificationRule
from autocraft.extractor import extract_text


class ClassificationResult(BaseModel):
    """Resultado tipado de classificação (TypeSafe AI + regras locais)."""

    category: str
    reason: str
    confidence: float = Field(ge=0.0, le=1.0)
    method: str  # "rule" | "ai"


class _GeminiSchema(BaseModel):
    category: str
    reason: str
    confidence: float = Field(ge=0.0, le=1.0)


def classify_file(file_path: Path, cfg: AppConfig, text_override: str | None = None) -> ClassificationResult:
    """Classifica um arquivo usando regras locais e, se ambíguo, IA opcional."""
    ext = file_path.suffix.lower()
    name_lower = file_path.name.lower()
    extracted = text_override if text_override is not None else extract_text(file_path)
    text_lower = extracted.lower()

    enabled_rules = sorted(
        (r for r in cfg.rules if r.enabled),
        key=lambda r: r.priority,
        reverse=True,
    )

    fallback_match: ClassificationResult | None = None

    for rule in enabled_rules:
        ext_ok = not rule.extensions or ext in [e.lower() for e in rule.extensions]
        if not ext_ok:
            continue

        if rule.keywords:
            matched_kw = _find_keyword(rule.keywords, name_lower, text_lower)
            if matched_kw:
                source = "nome" if matched_kw in name_lower else "conteúdo"
                return ClassificationResult(
                    category=rule.category,
                    reason=f"Palavra-chave '{matched_kw}' encontrada no {source}",
                    confidence=0.95 if source == "conteúdo" else 0.90,
                    method="rule",
                )
        elif fallback_match is None:
            # Regra genérica por extensão (ex: Documentos, Imagens, Instaladores)
            conf = 0.70 if ext == ".pdf" else 0.85
            fallback_match = ClassificationResult(
                category=rule.category,
                reason=f"Extensão '{ext or 'sem extensão'}' associada a {rule.category}",
                confidence=conf,
                method="rule",
            )

    # Se o match local foi genérico (baixa confiança, ex: PDF sem palavra-chave) e IA está ativa
    if cfg.ai_enabled and cfg.effective_api_key() and (fallback_match is None or fallback_match.confidence < 0.80):
        ai_res = _classify_with_gemini(file_path.name, ext, extracted, enabled_rules, cfg)
        if ai_res is not None:
            return ai_res

    if fallback_match is not None:
        return fallback_match

    return ClassificationResult(
        category="Outros",
        reason="Nenhuma regra específica correspondente",
        confidence=0.50,
        method="rule",
    )


def _find_keyword(keywords: list[str], name_lower: str, text_lower: str) -> str | None:
    for kw in keywords:
        k = kw.lower().strip()
        if k and (k in name_lower or k in text_lower):
            return kw
    return None


def _classify_with_gemini(
    filename: str,
    ext: str,
    extracted_text: str,
    rules: list[ClassificationRule],
    cfg: AppConfig,
) -> ClassificationResult | None:
    categories = list(dict.fromkeys([r.category for r in rules] + ["Outros"]))
    api_key = cfg.effective_api_key()
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{cfg.gemini_model}:generateContent?key={api_key}"
    )

    prompt = (
        "Classifique o arquivo abaixo em exatamente UMA das categorias permitidas.\n"
        f"Categorias permitidas: {', '.join(categories)}\n"
        f"Nome do arquivo: {filename}\n"
        f"Extensão: {ext}\n"
        f"Trecho do conteúdo:\n{extracted_text[:1500] or '(sem texto extraído)'}"
    )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "category": {"type": "STRING", "enum": categories},
                    "reason": {"type": "STRING"},
                    "confidence": {"type": "NUMBER"},
                },
                "required": ["category", "reason", "confidence"],
            },
        },
    }

    try:
        resp = httpx.post(url, json=payload, timeout=12.0)
        resp.raise_for_status()
        data = resp.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = _GeminiSchema.model_validate(json.loads(raw_text))
        return ClassificationResult(
            category=parsed.category,
            reason=f"IA Gemini: {parsed.reason}",
            confidence=parsed.confidence,
            method="ai",
        )
    except Exception:
        return None
