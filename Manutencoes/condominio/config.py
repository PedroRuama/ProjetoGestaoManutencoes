"""Configurações da aplicação carregadas exclusivamente do ambiente."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping

from dotenv import load_dotenv


RAIZ_PROJETO = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ_PROJETO / ".env")


def _inteiro(nome: str, padrao: int) -> int:
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    try:
        return int(valor)
    except ValueError as erro:
        raise RuntimeError(f"A variável {nome} deve conter um número inteiro.") from erro


def _caminho_upload() -> str:
    caminho = Path(os.getenv("UPLOAD_ROOT", "uploads"))
    if not caminho.is_absolute():
        caminho = RAIZ_PROJETO / caminho
    return str(caminho.resolve())


class ConfiguracaoBase:
    SECRET_KEY = os.getenv("SECRET_KEY")

    DB_HOST = os.getenv("DB_HOST")
    DB_PORT = _inteiro("DB_PORT", 3306)
    DB_NAME = os.getenv("DB_NAME")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")

    UPLOAD_ROOT = _caminho_upload()
    MAX_CONTENT_LENGTH = _inteiro("MAX_CONTENT_LENGTH", 55 * 1024 * 1024)
    MAX_PHOTO_SIZE = _inteiro("MAX_PHOTO_SIZE", 10 * 1024 * 1024)
    MAX_DOCUMENT_SIZE = _inteiro("MAX_DOCUMENT_SIZE", 10 * 1024 * 1024)
    MAX_REPORT_PHOTOS = _inteiro("MAX_REPORT_PHOTOS", 5)
    APP_TIMEZONE = os.getenv("APP_TIMEZONE", "America/Sao_Paulo")

    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class ConfiguracaoDesenvolvimento(ConfiguracaoBase):
    DEBUG = True


class ConfiguracaoProducao(ConfiguracaoBase):
    DEBUG = False
    SESSION_COOKIE_SECURE = True


class ConfiguracaoTeste(ConfiguracaoBase):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "chave-exclusiva-para-testes"
    DB_HOST = None
    DB_NAME = None
    DB_USER = None
    DB_PASSWORD = None


CONFIGURACOES = {
    "development": ConfiguracaoDesenvolvimento,
    "production": ConfiguracaoProducao,
    "testing": ConfiguracaoTeste,
}


def validar_configuracao(configuracao: Mapping[str, Any]) -> None:
    """Falha cedo quando uma configuração executável não possui segredos essenciais."""

    if configuracao.get("TESTING"):
        return

    obrigatorias = ("SECRET_KEY", "DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")
    ausentes = [nome for nome in obrigatorias if not configuracao.get(nome)]
    if ausentes:
        lista = ", ".join(ausentes)
        raise RuntimeError(
            f"Configuração incompleta. Defina as variáveis obrigatórias: {lista}. "
            "Use Manutencoes/.env.example como referência."
        )
