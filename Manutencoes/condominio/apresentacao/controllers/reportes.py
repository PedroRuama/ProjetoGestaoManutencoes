"""Controllers HTTP dos reportes de necessidade de mudança."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from condominio.aplicacao import ChamadoMudancaEntrada
from condominio.dominio import NaoEncontradoErro
from condominio.apresentacao.dependencias import obter_controlador
from condominio.apresentacao.identidade import obter_ator_atual
from condominio.apresentacao.parsers import arquivo_formulario, texto_formulario


reportes_bp = Blueprint("reportes", __name__)
CHAVE_CONFIRMACAO = "confirmacao_reporte"


@reportes_bp.get("/reportes/novo")
def criar_formulario() -> str:
    obter_controlador().validar_acesso_morador(obter_ator_atual())
    return render_template("reportes/criar.html")


@reportes_bp.post("/reportes")
def criar():
    ator = obter_ator_atual()
    entrada = ChamadoMudancaEntrada(
        localizacao=texto_formulario(
            request.form.get("localizacao"), "Localização"
        ),
        descricao=texto_formulario(
            request.form.get("descricao"), "Descrição"
        ),
        fotos=tuple(
            arquivo_formulario(item, "Foto")
            for item in request.files.getlist("fotos[]")
            if item.filename
        ),
    )
    chamado = obter_controlador().abrir_chamado_mudanca(entrada, ator)
    session[CHAVE_CONFIRMACAO] = {
        "protocolo": chamado.protocolo,
        "id_morador": ator.id_usuario,
    }
    flash("Reporte enviado com sucesso.", "sucesso")
    return redirect(
        url_for("reportes.confirmar", protocolo=chamado.protocolo)
    )


@reportes_bp.get("/reportes/<protocolo>/confirmacao")
def confirmar(protocolo: str) -> str:
    ator = obter_ator_atual()
    confirmacao = session.get(CHAVE_CONFIRMACAO, {})
    if (
        confirmacao.get("protocolo") != protocolo
        or confirmacao.get("id_morador") != ator.id_usuario
    ):
        raise NaoEncontradoErro("Confirmação de reporte não encontrada.")
    return render_template("reportes/confirmacao.html", protocolo=protocolo)
