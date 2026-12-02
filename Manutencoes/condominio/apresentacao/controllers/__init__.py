"""Controllers HTTP organizados como Blueprints Flask."""
"""Blueprints HTTP do módulo condominial."""

from condominio.apresentacao.controllers.manutencoes import manutencoes_bp
from condominio.apresentacao.controllers.principal import principal_bp
from condominio.apresentacao.controllers.reportes import reportes_bp
from condominio.apresentacao.controllers.votacoes import votacoes_bp

__all__ = ["manutencoes_bp", "principal_bp", "reportes_bp", "votacoes_bp"]
