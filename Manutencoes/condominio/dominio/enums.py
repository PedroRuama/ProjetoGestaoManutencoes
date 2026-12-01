"""Valores controlados utilizados pelas entidades do domínio."""

from enum import Enum


class StatusManutencao(str, Enum):
    AGENDADA = "AGENDADA"
    EM_ANDAMENTO = "EM_ANDAMENTO"
    ATRASADA = "ATRASADA"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"


class StatusChamado(str, Enum):
    ABERTO = "ABERTO"


class StatusVotacao(str, Enum):
    AGENDADA = "AGENDADA"
    ABERTA = "ABERTA"
    ENCERRADA = "ENCERRADA"


class TipoDocumento(str, Enum):
    ORCAMENTO = "ORCAMENTO"
    NOTA_FISCAL = "NOTA_FISCAL"
