"""Controller provisório da página inicial do módulo."""

from flask import Blueprint, render_template

from condominio.apresentacao.dependencias import obter_controlador


principal_bp = Blueprint("principal", __name__)


@principal_bp.get("/")
def inicio() -> str:
    """Apresenta o acesso inicial e a seleção da identidade demonstrativa."""

    usuarios = obter_controlador().listar_usuarios_demonstrativos()
    return render_template("principal/index.html", usuarios=usuarios)
