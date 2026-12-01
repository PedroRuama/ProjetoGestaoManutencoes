"""Valores controlados utilizados pelas entidades do domínio."""

from enum import Enum


class StatusManutencao(str, Enum):
    PROGRAMADA = "PROGRAMADA"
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
