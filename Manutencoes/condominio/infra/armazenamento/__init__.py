"""Composição dos armazenamentos privados de documentos e fotos."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from condominio.dominio.contratos.armazenamento import (
    ArmazenamentoArquivo,
    PoliticaUpload,
)
from condominio.infra.armazenamento.detector import (
    FormatoDetectado,
    detectar_formato,
)
from condominio.infra.armazenamento.local import ArmazenamentoLocal


@dataclass(frozen=True, slots=True)
class Armazenamentos:
    documentos: ArmazenamentoArquivo
    fotos: ArmazenamentoArquivo
    politica_documentos: PoliticaUpload
    politica_fotos: PoliticaUpload


def criar_armazenamentos(config: Mapping[str, Any]) -> Armazenamentos:
    raiz = Path(config["UPLOAD_ROOT"])
    politica_documento = PoliticaUpload(
        mime_types_permitidos=frozenset(
            {"application/pdf", "image/jpeg", "image/png"}
        ),
        extensoes_permitidas=frozenset(
            {".pdf", ".jpg", ".jpeg", ".png"}
        ),
        tamanho_maximo_bytes=config["MAX_DOCUMENT_SIZE"],
    )
    politica_foto = PoliticaUpload(
        mime_types_permitidos=frozenset(
            {"image/jpeg", "image/png", "image/webp"}
        ),
        extensoes_permitidas=frozenset(
            {".jpg", ".jpeg", ".png", ".webp"}
        ),
        tamanho_maximo_bytes=config["MAX_PHOTO_SIZE"],
    )
    return Armazenamentos(
        documentos=ArmazenamentoLocal(
            raiz / "documentos", politica_documento
        ),
        fotos=ArmazenamentoLocal(raiz / "fotos", politica_foto),
        politica_documentos=politica_documento,
        politica_fotos=politica_foto,
    )


__all__ = [
    "ArmazenamentoLocal",
    "Armazenamentos",
    "FormatoDetectado",
    "criar_armazenamentos",
    "detectar_formato",
]
