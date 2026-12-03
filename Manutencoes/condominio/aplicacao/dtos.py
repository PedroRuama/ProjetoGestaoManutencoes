"""Contratos imutáveis da camada de aplicação."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import BinaryIO

from condominio.dominio import (
    ArquivoEntrada,
    StatusManutencao,
    StatusVotacao,
    TipoDocumento,
    ValidacaoErro,
)


@dataclass(frozen=True, slots=True)
class Ator:
    id_usuario: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.id_usuario, int)
            or isinstance(self.id_usuario, bool)
            or self.id_usuario <= 0
        ):
            raise ValidacaoErro("Usuário demonstrativo inválido.")


@dataclass(frozen=True, slots=True)
class UsuarioDemonstrativo:
    id_usuario: int
    nome: str
    papel: str


@dataclass(frozen=True, slots=True)
class CadastroManutencaoEntrada:
    titulo: str
    tipo: str
    data_prevista: date
    descricao: str
    prazo_estimado: date


@dataclass(frozen=True, slots=True)
class AnexoDocumentoEntrada:
    tipo_documento: TipoDocumento
    arquivo: ArquivoEntrada
    publico: bool


@dataclass(frozen=True, slots=True)
class ChamadoMudancaEntrada:
    localizacao: str
    descricao: str
    fotos: tuple[ArquivoEntrada, ...]


@dataclass(frozen=True, slots=True)
class VotacaoPrioridadeEntrada:
    ids_manutencao: tuple[int, ...]
    data_fim: datetime


@dataclass(frozen=True, slots=True)
class DocumentoResumo:
    id_documento: int
    tipo_documento: TipoDocumento
    nome_original: str
    mime_type: str
    tamanho_bytes: int
    publico: bool


@dataclass(frozen=True, slots=True)
class ManutencaoResumo:
    id_manutencao: int
    titulo: str
    status: StatusManutencao
    data_prevista: date
    prazo_estimado: date


@dataclass(frozen=True, slots=True)
class ManutencaoDetalhe:
    id_manutencao: int
    titulo: str
    tipo: str
    data_prevista: date
    descricao: str
    status: StatusManutencao
    prazo_estimado: date
    documentos: tuple[DocumentoResumo, ...]


@dataclass(frozen=True, slots=True)
class DocumentoDownload:
    nome_original: str
    mime_type: str
    tamanho_bytes: int
    conteudo: BinaryIO


@dataclass(frozen=True, slots=True)
class ChamadoCriado:
    id_chamado: int
    protocolo: str


@dataclass(frozen=True, slots=True)
class OpcaoVotacaoResumo:
    id_opcao: int
    id_manutencao: int
    titulo_manutencao: str


@dataclass(frozen=True, slots=True)
class VotacaoResumo:
    id_votacao: int
    data_inicio: datetime
    data_fim: datetime
    status: StatusVotacao


@dataclass(frozen=True, slots=True)
class VotacaoDetalhe:
    id_votacao: int
    data_inicio: datetime
    data_fim: datetime
    status: StatusVotacao
    opcoes: tuple[OpcaoVotacaoResumo, ...]
    resultado: Mapping[int, int] | None
    id_opcao_votada: int | None


@dataclass(frozen=True, slots=True)
class VotoRegistrado:
    id_voto: int
    id_votacao: int
    id_opcao: int
    id_morador: int
    votado_em: datetime
