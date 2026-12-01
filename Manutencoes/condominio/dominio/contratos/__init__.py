"""Portas oferecidas pelo domínio aos adaptadores de infraestrutura."""

from condominio.dominio.contratos.armazenamento import (
    ArquivoArmazenado,
    ArquivoEntrada,
    ArmazenamentoArquivo,
    PoliticaUpload,
)

__all__ = [
    "ArquivoArmazenado",
    "ArquivoEntrada",
    "ArmazenamentoArquivo",
    "PoliticaUpload",
]
