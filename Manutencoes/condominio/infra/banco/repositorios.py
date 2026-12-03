"""Repositories MySQL dos agregados do módulo de manutenção."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from collections.abc import Sequence
from typing import Any, Iterator

from mysql.connector import IntegrityError, MySQLConnection

from condominio.dominio.entidades import (
    Chamado,
    Documento,
    FotoChamado,
    Manutencao,
    OpcaoVotacao,
    Votacao,
    Voto,
)
from condominio.dominio.enums import (
    StatusChamado,
    StatusManutencao,
    TipoDocumento,
)
from condominio.dominio.excecoes import ConflitoErro, NaoEncontradoErro


@contextmanager
def _cursor(conexao: MySQLConnection, *, dicionario: bool = False) -> Iterator[Any]:
    cursor = conexao.cursor(dictionary=dicionario)
    try:
        yield cursor
    finally:
        cursor.close()


def _para_mysql(instante: datetime) -> datetime:
    """Converte timestamp consciente para UTC ingênuo, formato usado no MySQL."""

    return instante.astimezone(timezone.utc).replace(tzinfo=None)


def _do_mysql(instante: datetime) -> datetime:
    """Interpreta DATETIME persistido como UTC."""

    if instante.tzinfo is None:
        return instante.replace(tzinfo=timezone.utc)
    return instante.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class UsuarioRegistro:
    id_usuario: int
    nome: str
    papel: str
    ativo: bool


@dataclass(frozen=True, slots=True)
class ReporteRegistro:
    chamado: Chamado
    nome_morador: str


@dataclass(frozen=True, slots=True)
class ReporteResumoRegistro:
    """Projeção de leitura que não reconstrói o agregado completo."""

    id_chamado: int
    id_morador: int
    nome_morador: str
    protocolo: str
    localizacao: str
    status: StatusChamado
    criado_em: datetime


class RepositorioUsuarioMySQL:
    def __init__(self, conexao: MySQLConnection) -> None:
        self._conexao = conexao

    def listar_ativos(self) -> list[UsuarioRegistro]:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, nome, papel, ativo
                FROM usuario
                WHERE ativo = TRUE
                ORDER BY nome
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(self, id_usuario: int) -> UsuarioRegistro:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                "SELECT id, nome, papel, ativo FROM usuario WHERE id = %s",
                (id_usuario,),
            )
            linha = cursor.fetchone()
        if linha is None:
            raise NaoEncontradoErro("Usuário não encontrado.")
        return self._mapear(linha)

    @staticmethod
    def _mapear(linha: dict[str, Any]) -> UsuarioRegistro:
        return UsuarioRegistro(
            id_usuario=linha["id"],
            nome=linha["nome"],
            papel=linha["papel"],
            ativo=bool(linha["ativo"]),
        )


class RepositorioManutencaoMySQL:
    STATUS_ACOMPANHAMENTO = (
        StatusManutencao.AGENDADA.value,
        StatusManutencao.EM_ANDAMENTO.value,
        StatusManutencao.ATRASADA.value,
    )

    def __init__(self, conexao: MySQLConnection) -> None:
        self._conexao = conexao

    def adicionar(self, manutencao: Manutencao) -> Manutencao:
        with _cursor(self._conexao) as cursor:
            cursor.execute(
                """
                INSERT INTO manutencao (
                    titulo, tipo, data_prevista, descricao, status,
                    prazo_estimado, criado_por
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    manutencao.titulo,
                    manutencao.tipo,
                    manutencao.data_prevista,
                    manutencao.descricao,
                    manutencao.status.value,
                    manutencao.prazo_estimado,
                    manutencao.criado_por,
                ),
            )
            manutencao.id_manutencao = cursor.lastrowid
        return manutencao

    def buscar_por_id(self, id_manutencao: int) -> Manutencao:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, titulo, tipo, data_prevista, descricao, status,
                       prazo_estimado, criado_por
                FROM manutencao
                WHERE id = %s
                """,
                (id_manutencao,),
            )
            linha = cursor.fetchone()
        if linha is None:
            raise NaoEncontradoErro("Manutenção não encontrada.")
        documentos = self.listar_documentos(id_manutencao)
        return self._mapear_manutencao(linha, documentos)

    def listar_em_acompanhamento(self) -> list[Manutencao]:
        marcadores = ", ".join(["%s"] * len(self.STATUS_ACOMPANHAMENTO))
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                f"""
                SELECT id, titulo, tipo, data_prevista, descricao, status,
                       prazo_estimado, criado_por
                FROM manutencao
                WHERE status IN ({marcadores})
                ORDER BY data_prevista, prazo_estimado, id
                """,
                self.STATUS_ACOMPANHAMENTO,
            )
            linhas = cursor.fetchall()
        return [self._mapear_manutencao(linha, []) for linha in linhas]

    def listar(self) -> list[Manutencao]:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, titulo, tipo, data_prevista, descricao, status,
                       prazo_estimado, criado_por
                FROM manutencao
                ORDER BY data_prevista, prazo_estimado, id
                """
            )
            linhas = cursor.fetchall()
        return [self._mapear_manutencao(linha, []) for linha in linhas]

    def buscar_por_ids(self, ids: Sequence[int]) -> list[Manutencao]:
        ids_unicos = tuple(dict.fromkeys(ids))
        if not ids_unicos:
            return []
        marcadores = ", ".join(["%s"] * len(ids_unicos))
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                f"""
                SELECT id, titulo, tipo, data_prevista, descricao, status,
                       prazo_estimado, criado_por
                FROM manutencao
                WHERE id IN ({marcadores})
                """,
                ids_unicos,
            )
            linhas = cursor.fetchall()
        por_id = {
            linha["id"]: self._mapear_manutencao(linha, []) for linha in linhas
        }
        return [por_id[item] for item in ids_unicos if item in por_id]

    def adicionar_documento(self, documento: Documento) -> Documento:
        with _cursor(self._conexao) as cursor:
            cursor.execute(
                """
                INSERT INTO documento_manutencao (
                    manutencao_id, tipo_documento, nome_original,
                    nome_armazenado, mime_type, extensao, tamanho_bytes,
                    publico, criado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    documento.id_manutencao,
                    documento.tipo_documento.value,
                    documento.nome_original,
                    documento.nome_armazenado,
                    documento.mime_type,
                    documento.extensao,
                    documento.tamanho_bytes,
                    documento.publico,
                    _para_mysql(documento.criado_em),
                ),
            )
            documento.id_documento = cursor.lastrowid
        return documento

    def buscar_documento(self, id_documento: int) -> Documento:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, manutencao_id, tipo_documento, nome_original,
                       nome_armazenado, mime_type, extensao, tamanho_bytes,
                       publico, criado_em
                FROM documento_manutencao
                WHERE id = %s
                """,
                (id_documento,),
            )
            linha = cursor.fetchone()
        if linha is None:
            raise NaoEncontradoErro("Documento não encontrado.")
        return self._mapear_documento(linha)

    def listar_documentos(
        self, id_manutencao: int, *, somente_publicos: bool = False
    ) -> list[Documento]:
        filtro = " AND publico = TRUE" if somente_publicos else ""
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                f"""
                SELECT id, manutencao_id, tipo_documento, nome_original,
                       nome_armazenado, mime_type, extensao, tamanho_bytes,
                       publico, criado_em
                FROM documento_manutencao
                WHERE manutencao_id = %s{filtro}
                ORDER BY criado_em, id
                """,
                (id_manutencao,),
            )
            return [self._mapear_documento(linha) for linha in cursor.fetchall()]

    @staticmethod
    def _mapear_manutencao(
        linha: dict[str, Any], documentos: list[Documento]
    ) -> Manutencao:
        data_prevista: date = linha["data_prevista"]
        prazo_estimado: date = linha["prazo_estimado"]
        return Manutencao(
            id_manutencao=linha["id"],
            titulo=linha["titulo"],
            tipo=linha["tipo"],
            data_prevista=data_prevista,
            descricao=linha["descricao"],
            status=StatusManutencao(linha["status"]),
            prazo_estimado=prazo_estimado,
            criado_por=linha["criado_por"],
            _documentos=documentos,
        )

    @staticmethod
    def _mapear_documento(linha: dict[str, Any]) -> Documento:
        return Documento(
            id_documento=linha["id"],
            id_manutencao=linha["manutencao_id"],
            tipo_documento=TipoDocumento(linha["tipo_documento"]),
            nome_original=linha["nome_original"],
            nome_armazenado=linha["nome_armazenado"],
            mime_type=linha["mime_type"],
            extensao=linha["extensao"],
            tamanho_bytes=linha["tamanho_bytes"],
            publico=bool(linha["publico"]),
            criado_em=_do_mysql(linha["criado_em"]),
        )


class RepositorioChamadoMySQL:
    def __init__(self, conexao: MySQLConnection) -> None:
        self._conexao = conexao

    def adicionar(self, chamado: Chamado) -> Chamado:
        try:
            with _cursor(self._conexao) as cursor:
                cursor.execute(
                    """
                    INSERT INTO chamado_mudanca (
                        morador_id, protocolo, localizacao, descricao,
                        status, criado_em
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        chamado.id_morador,
                        chamado.protocolo,
                        chamado.localizacao,
                        chamado.descricao,
                        chamado.status.value,
                        _para_mysql(chamado.criado_em),
                    ),
                )
                chamado.id_chamado = cursor.lastrowid
                for foto in chamado.fotos:
                    cursor.execute(
                        """
                        INSERT INTO foto_chamado (
                            chamado_id, nome_original, nome_armazenado,
                            mime_type, extensao, tamanho_bytes, criado_em
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            chamado.id_chamado,
                            foto.nome_original,
                            foto.nome_armazenado,
                            foto.mime_type,
                            foto.extensao,
                            foto.tamanho_bytes,
                            _para_mysql(foto.criado_em),
                        ),
                    )
                    foto.id_foto = cursor.lastrowid
                    foto.id_chamado = chamado.id_chamado
        except IntegrityError as erro:
            if erro.errno == 1062 and "uq_chamado_protocolo" in str(erro):
                raise ConflitoErro("Já existe um chamado com este protocolo.") from erro
            raise
        return chamado

    def buscar_por_protocolo(self, protocolo: str) -> ReporteRegistro:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT c.id, c.morador_id, c.protocolo, c.localizacao,
                       c.descricao, c.status, c.criado_em,
                       u.nome AS nome_morador
                FROM chamado_mudanca AS c
                INNER JOIN usuario AS u ON u.id = c.morador_id
                WHERE c.protocolo = %s
                """,
                (protocolo,),
            )
            linha = cursor.fetchone()
        if linha is None:
            raise NaoEncontradoErro("Chamado não encontrado.")
        return ReporteRegistro(
            chamado=self._mapear_chamado(
                linha, self._listar_fotos(linha["id"])
            ),
            nome_morador=linha["nome_morador"],
        )

    def buscar_por_id(self, id_chamado: int) -> Chamado:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, morador_id, protocolo, localizacao, descricao,
                       status, criado_em
                FROM chamado_mudanca
                WHERE id = %s
                """,
                (id_chamado,),
            )
            linha = cursor.fetchone()
        if linha is None:
            raise NaoEncontradoErro("Reporte não encontrado.")
        return self._mapear_chamado(linha, self._listar_fotos(id_chamado))

    def listar_paginado(
        self,
        *,
        limite: int,
        deslocamento: int,
        id_morador: int | None = None,
        protocolo: str = "",
        nome_morador: str = "",
        localizacao: str = "",
        status: str | None = None,
        criado_de: datetime | None = None,
        criado_ate: datetime | None = None,
    ) -> list[ReporteResumoRegistro]:
        filtro, parametros = self._filtros_listagem(
            id_morador=id_morador,
            protocolo=protocolo,
            nome_morador=nome_morador,
            localizacao=localizacao,
            status=status,
            criado_de=criado_de,
            criado_ate=criado_ate,
        )
        parametros.extend((limite, deslocamento))
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                f"""
                SELECT c.id, c.morador_id, c.protocolo, c.localizacao,
                       c.descricao, c.status, c.criado_em,
                       u.nome AS nome_morador
                FROM chamado_mudanca AS c
                INNER JOIN usuario AS u ON u.id = c.morador_id
                {filtro}
                ORDER BY c.criado_em DESC, c.id DESC
                LIMIT %s OFFSET %s
                """,
                tuple(parametros),
            )
            linhas = cursor.fetchall()
        return [
            ReporteResumoRegistro(
                id_chamado=linha["id"],
                id_morador=linha["morador_id"],
                nome_morador=linha["nome_morador"],
                protocolo=linha["protocolo"],
                localizacao=linha["localizacao"],
                status=StatusChamado(linha["status"]),
                criado_em=_do_mysql(linha["criado_em"]),
            )
            for linha in linhas
        ]

    def contar(
        self,
        *,
        id_morador: int | None = None,
        protocolo: str = "",
        nome_morador: str = "",
        localizacao: str = "",
        status: str | None = None,
        criado_de: datetime | None = None,
        criado_ate: datetime | None = None,
    ) -> int:
        filtro, parametros = self._filtros_listagem(
            id_morador=id_morador,
            protocolo=protocolo,
            nome_morador=nome_morador,
            localizacao=localizacao,
            status=status,
            criado_de=criado_de,
            criado_ate=criado_ate,
        )
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM chamado_mudanca AS c
                INNER JOIN usuario AS u ON u.id = c.morador_id
                {filtro}
                """,
                tuple(parametros),
            )
            linha = cursor.fetchone()
        return int(linha["total"])

    @staticmethod
    def _filtros_listagem(
        *,
        id_morador: int | None,
        protocolo: str,
        nome_morador: str,
        localizacao: str,
        status: str | None,
        criado_de: datetime | None,
        criado_ate: datetime | None,
    ) -> tuple[str, list[Any]]:
        condicoes: list[str] = []
        parametros: list[Any] = []
        if id_morador is not None:
            condicoes.append("c.morador_id = %s")
            parametros.append(id_morador)
        if protocolo:
            condicoes.append("c.protocolo LIKE %s")
            parametros.append(f"%{protocolo}%")
        if nome_morador:
            condicoes.append("u.nome LIKE %s")
            parametros.append(f"%{nome_morador}%")
        if localizacao:
            condicoes.append("c.localizacao LIKE %s")
            parametros.append(f"%{localizacao}%")
        if status:
            condicoes.append("c.status = %s")
            parametros.append(status)
        if criado_de is not None:
            condicoes.append("c.criado_em >= %s")
            parametros.append(_para_mysql(criado_de))
        if criado_ate is not None:
            condicoes.append("c.criado_em < %s")
            parametros.append(_para_mysql(criado_ate))
        clausula = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
        return clausula, parametros

    def buscar_foto(self, id_foto: int) -> FotoChamado:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, chamado_id, nome_original, nome_armazenado,
                       mime_type, extensao, tamanho_bytes, criado_em
                FROM foto_chamado
                WHERE id = %s
                """,
                (id_foto,),
            )
            linha = cursor.fetchone()
        if linha is None:
            raise NaoEncontradoErro("Foto de reporte não encontrada.")
        return self._mapear_foto(linha)

    def _listar_fotos(self, id_chamado: int) -> list[FotoChamado]:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, chamado_id, nome_original, nome_armazenado,
                       mime_type, extensao, tamanho_bytes, criado_em
                FROM foto_chamado
                WHERE chamado_id = %s
                ORDER BY id
                """,
                (id_chamado,),
            )
            linhas = cursor.fetchall()
        return [self._mapear_foto(linha) for linha in linhas]

    @staticmethod
    def _mapear_foto(linha: dict[str, Any]) -> FotoChamado:
        return FotoChamado(
            id_foto=linha["id"],
            id_chamado=linha["chamado_id"],
            nome_original=linha["nome_original"],
            nome_armazenado=linha["nome_armazenado"],
            mime_type=linha["mime_type"],
            extensao=linha["extensao"],
            tamanho_bytes=linha["tamanho_bytes"],
            criado_em=_do_mysql(linha["criado_em"]),
        )

    @staticmethod
    def _mapear_chamado(
        linha: dict[str, Any], fotos: list[FotoChamado]
    ) -> Chamado:
        return Chamado(
            id_chamado=linha["id"],
            id_morador=linha["morador_id"],
            protocolo=linha["protocolo"],
            localizacao=linha["localizacao"],
            descricao=linha["descricao"],
            status=StatusChamado(linha["status"]),
            criado_em=_do_mysql(linha["criado_em"]),
            _fotos=fotos,
            _maximo_fotos=max(5, len(fotos)),
        )


class RepositorioVotacaoMySQL:
    def __init__(self, conexao: MySQLConnection) -> None:
        self._conexao = conexao

    def adicionar(self, votacao: Votacao) -> Votacao:
        with _cursor(self._conexao) as cursor:
            cursor.execute(
                """
                INSERT INTO votacao (data_inicio, data_fim, criado_por)
                VALUES (%s, %s, %s)
                """,
                (
                    _para_mysql(votacao.data_inicio),
                    _para_mysql(votacao.data_fim),
                    votacao.criado_por,
                ),
            )
            votacao.id_votacao = cursor.lastrowid
            for opcao in votacao.opcoes:
                cursor.execute(
                    """
                    INSERT INTO opcao_votacao (votacao_id, manutencao_id)
                    VALUES (%s, %s)
                    """,
                    (votacao.id_votacao, opcao.id_manutencao),
                )
                opcao.id_opcao = cursor.lastrowid
                opcao.id_votacao = votacao.id_votacao
        return votacao

    def buscar_por_id(self, id_votacao: int) -> Votacao:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, data_inicio, data_fim, criado_por
                FROM votacao
                WHERE id = %s
                """,
                (id_votacao,),
            )
            linha = cursor.fetchone()
        if linha is None:
            raise NaoEncontradoErro("Votação não encontrada.")
        return Votacao(
            id_votacao=linha["id"],
            data_inicio=_do_mysql(linha["data_inicio"]),
            data_fim=_do_mysql(linha["data_fim"]),
            criado_por=linha["criado_por"],
            _opcoes=self._listar_opcoes(id_votacao),
            _votos=self._listar_votos(id_votacao),
        )

    def listar(self) -> list[Votacao]:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, data_inicio, data_fim, criado_por
                FROM votacao
                ORDER BY data_inicio DESC, id DESC
                """
            )
            linhas_votacoes = cursor.fetchall()
        if not linhas_votacoes:
            return []

        ids = tuple(linha["id"] for linha in linhas_votacoes)
        marcadores = ", ".join(["%s"] * len(ids))
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                f"""
                SELECT id, votacao_id, manutencao_id
                FROM opcao_votacao
                WHERE votacao_id IN ({marcadores})
                ORDER BY votacao_id, id
                """,
                ids,
            )
            linhas_opcoes = cursor.fetchall()
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                f"""
                SELECT id, votacao_id, opcao_id, morador_id, votado_em
                FROM voto
                WHERE votacao_id IN ({marcadores})
                ORDER BY votacao_id, id
                """,
                ids,
            )
            linhas_votos = cursor.fetchall()

        opcoes: dict[int, list[OpcaoVotacao]] = {item: [] for item in ids}
        votos: dict[int, list[Voto]] = {item: [] for item in ids}
        for linha in linhas_opcoes:
            opcoes[linha["votacao_id"]].append(
                OpcaoVotacao(
                    id_opcao=linha["id"],
                    id_votacao=linha["votacao_id"],
                    id_manutencao=linha["manutencao_id"],
                )
            )
        for linha in linhas_votos:
            votos[linha["votacao_id"]].append(
                Voto(
                    id_voto=linha["id"],
                    id_votacao=linha["votacao_id"],
                    id_opcao=linha["opcao_id"],
                    id_morador=linha["morador_id"],
                    votado_em=_do_mysql(linha["votado_em"]),
                )
            )
        return [
            Votacao(
                id_votacao=linha["id"],
                data_inicio=_do_mysql(linha["data_inicio"]),
                data_fim=_do_mysql(linha["data_fim"]),
                criado_por=linha["criado_por"],
                _opcoes=opcoes[linha["id"]],
                _votos=votos[linha["id"]],
            )
            for linha in linhas_votacoes
        ]

    def adicionar_voto(self, voto: Voto) -> Voto:
        try:
            with _cursor(self._conexao) as cursor:
                cursor.execute(
                    """
                    INSERT INTO voto (
                        votacao_id, opcao_id, morador_id, votado_em
                    ) VALUES (%s, %s, %s, %s)
                    """,
                    (
                        voto.id_votacao,
                        voto.id_opcao,
                        voto.id_morador,
                        _para_mysql(voto.votado_em),
                    ),
                )
                voto.id_voto = cursor.lastrowid
        except IntegrityError as erro:
            if erro.errno == 1062:
                raise ConflitoErro("O morador já votou nesta votação.") from erro
            raise
        return voto

    def _listar_opcoes(self, id_votacao: int) -> list[OpcaoVotacao]:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, votacao_id, manutencao_id
                FROM opcao_votacao
                WHERE votacao_id = %s
                ORDER BY id
                """,
                (id_votacao,),
            )
            return [
                OpcaoVotacao(
                    id_opcao=linha["id"],
                    id_votacao=linha["votacao_id"],
                    id_manutencao=linha["manutencao_id"],
                )
                for linha in cursor.fetchall()
            ]

    def _listar_votos(self, id_votacao: int) -> list[Voto]:
        with _cursor(self._conexao, dicionario=True) as cursor:
            cursor.execute(
                """
                SELECT id, votacao_id, opcao_id, morador_id, votado_em
                FROM voto
                WHERE votacao_id = %s
                ORDER BY id
                """,
                (id_votacao,),
            )
            return [
                Voto(
                    id_voto=linha["id"],
                    id_votacao=linha["votacao_id"],
                    id_opcao=linha["opcao_id"],
                    id_morador=linha["morador_id"],
                    votado_em=_do_mysql(linha["votado_em"]),
                )
                for linha in cursor.fetchall()
            ]
