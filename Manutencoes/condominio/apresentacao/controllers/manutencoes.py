"""Controllers HTTP de manutenção e documentos."""

from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for

from condominio.aplicacao import (
    AnexoDocumentoEntrada,
    CadastroManutencaoEntrada,
)
from condominio.dominio import TipoDocumento, ValidacaoErro
from condominio.apresentacao.dependencias import obter_controlador
from condominio.apresentacao.identidade import obter_ator_atual
from condominio.apresentacao.parsers import (
    arquivo_formulario,
    checkbox_formulario,
    data_formulario,
    texto_formulario,
)


manutencoes_bp = Blueprint("manutencoes", __name__)


@manutencoes_bp.get("/manutencoes")
def listar() -> str:
    manutencoes = obter_controlador().listar_manutencoes_em_curso(
        obter_ator_atual()
    )
    return render_template(
        "manutencoes/listar.html", manutencoes=manutencoes
    )


@manutencoes_bp.get("/manutencoes/<int:id_manutencao>")
def detalhar(id_manutencao: int) -> str:
    manutencao = obter_controlador().detalhar_manutencao(
        id_manutencao, obter_ator_atual()
    )
    return render_template(
        "manutencoes/detalhar.html", manutencao=manutencao
    )


@manutencoes_bp.get("/sindico/manutencoes/nova")
def cadastrar_formulario() -> str:
    obter_controlador().validar_acesso_gestao(obter_ator_atual())
    return render_template("manutencoes/cadastrar.html")


@manutencoes_bp.post("/sindico/manutencoes")
def cadastrar():
    entrada = CadastroManutencaoEntrada(
        titulo=texto_formulario(request.form.get("titulo"), "Título"),
        tipo=texto_formulario(request.form.get("tipo"), "Tipo"),
        data_prevista=data_formulario(
            request.form.get("data_prevista"), "Data prevista"
        ),
        descricao=texto_formulario(
            request.form.get("descricao"), "Descrição"
        ),
        prazo_estimado=data_formulario(
            request.form.get("prazo_estimado"), "Prazo estimado"
        ),
    )
    manutencao = obter_controlador().cadastrar_manutencao(
        entrada, obter_ator_atual()
    )
    flash("Manutenção cadastrada com sucesso.", "sucesso")
    return redirect(
        url_for(
            "manutencoes.detalhar",
            id_manutencao=manutencao.id_manutencao,
        )
    )


@manutencoes_bp.post(
    "/sindico/manutencoes/<int:id_manutencao>/documentos"
)
def anexar_documento(id_manutencao: int):
    try:
        tipo = TipoDocumento(request.form.get("tipo_documento", ""))
    except ValueError as erro:
        raise ValidacaoErro(
            "Tipo do documento deve ser ORCAMENTO ou NOTA_FISCAL."
        ) from erro
    entrada = AnexoDocumentoEntrada(
        tipo_documento=tipo,
        arquivo=arquivo_formulario(request.files.get("arquivo"), "Arquivo"),
        publico=checkbox_formulario(request.form.get("publico")),
    )
    obter_controlador().anexar_documento(
        id_manutencao, entrada, obter_ator_atual()
    )
    flash("Documento anexado com sucesso.", "sucesso")
    return redirect(
        url_for("manutencoes.detalhar", id_manutencao=id_manutencao)
    )


@manutencoes_bp.get("/documentos/<int:id_documento>/download")
def baixar_documento(id_documento: int):
    documento = obter_controlador().baixar_documento(
        id_documento, obter_ator_atual()
    )
    resposta = send_file(
        documento.conteudo,
        mimetype=documento.mime_type,
        as_attachment=True,
        download_name=documento.nome_original,
        max_age=0,
    )
    resposta.call_on_close(documento.conteudo.close)
    return resposta
