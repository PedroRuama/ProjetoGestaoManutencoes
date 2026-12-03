"""Controllers HTTP dos reportes de necessidade de mudança."""

from collections.abc import Mapping

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from condominio.aplicacao import ChamadoMudancaEntrada
from condominio.dominio import NaoEncontradoErro, ValidacaoErro
from condominio.apresentacao.dependencias import obter_controlador
from condominio.apresentacao.identidade import obter_ator_atual
from condominio.apresentacao.parsers import arquivo_formulario, texto_formulario


reportes_bp = Blueprint("reportes", __name__)
CHAVE_CONFIRMACAO = "confirmacao_reporte"


def _contexto_reporte(
    *, dados: Mapping[str, str] | None = None, erro: str | None = None
) -> dict[str, object]:
    return {
        "dados": dados or {},
        "erro": erro,
        "maximo_fotos": current_app.config["MAX_REPORT_PHOTOS"],
        "maximo_foto_mib": current_app.config["MAX_PHOTO_SIZE"] // (1024 * 1024),
    }


@reportes_bp.get("/reportes/novo")
def criar_formulario() -> str:
    obter_controlador().validar_acesso_morador(obter_ator_atual())
    return render_template("reportes/criar.html", **_contexto_reporte())


@reportes_bp.post("/reportes")
def criar():
    ator = obter_ator_atual()
    controlador = obter_controlador()
    controlador.validar_acesso_morador(ator)
    dados = {
        "localizacao": request.form.get("localizacao", ""),
        "descricao": request.form.get("descricao", ""),
    }
    try:
        entrada = ChamadoMudancaEntrada(
            localizacao=texto_formulario(dados["localizacao"], "Localização"),
            descricao=texto_formulario(dados["descricao"], "Descrição"),
            fotos=tuple(
                arquivo_formulario(item, "Foto")
                for item in request.files.getlist("fotos[]")
                if item.filename
            ),
        )
        chamado = controlador.abrir_chamado_mudanca(entrada, ator)
    except ValidacaoErro as erro:
        return render_template(
            "reportes/criar.html",
            **_contexto_reporte(dados=dados, erro=str(erro)),
        ), 400

    session[CHAVE_CONFIRMACAO] = {
        "protocolo": chamado.protocolo,
        "id_morador": ator.id_usuario,
    }
    flash("Reporte enviado com sucesso.", "sucesso")
    return redirect(url_for("reportes.confirmar", protocolo=chamado.protocolo))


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
