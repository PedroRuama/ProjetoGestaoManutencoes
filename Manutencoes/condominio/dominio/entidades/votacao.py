"""Agregado de votação para priorização de manutenções."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType

from condominio.dominio.enums import StatusVotacao
from condominio.dominio.excecoes import (
    ConflitoErro,
    ValidacaoErro,
    VotacaoEncerradaErro,
)


def _validar_id(valor: int | None, campo: str, *, opcional: bool = False) -> None:
    if valor is None and opcional:
        return
    if not isinstance(valor, int) or isinstance(valor, bool) or valor <= 0:
        raise ValidacaoErro(f"{campo} deve ser um inteiro positivo.")


def _validar_datetime(valor: datetime, campo: str) -> None:
    if (
        not isinstance(valor, datetime)
        or valor.tzinfo is None
        or valor.utcoffset() is None
    ):
        raise ValidacaoErro(f"{campo} deve possuir timezone.")


@dataclass(slots=True)
class OpcaoVotacao:
    id_opcao: int | None
    id_votacao: int | None
    id_manutencao: int

    def __post_init__(self) -> None:
        _validar_id(self.id_opcao, "ID da opção", opcional=True)
        _validar_id(self.id_votacao, "ID da votação", opcional=True)
        _validar_id(self.id_manutencao, "ID da manutenção")


@dataclass(slots=True)
class Voto:
    id_voto: int | None
    id_votacao: int
    id_opcao: int
    id_morador: int
    votado_em: datetime

    def __post_init__(self) -> None:
        _validar_id(self.id_voto, "ID do voto", opcional=True)
        _validar_id(self.id_votacao, "ID da votação")
        _validar_id(self.id_opcao, "ID da opção")
        _validar_id(self.id_morador, "ID do morador")
        _validar_datetime(self.votado_em, "Data do voto")


@dataclass(slots=True)
class Votacao:
    id_votacao: int | None
    data_inicio: datetime
    data_fim: datetime
    criado_por: int
    _opcoes: list[OpcaoVotacao] = field(default_factory=list, repr=False)
    _votos: list[Voto] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        _validar_id(self.id_votacao, "ID da votação", opcional=True)
        _validar_id(self.criado_por, "ID do criador")
        _validar_datetime(self.data_inicio, "Data de início")
        _validar_datetime(self.data_fim, "Data de fim")
        if self.data_fim <= self.data_inicio:
            raise ValidacaoErro("A data final deve ser posterior à data inicial.")
        self._opcoes = list(self._opcoes)
        self._votos = list(self._votos)
        self.validar_opcoes()
        self._validar_votos_existentes()

    @classmethod
    def criar(
        cls,
        *,
        opcoes: Sequence[OpcaoVotacao],
        data_inicio: datetime,
        data_fim: datetime,
        criado_por: int,
        agora: datetime,
    ) -> Votacao:
        _validar_datetime(agora, "Data atual")
        _validar_datetime(data_inicio, "Data de início")
        _validar_datetime(data_fim, "Data de fim")
        if data_fim <= agora:
            raise ValidacaoErro("A data final da votação deve estar no futuro.")
        return cls(
            id_votacao=None,
            data_inicio=data_inicio,
            data_fim=data_fim,
            criado_por=criado_por,
            _opcoes=list(opcoes),
        )

    @property
    def opcoes(self) -> tuple[OpcaoVotacao, ...]:
        return tuple(self._opcoes)

    @property
    def votos(self) -> tuple[Voto, ...]:
        return tuple(self._votos)

    def validar_opcoes(self) -> None:
        if len(self._opcoes) < 2:
            raise ValidacaoErro("A votação deve possuir ao menos duas opções.")
        ids_manutencao: set[int] = set()
        ids_opcao: set[int] = set()
        for opcao in self._opcoes:
            if not isinstance(opcao, OpcaoVotacao):
                raise ValidacaoErro("Opção de votação inválida.")
            if opcao.id_manutencao in ids_manutencao:
                raise ValidacaoErro("As opções devem representar manutenções distintas.")
            ids_manutencao.add(opcao.id_manutencao)
            if opcao.id_opcao is not None:
                if opcao.id_opcao in ids_opcao:
                    raise ValidacaoErro("O ID da opção está duplicado.")
                ids_opcao.add(opcao.id_opcao)
            if (
                opcao.id_votacao is not None
                and opcao.id_votacao != self.id_votacao
            ):
                raise ValidacaoErro("A opção pertence a outra votação.")

    def status(self, agora: datetime) -> StatusVotacao:
        _validar_datetime(agora, "Data atual")
        if agora < self.data_inicio:
            return StatusVotacao.AGENDADA
        if agora < self.data_fim:
            return StatusVotacao.ABERTA
        return StatusVotacao.ENCERRADA

    def esta_aberta(self, agora: datetime) -> bool:
        return self.status(agora) is StatusVotacao.ABERTA

    def esta_encerrada(self, agora: datetime) -> bool:
        return self.status(agora) is StatusVotacao.ENCERRADA

    def registrar_voto(
        self,
        *,
        opcao: OpcaoVotacao,
        id_morador: int,
        agora: datetime,
    ) -> Voto:
        if not self.esta_aberta(agora):
            raise VotacaoEncerradaErro("A votação não está aberta para votos.")
        _validar_id(self.id_votacao, "ID da votação")
        _validar_id(id_morador, "ID do morador")
        if opcao.id_opcao is None or not any(
            item.id_opcao == opcao.id_opcao for item in self._opcoes
        ):
            raise ValidacaoErro("A opção não pertence à votação.")
        if opcao.id_votacao is not None and opcao.id_votacao != self.id_votacao:
            raise ValidacaoErro("A opção não pertence à votação.")
        if any(voto.id_morador == id_morador for voto in self._votos):
            raise ConflitoErro("O morador já votou nesta votação.")
        voto = Voto(
            id_voto=None,
            id_votacao=self.id_votacao,
            id_opcao=opcao.id_opcao,
            id_morador=id_morador,
            votado_em=agora,
        )
        self._votos.append(voto)
        return voto

    def computar_resultado(self, agora: datetime) -> Mapping[int, int]:
        if not self.esta_encerrada(agora):
            raise ConflitoErro("O resultado só é público após o encerramento.")
        return self.contar_votos()

    def contar_votos(self) -> Mapping[int, int]:
        """Retorna a quantidade atual de votos por opção."""
        if any(opcao.id_opcao is None for opcao in self._opcoes):
            raise ValidacaoErro("As opções devem estar persistidas para gerar o resultado.")
        resultado = {opcao.id_opcao: 0 for opcao in self._opcoes}
        for voto in self._votos:
            if voto.id_opcao not in resultado:
                raise ValidacaoErro("Existe voto associado a uma opção inválida.")
            resultado[voto.id_opcao] += 1
        return MappingProxyType(resultado)

    def _validar_votos_existentes(self) -> None:
        moradores: set[int] = set()
        ids_opcoes = {
            opcao.id_opcao for opcao in self._opcoes if opcao.id_opcao is not None
        }
        for voto in self._votos:
            if not isinstance(voto, Voto):
                raise ValidacaoErro("Voto inválido.")
            if self.id_votacao is None or voto.id_votacao != self.id_votacao:
                raise ValidacaoErro("O voto pertence a outra votação.")
            if voto.id_opcao not in ids_opcoes:
                raise ValidacaoErro("O voto referencia uma opção inválida.")
            if voto.id_morador in moradores:
                raise ConflitoErro("Há mais de um voto do mesmo morador.")
            moradores.add(voto.id_morador)
