"""Falhas previsíveis das regras do condomínio."""


class ErroDominio(Exception):
    """Base para erros que podem ser apresentados de forma controlada."""


class ValidacaoErro(ErroDominio):
    """Dados não satisfazem uma invariante do domínio."""


class NaoEncontradoErro(ErroDominio):
    """Uma entidade solicitada não foi encontrada."""


class PermissaoErro(ErroDominio):
    """O ator não possui permissão para executar a operação."""


class ConflitoErro(ErroDominio):
    """A operação conflita com o estado atual do domínio."""


class VotacaoEncerradaErro(ConflitoErro):
    """A votação não está em uma janela que aceite novos votos."""
