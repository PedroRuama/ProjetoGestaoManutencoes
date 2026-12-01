"""Fábrica e composição da aplicação de gestão condominial."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask

from condominio.config import CONFIGURACOES, validar_configuracao
from condominio.extensoes import csrf
from condominio.infra.banco.conexao import fechar_conexao
from condominio.apresentacao.controllers.principal import principal_bp
from condominio.apresentacao.erros import registrar_tratadores_de_erro


def create_app(
    ambiente: str | None = None,
    configuracao: dict[str, Any] | None = None,
) -> Flask:
    """Cria uma instância configurada da aplicação sem abrir conexão com o banco."""

    nome_ambiente = ambiente or os.getenv("APP_ENV", "development")
    classe_configuracao = CONFIGURACOES.get(nome_ambiente)
    if classe_configuracao is None:
        ambientes = ", ".join(sorted(CONFIGURACOES))
        raise RuntimeError(
            f"APP_ENV inválido: {nome_ambiente!r}. Use um de: {ambientes}."
        )

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(classe_configuracao)

    if configuracao:
        app.config.from_mapping(configuracao)

    validar_configuracao(app.config)
    Path(app.config["UPLOAD_ROOT"]).mkdir(parents=True, exist_ok=True)

    csrf.init_app(app)
    app.register_blueprint(principal_bp)
    app.teardown_appcontext(fechar_conexao)
    registrar_tratadores_de_erro(app)

    return app


__all__ = ["create_app"]
