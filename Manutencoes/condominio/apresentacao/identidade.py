"""Identidade demonstrativa do MVP, sem autenticação real."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.exceptions import Unauthorized

from condominio.aplicacao import Ator
from condominio.dominio import ValidacaoErro
from condominio.apresentacao.dependencias import obter_controlador


CHAVE_USUARIO = "usuario_id"
identidade_bp = Blueprint("identidade", __name__)


def obter_ator_atual() -> Ator:
    id_usuario = session.get(CHAVE_USUARIO)
    if id_usuario is None:
        raise Unauthorized("Selecione um usuário demonstrativo para continuar.")
    try:
        return Ator(id_usuario=int(id_usuario))
    except (TypeError, ValueError, ValidacaoErro) as erro:
        session.pop(CHAVE_USUARIO, None)
        raise Unauthorized("A identidade demonstrativa é inválida.") from erro


@identidade_bp.get("/identidade")
def selecionar_formulario() -> str:
    usuarios = obter_controlador().listar_usuarios_demonstrativos()
    return render_template("identidade/selecionar.html", usuarios=usuarios)


@identidade_bp.post("/identidade")
def selecionar():
    valor = request.form.get("usuario_id", "")
    try:
        id_usuario = int(valor)
        ator = Ator(id_usuario)
    except (TypeError, ValueError, ValidacaoErro) as erro:
        raise ValidacaoErro("Selecione um usuário demonstrativo válido.") from erro

    usuarios = obter_controlador().listar_usuarios_demonstrativos()
    if not any(item.id_usuario == ator.id_usuario for item in usuarios):
        raise ValidacaoErro("Selecione um usuário demonstrativo ativo.")
    session[CHAVE_USUARIO] = ator.id_usuario
    flash("Usuário demonstrativo selecionado.", "sucesso")
    return redirect(url_for("principal.inicio"))


@identidade_bp.post("/identidade/sair")
def sair():
    session.pop(CHAVE_USUARIO, None)
    session.pop("confirmacao_reporte", None)
    flash("Usuário demonstrativo removido.", "sucesso")
    return redirect(url_for("principal.inicio"))
