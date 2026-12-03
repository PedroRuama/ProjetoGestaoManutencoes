"""Controllers HTTP de manutenção e documentos."""

from collections.abc import Mapping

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


def _contexto_cadastro(
    *, dados: Mapping[str, str] | None = None, erro: str | None = None
) -> dict[str, object]:
    agora = obter_controlador().obter_agora_condominio()
    return {
        "dados": dados or {},
        "erro": erro,
        "data_minima": agora.date().isoformat(),
    }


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
        "manutencoes/detalhar.html",
        manutencao=manutencao,
        erro_documento=None,
        dados_documento={},
    )


@manutencoes_bp.get("/sindico/manutencoes/nova")
def cadastrar_formulario() -> str:
    obter_controlador().validar_acesso_gestao(obter_ator_atual())
    return render_template("manutencoes/cadastrar.html", **_contexto_cadastro())


@manutencoes_bp.post("/sindico/manutencoes")
def cadastrar():
    ator = obter_ator_atual()
    dados = {
        "titulo": request.form.get("titulo", ""),
        "tipo": request.form.get("tipo", ""),
        "data_prevista": request.form.get("data_prevista", ""),
        "descricao": request.form.get("descricao", ""),
        "prazo_estimado": request.form.get("prazo_estimado", ""),
    }
    try:
        entrada = CadastroManutencaoEntrada(
            titulo=texto_formulario(dados["titulo"], "Título"),
            tipo=texto_formulario(dados["tipo"], "Tipo"),
            data_prevista=data_formulario(dados["data_prevista"], "Data prevista"),
            descricao=texto_formulario(dados["descricao"], "Descrição"),
            prazo_estimado=data_formulario(
                dados["prazo_estimado"], "Prazo estimado"
            ),
        )
        manutencao = obter_controlador().cadastrar_manutencao(entrada, ator)
    except ValidacaoErro as erro:
        obter_controlador().validar_acesso_gestao(ator)
        return render_template(
            "manutencoes/cadastrar.html",
            **_contexto_cadastro(dados=dados, erro=str(erro)),
        ), 400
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
    ator = obter_ator_atual()
    obter_controlador().validar_acesso_gestao(ator)
    dados_documento = {
        "tipo_documento": request.form.get("tipo_documento", ""),
        "publico": checkbox_formulario(request.form.get("publico")),
    }
    try:
        try:
            tipo = TipoDocumento(dados_documento["tipo_documento"])
        except ValueError as erro:
            raise ValidacaoErro(
                "Tipo do documento deve ser ORCAMENTO ou NOTA_FISCAL."
            ) from erro
        entrada = AnexoDocumentoEntrada(
            tipo_documento=tipo,
            arquivo=arquivo_formulario(request.files.get("arquivo"), "Arquivo"),
            publico=dados_documento["publico"],
        )
        obter_controlador().anexar_documento(id_manutencao, entrada, ator)
    except ValidacaoErro as erro:
        manutencao = obter_controlador().detalhar_manutencao(id_manutencao, ator)
        return render_template(
            "manutencoes/detalhar.html",
            manutencao=manutencao,
            erro_documento=str(erro),
            dados_documento=dados_documento,
        ), 400
    flash("Documento anexado com sucesso.", "sucesso")
    return redirect(
        url_for("manutencoes.detalhar", id_manutencao=id_manutencao)
    )


@manutencoes_bp.get("/documentos/<int:id_documento>/download")
def baixar_documento(id_documento: int):
    return _responder_documento(id_documento, como_anexo=True)


@manutencoes_bp.get("/documentos/<int:id_documento>/visualizar")
def visualizar_documento(id_documento: int):
    return _responder_documento(id_documento, como_anexo=False)


def _responder_documento(id_documento: int, *, como_anexo: bool):
    documento = obter_controlador().baixar_documento(
        id_documento, obter_ator_atual()
    )
    resposta = send_file(
        documento.conteudo,
        mimetype=documento.mime_type,
        as_attachment=como_anexo,
        download_name=documento.nome_original,
        max_age=0,
    )
    resposta.call_on_close(documento.conteudo.close)
    return resposta
