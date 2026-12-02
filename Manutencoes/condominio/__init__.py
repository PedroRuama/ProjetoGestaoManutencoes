"""Fábrica e composição da aplicação de gestão condominial."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Flask

from condominio.config import CONFIGURACOES, validar_configuracao
from condominio.aplicacao import ControladorCondominio
from condominio.extensoes import csrf
from condominio.infra.banco import UnidadeTrabalhoMySQL
from condominio.infra.banco.conexao import fechar_conexao, obter_conexao
from condominio.infra.armazenamento import criar_armazenamentos
from condominio.apresentacao.controllers import (
    manutencoes_bp,
    principal_bp,
    reportes_bp,
    votacoes_bp,
)
from condominio.apresentacao.erros import registrar_tratadores_de_erro
from condominio.apresentacao.identidade import contexto_identidade, identidade_bp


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
    armazenamentos = criar_armazenamentos(app.config)
    app.extensions["armazenamentos"] = armazenamentos
    controlador = app.config.get("CONTROLADOR_CONDOMINIO")
    if controlador is None:
        try:
            timezone_condominio = ZoneInfo(app.config["APP_TIMEZONE"])
        except ZoneInfoNotFoundError as erro:
            raise RuntimeError("APP_TIMEZONE contém um timezone inválido.") from erro
        controlador = ControladorCondominio(
            lambda: UnidadeTrabalhoMySQL(obter_conexao),
            armazenamentos,
            timezone_condominio=timezone_condominio,
            maximo_fotos=app.config["MAX_REPORT_PHOTOS"],
            logger=app.logger,
        )
    app.extensions["controlador_condominio"] = controlador

    csrf.init_app(app)
    app.register_blueprint(principal_bp)
    app.register_blueprint(identidade_bp)
    app.register_blueprint(manutencoes_bp)
    app.register_blueprint(reportes_bp)
    app.register_blueprint(votacoes_bp)
    app.context_processor(contexto_identidade)
    app.teardown_appcontext(fechar_conexao)
    registrar_tratadores_de_erro(app)

    return app


__all__ = ["create_app"]
