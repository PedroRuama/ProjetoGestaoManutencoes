"""Documento vinculado a uma manutenção."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from condominio.dominio.contratos.armazenamento import PoliticaUpload
from condominio.dominio.enums import TipoDocumento
from condominio.dominio.excecoes import ValidacaoErro


def _texto_obrigatorio(valor: str, campo: str) -> str:
    if not isinstance(valor, str):
        raise ValidacaoErro(f"{campo} deve ser um texto.")
    normalizado = valor.strip()
    if not normalizado:
        raise ValidacaoErro(f"{campo} é obrigatório.")
    return normalizado


def _validar_datetime(valor: datetime, campo: str) -> None:
    if (
        not isinstance(valor, datetime)
        or valor.tzinfo is None
        or valor.utcoffset() is None
    ):
        raise ValidacaoErro(f"{campo} deve possuir timezone.")


def _nome_opaco(valor: str, campo: str) -> str:
    nome = _texto_obrigatorio(valor, campo)
    if "/" in nome or "\\" in nome or nome in {".", ".."}:
        raise ValidacaoErro(f"{campo} não pode conter um caminho de arquivo.")
    return nome


@dataclass(slots=True)
class Documento:
    id_documento: int | None
    id_manutencao: int | None
    tipo_documento: TipoDocumento
    nome_original: str
    nome_armazenado: str
    mime_type: str
    extensao: str
    tamanho_bytes: int
    publico: bool
    criado_em: datetime

    def __post_init__(self) -> None:
        if self.id_documento is not None and (
            not isinstance(self.id_documento, int)
            or isinstance(self.id_documento, bool)
            or self.id_documento <= 0
        ):
            raise ValidacaoErro("O ID do documento deve ser positivo.")
        if self.id_manutencao is not None and (
            not isinstance(self.id_manutencao, int)
            or isinstance(self.id_manutencao, bool)
            or self.id_manutencao <= 0
        ):
            raise ValidacaoErro("O ID da manutenção deve ser positivo.")
        if not isinstance(self.tipo_documento, TipoDocumento):
            raise ValidacaoErro(
                "Tipo do documento deve ser ORCAMENTO ou NOTA_FISCAL."
            )
        self.nome_original = _nome_opaco(self.nome_original, "Nome original")
        self.nome_armazenado = _nome_opaco(
            self.nome_armazenado, "Nome armazenado"
        )
        self.mime_type = _texto_obrigatorio(self.mime_type, "MIME type").lower()
        if not isinstance(self.extensao, str):
            raise ValidacaoErro("Extensão deve ser um texto.")
        self.extensao = self.extensao.strip().lower()
        if self.extensao and not self.extensao.startswith("."):
            self.extensao = f".{self.extensao}"
        if not self.extensao:
            raise ValidacaoErro("Extensão é obrigatória.")
        if self.tamanho_bytes <= 0:
            raise ValidacaoErro("O documento não pode estar vazio.")
        if not isinstance(self.publico, bool):
            raise ValidacaoErro("A visibilidade do documento deve ser booleana.")
        _validar_datetime(self.criado_em, "Data de criação")

    @classmethod
    def criar_metadados(
        cls,
        *,
        id_manutencao: int | None,
        tipo_documento: TipoDocumento,
        nome_original: str,
        nome_armazenado: str,
        mime_type: str,
        extensao: str,
        tamanho_bytes: int,
        publico: bool,
        criado_em: datetime,
        politica: PoliticaUpload,
    ) -> Documento:
        documento = cls(
            id_documento=None,
            id_manutencao=id_manutencao,
            tipo_documento=tipo_documento,
            nome_original=nome_original,
            nome_armazenado=nome_armazenado,
            mime_type=mime_type,
            extensao=extensao,
            tamanho_bytes=tamanho_bytes,
            publico=publico,
            criado_em=criado_em,
        )
        documento.validar_upload(politica)
        return documento

    def validar_upload(self, politica: PoliticaUpload) -> None:
        if not politica.permite(
            mime_type=self.mime_type,
            extensao=self.extensao,
            tamanho_bytes=self.tamanho_bytes,
        ):
            raise ValidacaoErro("O documento não respeita a política de upload.")

    def eh_publico(self) -> bool:
        return self.publico
