"""Detecção dos formatos binários aceitos pelo MVP."""

from __future__ import annotations

from dataclasses import dataclass

from condominio.dominio.excecoes import ValidacaoErro


@dataclass(frozen=True, slots=True)
class FormatoDetectado:
    mime_type: str
    extensoes_compativeis: frozenset[str]


def detectar_formato(cabecalho: bytes) -> FormatoDetectado:
    """Identifica o formato pelo conteúdo, sem confiar no nome ou MIME informado."""

    if not isinstance(cabecalho, bytes):
        raise ValidacaoErro("O conteúdo do arquivo deve ser binário.")
    if cabecalho.startswith(b"%PDF-"):
        return FormatoDetectado("application/pdf", frozenset({".pdf"}))
    if cabecalho.startswith(b"\xff\xd8\xff"):
        return FormatoDetectado(
            "image/jpeg", frozenset({".jpg", ".jpeg"})
        )
    if cabecalho.startswith(b"\x89PNG\r\n\x1a\n"):
        return FormatoDetectado("image/png", frozenset({".png"}))
    if (
        len(cabecalho) >= 12
        and cabecalho[:4] == b"RIFF"
        and cabecalho[8:12] == b"WEBP"
    ):
        return FormatoDetectado("image/webp", frozenset({".webp"}))
    raise ValidacaoErro("O conteúdo do arquivo possui formato não suportado.")


__all__ = ["FormatoDetectado", "detectar_formato"]
