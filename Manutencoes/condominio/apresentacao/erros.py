"""Mapeamento inicial de erros HTTP para Views seguras."""

from flask import Flask, render_template


def registrar_tratadores_de_erro(app: Flask) -> None:
    @app.errorhandler(404)
    def pagina_nao_encontrada(_erro: Exception) -> tuple[str, int]:
        return render_template(
            "erros/erro.html",
            titulo="Página não encontrada",
            mensagem="O endereço informado não existe.",
        ), 404

    @app.errorhandler(413)
    def arquivo_muito_grande(_erro: Exception) -> tuple[str, int]:
        return render_template(
            "erros/erro.html",
            titulo="Arquivo muito grande",
            mensagem="O envio ultrapassou o limite permitido pelo sistema.",
        ), 413

    @app.errorhandler(500)
    def erro_interno(_erro: Exception) -> tuple[str, int]:
        return render_template(
            "erros/erro.html",
            titulo="Erro interno",
            mensagem="Não foi possível concluir a operação. Tente novamente.",
        ), 500
