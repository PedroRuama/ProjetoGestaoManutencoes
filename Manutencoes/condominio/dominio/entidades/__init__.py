"""Entidades e agregados do módulo de manutenção."""

from condominio.dominio.entidades.chamado import Chamado, FotoChamado
from condominio.dominio.entidades.documento import Documento
from condominio.dominio.entidades.manutencao import Manutencao
from condominio.dominio.entidades.votacao import OpcaoVotacao, Votacao, Voto

__all__ = [
    "Chamado",
    "Documento",
    "FotoChamado",
    "Manutencao",
    "OpcaoVotacao",
    "Votacao",
    "Voto",
]
