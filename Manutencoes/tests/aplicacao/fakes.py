from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from condominio.dominio import ArquivoArmazenado, NaoEncontradoErro
from condominio.infra.banco.repositorios import UsuarioRegistro


class RepositorioUsuariosFake:
    def __init__(self, usuarios: list[UsuarioRegistro]) -> None:
        self.itens = {item.id_usuario: item for item in usuarios}

    def buscar_por_id(self, id_usuario: int) -> UsuarioRegistro:
        try:
            return self.itens[id_usuario]
        except KeyError as erro:
            raise NaoEncontradoErro("Usuário não encontrado.") from erro

    def listar_ativos(self):
        return [item for item in self.itens.values() if item.ativo]


class RepositorioManutencoesFake:
    def __init__(self) -> None:
        self.itens = {}
        self.documentos = {}

    def adicionar(self, item):
        item.id_manutencao = len(self.itens) + 1
        self.itens[item.id_manutencao] = item
        return item

    def buscar_por_id(self, id_manutencao):
        if id_manutencao not in self.itens:
            raise NaoEncontradoErro("Manutenção não encontrada.")
        return self.itens[id_manutencao]

    def buscar_por_ids(self, ids):
        return [self.itens[item] for item in ids if item in self.itens]

    def listar_em_acompanhamento(self):
        return [item for item in self.itens.values() if item.esta_visivel_no_acompanhamento()]

    def listar(self):
        return list(self.itens.values())

    def adicionar_documento(self, item):
        item.id_documento = len(self.documentos) + 1
        self.documentos[item.id_documento] = item
        return item

    def buscar_documento(self, id_documento):
        if id_documento not in self.documentos:
            raise NaoEncontradoErro("Documento não encontrado.")
        return self.documentos[id_documento]


class RepositorioChamadosFake:
    def __init__(self) -> None:
        self.itens = {}

    def adicionar(self, item):
        item.id_chamado = len(self.itens) + 1
        for indice, foto in enumerate(item.fotos, 1):
            foto.id_chamado = item.id_chamado
            foto.id_foto = indice
        self.itens[item.id_chamado] = item
        return item


class RepositorioVotacoesFake:
    def __init__(self) -> None:
        self.itens = {}

    def adicionar(self, item):
        item.id_votacao = len(self.itens) + 1
        for indice, opcao in enumerate(item.opcoes, 1):
            opcao.id_votacao = item.id_votacao
            opcao.id_opcao = indice
        self.itens[item.id_votacao] = item
        return item

    def buscar_por_id(self, id_votacao):
        if id_votacao not in self.itens:
            raise NaoEncontradoErro("Votação não encontrada.")
        return self.itens[id_votacao]

    def listar(self):
        return list(self.itens.values())

    def adicionar_voto(self, item):
        item.id_voto = sum(len(votacao.votos) for votacao in self.itens.values())
        return item


class UnidadeTrabalhoFake:
    def __init__(self, usuarios) -> None:
        self.usuarios = usuarios
        self.manutencoes = RepositorioManutencoesFake()
        self.chamados = RepositorioChamadosFake()
        self.votacoes = RepositorioVotacoesFake()
        self.commits = 0
        self.rollbacks = 0
        self.falhar_commit = False

    def __enter__(self):
        return self

    def __exit__(self, tipo, erro, traceback):
        if tipo is not None or self.commits == 0:
            self.rollbacks += 1
        return False

    def commit(self):
        if self.falhar_commit:
            raise RuntimeError("falha no commit")
        self.commits += 1


class ArmazenamentoFake:
    def __init__(self, extensao: str, mime_type: str) -> None:
        self.extensao = extensao
        self.mime_type = mime_type
        self.salvos = []
        self.removidos = []
        self.falhar_no_salvamento = None

    def salvar(self, arquivo):
        if self.falhar_no_salvamento == len(self.salvos) + 1:
            raise RuntimeError("falha no storage")
        salvo = ArquivoArmazenado(
            nome_original=arquivo.nome_original,
            nome_armazenado=f"{len(self.salvos) + 1:032d}{self.extensao}",
            mime_type=self.mime_type,
            extensao=self.extensao,
            tamanho_bytes=arquivo.tamanho_bytes,
        )
        self.salvos.append(salvo)
        return salvo

    def abrir(self, nome):
        from io import BytesIO
        return BytesIO(b"conteudo")

    def remover(self, nome):
        self.removidos.append(nome)


@dataclass
class ContextoFake:
    uow: UnidadeTrabalhoFake
    armazenamentos: object
