"""Agregado do reporte de necessidade de mudança."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from condominio.dominio.contratos.armazenamento import PoliticaUpload
from condominio.dominio.enums import StatusChamado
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
class FotoChamado:
    id_foto: int | None
    id_chamado: int | None
    nome_original: str
    nome_armazenado: str
    mime_type: str
    extensao: str
    tamanho_bytes: int
    criado_em: datetime

    def __post_init__(self) -> None:
        if self.id_foto is not None and (
            not isinstance(self.id_foto, int)
            or isinstance(self.id_foto, bool)
            or self.id_foto <= 0
        ):
            raise ValidacaoErro("O ID da foto deve ser positivo.")
        if self.id_chamado is not None and (
            not isinstance(self.id_chamado, int)
            or isinstance(self.id_chamado, bool)
            or self.id_chamado <= 0
        ):
            raise ValidacaoErro("O ID do chamado deve ser positivo.")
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
            raise ValidacaoErro("A foto não pode estar vazia.")
        _validar_datetime(self.criado_em, "Data de criação")

    @classmethod
    def criar_metadados(
        cls,
        *,
        id_chamado: int | None,
        nome_original: str,
        nome_armazenado: str,
        mime_type: str,
        extensao: str,
        tamanho_bytes: int,
        criado_em: datetime,
        politica: PoliticaUpload,
    ) -> FotoChamado:
        foto = cls(
            id_foto=None,
            id_chamado=id_chamado,
            nome_original=nome_original,
            nome_armazenado=nome_armazenado,
            mime_type=mime_type,
            extensao=extensao,
            tamanho_bytes=tamanho_bytes,
            criado_em=criado_em,
        )
        foto.validar_upload(politica)
        return foto

    def validar_upload(self, politica: PoliticaUpload) -> None:
        if not politica.permite(
            mime_type=self.mime_type,
            extensao=self.extensao,
            tamanho_bytes=self.tamanho_bytes,
        ):
            raise ValidacaoErro("A foto não respeita a política de upload.")


@dataclass(slots=True)
class Chamado:
    id_chamado: int | None
    id_morador: int
    protocolo: str
    localizacao: str
    descricao: str
    status: StatusChamado
    criado_em: datetime
    _fotos: list[FotoChamado] = field(default_factory=list, repr=False)
    _maximo_fotos: int = field(default=5, repr=False)

    def __post_init__(self) -> None:
        if self.id_chamado is not None and (
            not isinstance(self.id_chamado, int)
            or isinstance(self.id_chamado, bool)
            or self.id_chamado <= 0
        ):
            raise ValidacaoErro("O ID do chamado deve ser positivo.")
        if (
            not isinstance(self.id_morador, int)
            or isinstance(self.id_morador, bool)
            or self.id_morador <= 0
        ):
            raise ValidacaoErro("O morador deve ser válido.")
        self.protocolo = _texto_obrigatorio(self.protocolo, "Protocolo")
        self.localizacao = _texto_obrigatorio(self.localizacao, "Localização")
        if not isinstance(self.descricao, str):
            raise ValidacaoErro("Descrição deve ser um texto.")
        self.descricao = self.descricao.strip()
        if not isinstance(self.status, StatusChamado):
            raise ValidacaoErro("Status de chamado inválido.")
        _validar_datetime(self.criado_em, "Data de criação")
        self._fotos = list(self._fotos)
        self.validar_descricao()
        self._validar_fotos()

    @classmethod
    def abrir(
        cls,
        *,
        id_morador: int,
        localizacao: str,
        descricao: str,
        fotos: Sequence[FotoChamado],
        criado_em: datetime,
        gerar_identificador: Callable[[], UUID] = uuid4,
        maximo_fotos: int = 5,
    ) -> Chamado:
        return cls(
            id_chamado=None,
            id_morador=id_morador,
            protocolo=cls.gerar_protocolo(gerar_identificador),
            localizacao=localizacao,
            descricao=descricao,
            status=StatusChamado.ABERTO,
            criado_em=criado_em,
            _fotos=list(fotos),
            _maximo_fotos=maximo_fotos,
        )

    @property
    def fotos(self) -> tuple[FotoChamado, ...]:
        return tuple(self._fotos)

    def validar_descricao(self) -> None:
        if len(self.descricao) < 20:
            raise ValidacaoErro("A descrição deve possuir ao menos 20 caracteres.")

    @staticmethod
    def gerar_protocolo(
        gerar_identificador: Callable[[], UUID] = uuid4,
    ) -> str:
        identificador = gerar_identificador()
        if not isinstance(identificador, UUID):
            raise ValidacaoErro("O gerador de protocolo retornou um valor inválido.")
        return f"REP-{identificador.hex.upper()}"

    def _validar_fotos(self) -> None:
        if self._maximo_fotos <= 0:
            raise ValidacaoErro("O limite de fotos deve ser positivo.")
        if not self._fotos:
            raise ValidacaoErro("O chamado deve possuir ao menos uma foto.")
        if len(self._fotos) > self._maximo_fotos:
            raise ValidacaoErro(
                f"O chamado aceita no máximo {self._maximo_fotos} fotos."
            )
        for foto in self._fotos:
            if not isinstance(foto, FotoChamado):
                raise ValidacaoErro("Foto de chamado inválida.")
            if foto.id_chamado is not None and foto.id_chamado != self.id_chamado:
                raise ValidacaoErro("A foto pertence a outro chamado.")
