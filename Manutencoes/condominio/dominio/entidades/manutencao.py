"""Agregado do cronograma de manutenção."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from condominio.dominio.entidades.documento import Documento
from condominio.dominio.enums import StatusManutencao
from condominio.dominio.excecoes import ConflitoErro, ValidacaoErro


def _texto_obrigatorio(valor: str, campo: str) -> str:
    if not isinstance(valor, str):
        raise ValidacaoErro(f"{campo} deve ser um texto.")
    normalizado = valor.strip()
    if not normalizado:
        raise ValidacaoErro(f"{campo} é obrigatório.")
    return normalizado


@dataclass(slots=True)
class Manutencao:
    id_manutencao: int | None
    titulo: str
    tipo: str
    data_prevista: date
    descricao: str
    status: StatusManutencao
    prazo_estimado: date
    criado_por: int
    _documentos: list[Documento] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        if self.id_manutencao is not None and (
            not isinstance(self.id_manutencao, int)
            or isinstance(self.id_manutencao, bool)
            or self.id_manutencao <= 0
        ):
            raise ValidacaoErro("O ID da manutenção deve ser positivo.")
        if (
            not isinstance(self.criado_por, int)
            or isinstance(self.criado_por, bool)
            or self.criado_por <= 0
        ):
            raise ValidacaoErro("O autor da manutenção deve ser válido.")
        self.titulo = _texto_obrigatorio(self.titulo, "Título")
        self.tipo = _texto_obrigatorio(self.tipo, "Tipo")
        self.descricao = _texto_obrigatorio(self.descricao, "Descrição")
        if not isinstance(self.status, StatusManutencao):
            raise ValidacaoErro("Status de manutenção inválido.")
        self._documentos = list(self._documentos)
        self.validar_cronograma()

    @classmethod
    def criar(
        cls,
        *,
        titulo: str,
        tipo: str,
        data_prevista: date,
        descricao: str,
        prazo_estimado: date,
        criado_por: int,
        hoje: date | None = None,
    ) -> Manutencao:
        data_atual = hoje or date.today()
        if type(data_atual) is not date:
            raise ValidacaoErro("A data atual deve ser uma data válida.")
        if type(data_prevista) is not date:
            raise ValidacaoErro("Data prevista inválida.")
        if data_prevista < data_atual:
            raise ValidacaoErro("Não é permitido agendar manutenção no passado.")
        return cls(
            id_manutencao=None,
            titulo=titulo,
            tipo=tipo,
            data_prevista=data_prevista,
            descricao=descricao,
            status=StatusManutencao.AGENDADA,
            prazo_estimado=prazo_estimado,
            criado_por=criado_por,
        )

    @property
    def documentos(self) -> tuple[Documento, ...]:
        return tuple(self._documentos)

    def validar_cronograma(self) -> None:
        if type(self.data_prevista) is not date:
            raise ValidacaoErro("Data prevista inválida.")
        if type(self.prazo_estimado) is not date:
            raise ValidacaoErro("Prazo estimado inválido.")
        if self.prazo_estimado < self.data_prevista:
            raise ValidacaoErro(
                "O prazo estimado não pode ser anterior à data prevista."
            )

    def esta_visivel_no_acompanhamento(self) -> bool:
        return self.status in {
            StatusManutencao.AGENDADA,
            StatusManutencao.EM_ANDAMENTO,
            StatusManutencao.ATRASADA,
        }

    def adicionar_documento(self, documento: Documento) -> None:
        if not isinstance(documento, Documento):
            raise ValidacaoErro("Documento inválido.")
        if (
            documento.id_manutencao is not None
            and documento.id_manutencao != self.id_manutencao
        ):
            raise ValidacaoErro("O documento pertence a outra manutenção.")
        if documento in self._documentos or any(
            documento.id_documento is not None
            and item.id_documento == documento.id_documento
            for item in self._documentos
        ):
            raise ConflitoErro("O documento já está vinculado à manutenção.")
        self._documentos.append(documento)
