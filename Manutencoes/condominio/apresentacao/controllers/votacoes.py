"""Controllers HTTP das votações de prioridade."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from condominio.aplicacao import VotacaoPrioridadeEntrada
from condominio.apresentacao.dependencias import obter_controlador
from condominio.apresentacao.identidade import obter_ator_atual
from condominio.apresentacao.parsers import datetime_formulario, inteiro_formulario


votacoes_bp = Blueprint("votacoes", __name__)


@votacoes_bp.get("/votacoes")
def listar() -> str:
    votacoes = obter_controlador().listar_votacoes(obter_ator_atual())
    return render_template("votacoes/listar.html", votacoes=votacoes)


@votacoes_bp.get("/votacoes/<int:id_votacao>")
def detalhar(id_votacao: int) -> str:
    votacao = obter_controlador().detalhar_votacao(
        id_votacao, obter_ator_atual()
    )
    return render_template("votacoes/detalhar.html", votacao=votacao)


@votacoes_bp.get("/sindico/votacoes/nova")
def criar_formulario() -> str:
    manutencoes = obter_controlador().listar_manutencoes_para_votacao(
        obter_ator_atual()
    )
    return render_template(
        "votacoes/criar.html", manutencoes=manutencoes
    )


@votacoes_bp.post("/sindico/votacoes")
def criar():
    entrada = VotacaoPrioridadeEntrada(
        ids_manutencao=tuple(
            inteiro_formulario(item, "Manutenção")
            for item in request.form.getlist("manutencao_ids[]")
        ),
        data_fim=datetime_formulario(
            request.form.get("data_fim"), "Data final"
        ),
    )
    votacao = obter_controlador().levantar_votacao_prioridade(
        entrada, obter_ator_atual()
    )
    flash("Votação criada com sucesso.", "sucesso")
    return redirect(
        url_for("votacoes.detalhar", id_votacao=votacao.id_votacao)
    )


@votacoes_bp.post("/votacoes/<int:id_votacao>/votos")
def votar(id_votacao: int):
    id_opcao = inteiro_formulario(request.form.get("opcao_id"), "Opção")
    obter_controlador().registrar_voto(
        id_votacao, id_opcao, obter_ator_atual()
    )
    flash("Voto registrado com sucesso.", "sucesso")
    return redirect(
        url_for("votacoes.detalhar", id_votacao=id_votacao)
    )
