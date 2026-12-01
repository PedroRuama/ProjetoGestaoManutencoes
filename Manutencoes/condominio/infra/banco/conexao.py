"""Gerenciamento de conexão MySQL por contexto de requisição."""

from __future__ import annotations

import mysql.connector
from flask import current_app, g
from mysql.connector import MySQLConnection
from mysql.connector.errors import Error as ErroMySQL


CHAVE_CONEXAO = "conexao_mysql"


def obter_conexao() -> MySQLConnection:
    """Abre a conexão sob demanda e a reutiliza durante a mesma requisição."""

    conexao = g.get(CHAVE_CONEXAO)
    if conexao is None or not conexao.is_connected():
        try:
            conexao = mysql.connector.connect(
                host=current_app.config["DB_HOST"],
                port=current_app.config["DB_PORT"],
                database=current_app.config["DB_NAME"],
                user=current_app.config["DB_USER"],
                password=current_app.config["DB_PASSWORD"],
                autocommit=False,
            )
        except ErroMySQL as erro:
            current_app.logger.exception("Não foi possível conectar ao MySQL.")
            raise RuntimeError("Banco de dados temporariamente indisponível.") from erro

        setattr(g, CHAVE_CONEXAO, conexao)

    return conexao


def fechar_conexao(_erro: BaseException | None = None) -> None:
    """Fecha a conexão associada ao contexto, caso tenha sido aberta."""

    conexao = g.pop(CHAVE_CONEXAO, None)
    if conexao is not None and conexao.is_connected():
        conexao.close()
