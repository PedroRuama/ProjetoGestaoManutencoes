"""Infraestrutura de persistência MySQL."""

from condominio.infra.banco.conexao import fechar_conexao, obter_conexao

__all__ = ["obter_conexao", "fechar_conexao"]
