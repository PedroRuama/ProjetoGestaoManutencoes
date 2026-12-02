"""Armazenamento local privado com validação de conteúdo e nomes opacos."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import BinaryIO
from uuid import UUID, uuid4

from condominio.dominio.contratos.armazenamento import (
    ArquivoArmazenado,
    ArquivoEntrada,
    PoliticaUpload,
)
from condominio.dominio.excecoes import (
    ConflitoErro,
    NaoEncontradoErro,
    ValidacaoErro,
)
from condominio.infra.armazenamento.detector import detectar_formato


PADRAO_NOME_ARMAZENADO = re.compile(
    r"^[0-9a-f]{32}\.(?:pdf|jpg|jpeg|png|webp)$", re.IGNORECASE
)
MAXIMO_TENTATIVAS_NOME = 5


def _normalizar_nome_original(nome: str) -> str:
    if not isinstance(nome, str) or "\x00" in nome:
        raise ValidacaoErro("Nome de arquivo inválido.")
    normalizado = nome.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not normalizado or normalizado in {".", ".."}:
        raise ValidacaoErro("Nome de arquivo inválido.")
    return normalizado


class ArmazenamentoLocal:
    """Persiste arquivos sob uma raiz privada controlada pela aplicação."""

    def __init__(
        self,
        raiz: str | Path,
        politica: PoliticaUpload,
        *,
        gerar_identificador: Callable[[], UUID] = uuid4,
        tamanho_bloco: int = 64 * 1024,
    ) -> None:
        if not isinstance(politica, PoliticaUpload):
            raise ValidacaoErro("Política de upload inválida.")
        if (
            not isinstance(tamanho_bloco, int)
            or isinstance(tamanho_bloco, bool)
            or tamanho_bloco <= 0
        ):
            raise ValidacaoErro("O tamanho do bloco deve ser positivo.")
        self._raiz = Path(raiz).expanduser().resolve()
        self._raiz.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not self._raiz.is_dir():
            raise RuntimeError("A raiz de uploads não é um diretório.")
        self._politica = politica
        self._gerar_identificador = gerar_identificador
        self._tamanho_bloco = tamanho_bloco

    @property
    def raiz(self) -> Path:
        return self._raiz

    def salvar(self, arquivo: ArquivoEntrada) -> ArquivoArmazenado:
        if not isinstance(arquivo, ArquivoEntrada):
            raise ValidacaoErro("Arquivo de entrada inválido.")
        nome_original = _normalizar_nome_original(arquivo.nome_original)
        extensao = Path(nome_original).suffix.lower()
        temporario: Path | None = None

        try:
            with NamedTemporaryFile(
                mode="w+b",
                dir=self._raiz,
                prefix=".upload-",
                delete=False,
            ) as destino:
                temporario = Path(destino.name)
                total = 0
                cabecalho = b""

                while bloco := arquivo.conteudo.read(self._tamanho_bloco):
                    if not isinstance(bloco, bytes):
                        raise ValidacaoErro("O conteúdo do arquivo deve ser binário.")
                    total += len(bloco)
                    if total > self._politica.tamanho_maximo_bytes:
                        raise ValidacaoErro(
                            "O arquivo excede o tamanho permitido."
                        )
                    if len(cabecalho) < 16:
                        cabecalho = (cabecalho + bloco)[:16]
                    destino.write(bloco)

                destino.flush()
                os.fsync(destino.fileno())

            formato = detectar_formato(cabecalho)
            if extensao not in formato.extensoes_compativeis:
                raise ValidacaoErro(
                    "A extensão do arquivo não corresponde ao conteúdo."
                )
            if not self._politica.permite(
                mime_type=formato.mime_type,
                extensao=extensao,
                tamanho_bytes=total,
            ):
                raise ValidacaoErro(
                    "O arquivo não respeita a política de upload."
                )

            nome_armazenado, destino_final = self._gerar_destino(extensao)
            os.replace(temporario, destino_final)
            temporario = None
            return ArquivoArmazenado(
                nome_original=nome_original,
                nome_armazenado=nome_armazenado,
                mime_type=formato.mime_type,
                extensao=extensao,
                tamanho_bytes=total,
            )
        finally:
            if temporario is not None:
                temporario.unlink(missing_ok=True)

    def abrir(self, nome_armazenado: str) -> BinaryIO:
        caminho = self._resolver_nome_armazenado(nome_armazenado)
        if caminho.is_symlink() or not caminho.is_file():
            raise NaoEncontradoErro("Arquivo não encontrado.")
        return caminho.open("rb")

    def remover(self, nome_armazenado: str) -> None:
        caminho = self._resolver_nome_armazenado(nome_armazenado)
        if caminho.is_symlink():
            raise ValidacaoErro("Identificador de arquivo inválido.")
        caminho.unlink(missing_ok=True)

    def _gerar_destino(self, extensao: str) -> tuple[str, Path]:
        for _ in range(MAXIMO_TENTATIVAS_NOME):
            identificador = self._gerar_identificador()
            if not isinstance(identificador, UUID):
                raise ValidacaoErro(
                    "O gerador de arquivos retornou um identificador inválido."
                )
            nome = f"{identificador.hex}{extensao}"
            destino = self._resolver_nome_armazenado(nome)
            if not destino.exists() and not destino.is_symlink():
                return nome, destino
        raise ConflitoErro("Não foi possível gerar um nome de arquivo único.")

    def _resolver_nome_armazenado(self, nome: str) -> Path:
        if (
            not isinstance(nome, str)
            or not PADRAO_NOME_ARMAZENADO.fullmatch(nome)
        ):
            raise ValidacaoErro("Identificador de arquivo inválido.")
        caminho = self._raiz / nome
        if caminho.parent != self._raiz:
            raise ValidacaoErro("Identificador de arquivo inválido.")
        return caminho


__all__ = ["ArmazenamentoLocal"]
