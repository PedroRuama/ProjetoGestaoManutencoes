"""Controller provisório da página inicial do módulo."""

from flask import Blueprint, render_template


principal_bp = Blueprint("principal", __name__)


@principal_bp.get("/")
def inicio() -> str:
    """Apresenta a fundação do módulo até os casos de uso serem adicionados."""

    return render_template("principal/index.html")
