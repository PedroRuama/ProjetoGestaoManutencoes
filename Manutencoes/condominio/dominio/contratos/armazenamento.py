"""Tipos neutros e contrato para armazenamento privado de arquivos."""

from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO, Protocol, runtime_checkable

from condominio.dominio.excecoes import ValidacaoErro


def _normalizar_extensao(extensao: str) -> str:
    if not isinstance(extensao, str):
        raise ValidacaoErro("A extensão deve ser um texto.")
    valor = extensao.strip().lower()
    if valor and not valor.startswith("."):
        valor = f".{valor}"
    return valor


@dataclass(frozen=True, slots=True)
class PoliticaUpload:
    """Limites informados pela composição sem importar configuração Flask."""

    mime_types_permitidos: frozenset[str]
    extensoes_permitidas: frozenset[str]
    tamanho_maximo_bytes: int

    def __post_init__(self) -> None:
        if any(not isinstance(item, str) for item in self.mime_types_permitidos):
            raise ValidacaoErro("Os MIME types permitidos devem ser textos.")
        if any(not isinstance(item, str) for item in self.extensoes_permitidas):
            raise ValidacaoErro("As extensões permitidas devem ser textos.")
        mimes = frozenset(item.strip().lower() for item in self.mime_types_permitidos)
        extensoes = frozenset(
            _normalizar_extensao(item) for item in self.extensoes_permitidas
        )
        if not mimes or "" in mimes:
            raise ValidacaoErro("Informe ao menos um MIME type permitido.")
        if not extensoes or "" in extensoes:
            raise ValidacaoErro("Informe ao menos uma extensão permitida.")
        if self.tamanho_maximo_bytes <= 0:
            raise ValidacaoErro("O tamanho máximo do upload deve ser positivo.")
        object.__setattr__(self, "mime_types_permitidos", mimes)
        object.__setattr__(self, "extensoes_permitidas", extensoes)

    def permite(self, *, mime_type: str, extensao: str, tamanho_bytes: int) -> bool:
        return (
            0 < tamanho_bytes <= self.tamanho_maximo_bytes
            and mime_type.strip().lower() in self.mime_types_permitidos
            and _normalizar_extensao(extensao) in self.extensoes_permitidas
        )


@dataclass(frozen=True, slots=True)
class ArquivoEntrada:
    nome_original: str
    mime_type: str
    tamanho_bytes: int
    conteudo: BinaryIO


@dataclass(frozen=True, slots=True)
class ArquivoArmazenado:
    nome_original: str
    nome_armazenado: str
    mime_type: str
    extensao: str
    tamanho_bytes: int


@runtime_checkable
class ArmazenamentoArquivo(Protocol):
    def salvar(self, arquivo: ArquivoEntrada) -> ArquivoArmazenado:
        """Persiste um arquivo e devolve seus metadados seguros."""

        ...

    def abrir(self, nome_armazenado: str) -> BinaryIO:
        """Abre um arquivo previamente persistido para leitura binária."""

        ...

    def remover(self, nome_armazenado: str) -> None:
        """Remove um arquivo para compensar ou concluir uma operação."""

        ...
