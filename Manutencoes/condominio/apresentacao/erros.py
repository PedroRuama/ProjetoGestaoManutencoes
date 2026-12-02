"""Mapeamento de erros previsíveis para respostas HTML seguras."""

from flask import Flask, g, render_template
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import Unauthorized

from condominio.dominio import (
    ConflitoErro,
    NaoEncontradoErro,
    PermissaoErro,
    ValidacaoErro,
)


def registrar_tratadores_de_erro(app: Flask) -> None:
    def resposta(titulo: str, mensagem: str, status: int) -> tuple[str, int]:
        return render_template(
            "erros/erro.html", titulo=titulo, mensagem=mensagem
        ), status

    @app.errorhandler(ValidacaoErro)
    def validacao(erro: ValidacaoErro) -> tuple[str, int]:
        return resposta("Dados inválidos", str(erro), 400)

    @app.errorhandler(CSRFError)
    def csrf_invalido(_erro: CSRFError) -> tuple[str, int]:
        return resposta(
            "Requisição inválida",
            "O formulário expirou ou não possui um token de segurança válido.",
            400,
        )

    @app.errorhandler(Unauthorized)
    def identidade_ausente(erro: Unauthorized) -> tuple[str, int]:
        return resposta(
            "Identidade necessária",
            erro.description,
            401,
        )

    @app.errorhandler(PermissaoErro)
    def permissao(erro: PermissaoErro) -> tuple[str, int]:
        return resposta("Acesso negado", str(erro), 403)

    @app.errorhandler(NaoEncontradoErro)
    def recurso_nao_encontrado(erro: NaoEncontradoErro) -> tuple[str, int]:
        return resposta("Recurso não encontrado", str(erro), 404)

    @app.errorhandler(ConflitoErro)
    def conflito(erro: ConflitoErro) -> tuple[str, int]:
        return resposta("Operação não permitida", str(erro), 409)

    @app.errorhandler(404)
    def pagina_nao_encontrada(_erro: Exception) -> tuple[str, int]:
        return resposta(
            "Página não encontrada", "O endereço informado não existe.", 404
        )

    @app.errorhandler(413)
    def arquivo_muito_grande(_erro: Exception) -> tuple[str, int]:
        return resposta(
            "Arquivo muito grande",
            "O envio ultrapassou o limite permitido pelo sistema.",
            413,
        )

    @app.errorhandler(500)
    def erro_interno(_erro: Exception) -> tuple[str, int]:
        app.logger.exception("Erro interno não tratado na requisição.")
        g.ignorar_contexto_identidade = True
        return resposta(
            "Erro interno",
            "Não foi possível concluir a operação. Tente novamente.",
            500,
        )
