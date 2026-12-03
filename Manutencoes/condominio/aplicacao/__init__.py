"""Camada de aplicação: casos de uso e Facade do condomínio."""

# ControladorCondominio será implementado no Passo 5 do plano.
"""API pública da camada de aplicação."""

from condominio.aplicacao.controlador_condominio import ControladorCondominio
from condominio.aplicacao.dtos import (
    AnexoDocumentoEntrada,
    Ator,
    CadastroManutencaoEntrada,
    ChamadoCriado,
    ChamadoMudancaEntrada,
    DocumentoDownload,
    DocumentoResumo,
    FotoChamadoDownload,
    FotoChamadoResumo,
    FiltroReportes,
    ManutencaoDetalhe,
    ManutencaoResumo,
    OpcaoVotacaoResumo,
    PaginaReportes,
    ReporteDetalhe,
    ReporteResumo,
    VotacaoDetalhe,
    VotacaoPrioridadeEntrada,
    VotacaoResumo,
    VotoRegistrado,
    UsuarioDemonstrativo,
)

__all__ = [
    "AnexoDocumentoEntrada",
    "Ator",
    "CadastroManutencaoEntrada",
    "ChamadoCriado",
    "ChamadoMudancaEntrada",
    "ControladorCondominio",
    "DocumentoDownload",
    "DocumentoResumo",
    "FotoChamadoDownload",
    "FotoChamadoResumo",
    "FiltroReportes",
    "ManutencaoDetalhe",
    "ManutencaoResumo",
    "OpcaoVotacaoResumo",
    "PaginaReportes",
    "ReporteDetalhe",
    "ReporteResumo",
    "VotacaoDetalhe",
    "VotacaoPrioridadeEntrada",
    "VotacaoResumo",
    "VotoRegistrado",
    "UsuarioDemonstrativo",
]
