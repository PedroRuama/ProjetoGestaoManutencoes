"""Conversões da fronteira HTTP para contratos da aplicação."""

from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app
from werkzeug.datastructures import FileStorage

from condominio.dominio import ArquivoEntrada, ValidacaoErro


def texto_formulario(valor: str | None, campo: str) -> str:
    if valor is None:
        raise ValidacaoErro(f"{campo} é obrigatório.")
    return valor.strip()


def inteiro_formulario(valor: str | None, campo: str) -> int:
    try:
        numero = int(valor or "")
    except ValueError as erro:
        raise ValidacaoErro(f"{campo} deve ser um número inteiro.") from erro
    if numero <= 0:
        raise ValidacaoErro(f"{campo} deve ser um número inteiro positivo.")
    return numero


def data_formulario(valor: str | None, campo: str) -> date:
    try:
        return date.fromisoformat(valor or "")
    except ValueError as erro:
        raise ValidacaoErro(f"{campo} deve ser uma data válida.") from erro


def datetime_formulario(valor: str | None, campo: str) -> datetime:
    try:
        instante = datetime.fromisoformat(valor or "")
    except ValueError as erro:
        raise ValidacaoErro(f"{campo} deve ser uma data e hora válidas.") from erro
    if instante.tzinfo is not None and instante.utcoffset() is not None:
        return instante
    try:
        timezone = ZoneInfo(current_app.config["APP_TIMEZONE"])
    except ZoneInfoNotFoundError as erro:
        raise RuntimeError("Timezone da aplicação inválido.") from erro
    return instante.replace(tzinfo=timezone)


def checkbox_formulario(valor: str | None) -> bool:
    return (valor or "").strip().lower() in {"1", "true", "on", "sim"}


def arquivo_formulario(arquivo: FileStorage | None, campo: str) -> ArquivoEntrada:
    if arquivo is None or not arquivo.filename:
        raise ValidacaoErro(f"{campo} é obrigatório.")
    return ArquivoEntrada(
        nome_original=arquivo.filename,
        mime_type=arquivo.mimetype or "application/octet-stream",
        tamanho_bytes=arquivo.content_length or 0,
        conteudo=arquivo.stream,
    )
