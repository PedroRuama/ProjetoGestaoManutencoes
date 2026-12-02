"""Dependências compostas pela application factory para os Controllers."""

from flask import current_app
from typing import cast

from condominio.aplicacao import ControladorCondominio


def obter_controlador() -> ControladorCondominio:
    controlador = current_app.extensions.get("controlador_condominio")
    if controlador is None:
        raise RuntimeError("A Facade da aplicação não foi configurada.")
    return cast(ControladorCondominio, controlador)
