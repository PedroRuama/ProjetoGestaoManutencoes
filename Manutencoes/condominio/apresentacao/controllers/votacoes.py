"""Controllers HTTP das votações de prioridade."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from condominio.aplicacao import Ator, VotacaoPrioridadeEntrada
from condominio.dominio import ConflitoErro, ValidacaoErro
from condominio.apresentacao.dependencias import obter_controlador
from condominio.apresentacao.identidade import obter_ator_atual
from condominio.apresentacao.parsers import datetime_formulario, inteiro_formulario


votacoes_bp = Blueprint("votacoes", __name__)


def _contexto_criacao_votacao(
    ator: Ator,
    *,
    selecionadas: set[int] | None = None,
    data_fim: str = "",
    erro: str | None = None,
) -> dict[str, object]:
    controlador = obter_controlador()
    agora = controlador.obter_agora_condominio()
    return {
        "manutencoes": controlador.listar_manutencoes_para_votacao(ator),
        "selecionadas": selecionadas or set(),
        "data_fim": data_fim,
        "data_hora_minima": agora.strftime("%Y-%m-%dT%H:%M"),
        "erro": erro,
    }


def _contexto_detalhe_votacao(
    id_votacao: int,
    ator: Ator,
    *,
    erro_voto: str | None = None,
) -> dict[str, object]:
    return {
        "votacao": obter_controlador().detalhar_votacao(id_votacao, ator),
        "erro_voto": erro_voto,
    }


@votacoes_bp.get("/votacoes")
def listar() -> str:
    votacoes = obter_controlador().listar_votacoes(obter_ator_atual())
    return render_template("votacoes/listar.html", votacoes=votacoes)


@votacoes_bp.get("/votacoes/<int:id_votacao>")
def detalhar(id_votacao: int) -> str:
    ator = obter_ator_atual()
    return render_template(
        "votacoes/detalhar.html",
        **_contexto_detalhe_votacao(id_votacao, ator),
    )


@votacoes_bp.get("/sindico/votacoes/nova")
def criar_formulario() -> str:
    ator = obter_ator_atual()
    return render_template(
        "votacoes/criar.html", **_contexto_criacao_votacao(ator)
    )


@votacoes_bp.post("/sindico/votacoes")
def criar():
    ator = obter_ator_atual()
    ids_brutos = request.form.getlist("manutencao_ids[]")
    data_fim = request.form.get("data_fim", "")
    selecionadas: set[int] = set()
    try:
        ids = tuple(
            inteiro_formulario(item, "Manutenção")
            for item in ids_brutos
        )
        selecionadas = set(ids)
        entrada = VotacaoPrioridadeEntrada(
            ids_manutencao=ids,
            data_fim=datetime_formulario(data_fim, "Data final"),
        )
        votacao = obter_controlador().levantar_votacao_prioridade(entrada, ator)
    except ValidacaoErro as erro:
        return render_template(
            "votacoes/criar.html",
            **_contexto_criacao_votacao(
                ator,
                selecionadas=selecionadas,
                data_fim=data_fim,
                erro=str(erro),
            ),
        ), 400
    flash("Votação criada com sucesso.", "sucesso")
    return redirect(
        url_for("votacoes.detalhar", id_votacao=votacao.id_votacao)
    )


@votacoes_bp.post("/votacoes/<int:id_votacao>/votos")
def votar(id_votacao: int):
    ator = obter_ator_atual()
    controlador = obter_controlador()
    controlador.validar_acesso_morador(ator)
    try:
        id_opcao = inteiro_formulario(request.form.get("opcao_id"), "Opção")
        controlador.registrar_voto(id_votacao, id_opcao, ator)
    except ValidacaoErro as erro:
        return render_template(
            "votacoes/detalhar.html",
            **_contexto_detalhe_votacao(
                id_votacao, ator, erro_voto=str(erro)
            ),
        ), 400
    except ConflitoErro as erro:
        return render_template(
            "votacoes/detalhar.html",
            **_contexto_detalhe_votacao(
                id_votacao, ator, erro_voto=str(erro)
            ),
        ), 409
    flash("Voto registrado com sucesso.", "sucesso")
    return redirect(
        url_for("votacoes.detalhar", id_votacao=id_votacao)
    )