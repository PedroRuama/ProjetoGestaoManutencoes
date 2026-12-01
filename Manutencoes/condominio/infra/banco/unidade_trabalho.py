"""Unidade de trabalho para transações MySQL dos casos de uso."""

from __future__ import annotations

from collections.abc import Callable
from types import TracebackType

from mysql.connector import MySQLConnection

from condominio.infra.banco.conexao import obter_conexao
from condominio.infra.banco.repositorios import (
    RepositorioChamadoMySQL,
    RepositorioManutencaoMySQL,
    RepositorioUsuarioMySQL,
    RepositorioVotacaoMySQL,
)


class UnidadeTrabalhoMySQL:
    """Agrupa repositories e exige commit explícito para confirmar alterações."""

    def __init__(
        self,
        fabrica_conexao: Callable[[], MySQLConnection] = obter_conexao,
        *,
        fechar_ao_sair: bool = False,
    ) -> None:
        self._fabrica_conexao = fabrica_conexao
        self._fechar_ao_sair = fechar_ao_sair
        self._conexao: MySQLConnection | None = None
        self._confirmada = False

    def __enter__(self) -> UnidadeTrabalhoMySQL:
        self._conexao = self._fabrica_conexao()
        self._confirmada = False
        self.usuarios = RepositorioUsuarioMySQL(self._conexao)
        self.manutencoes = RepositorioManutencaoMySQL(self._conexao)
        self.chamados = RepositorioChamadoMySQL(self._conexao)
        self.votacoes = RepositorioVotacaoMySQL(self._conexao)
        return self

    def commit(self) -> None:
        conexao = self._exigir_conexao()
        conexao.commit()
        self._confirmada = True

    def rollback(self) -> None:
        self._exigir_conexao().rollback()
        self._confirmada = False

    def __exit__(
        self,
        tipo_erro: type[BaseException] | None,
        erro: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        if self._conexao is None:
            return False
        try:
            if tipo_erro is not None or not self._confirmada:
                self._conexao.rollback()
        finally:
            if self._fechar_ao_sair and self._conexao.is_connected():
                self._conexao.close()
            self._conexao = None
        return False

    def _exigir_conexao(self) -> MySQLConnection:
        if self._conexao is None:
            raise RuntimeError("A unidade de trabalho não está ativa.")
        return self._conexao
