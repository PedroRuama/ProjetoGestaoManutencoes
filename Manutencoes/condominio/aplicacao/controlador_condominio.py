"""Facade dos casos de uso de manutenção do condomínio."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, time, timedelta, timezone
from types import MappingProxyType
from typing import Any
from zoneinfo import ZoneInfo

from condominio.aplicacao.dtos import (
    AnexoDocumentoEntrada,
    Ator,
    CadastroManutencaoEntrada,
    ChamadoCriado,
    ChamadoMudancaEntrada,
    DocumentoDownload,
    DocumentoResumo,
    FotoChamadoDownload,
    FotoChamadoResumo,
    FiltroReportes,
    ManutencaoDetalhe,
    ManutencaoResumo,
    OpcaoVotacaoResumo,
    PaginaReportes,
    ReporteDetalhe,
    ReporteResumo,
    VotacaoDetalhe,
    VotacaoPrioridadeEntrada,
    VotacaoResumo,
    VotoRegistrado,
    UsuarioDemonstrativo,
)
from condominio.dominio import (
    Chamado,
    Documento,
    FotoChamado,
    Manutencao,
    NaoEncontradoErro,
    OpcaoVotacao,
    PermissaoErro,
    StatusVotacao,
    ValidacaoErro,
    Votacao,
)
from condominio.infra.armazenamento import Armazenamentos


PAPEIS_GESTAO = frozenset({"SINDICO", "ADMINISTRADOR"})
PAPEL_MORADOR = frozenset({"MORADOR"})
REPORTES_POR_PAGINA = 10


def agora_utc() -> datetime:
    return datetime.now(timezone.utc)


class ControladorCondominio:
    def __init__(
        self,
        fabrica_unidade_trabalho: Callable[[], Any],
        armazenamentos: Armazenamentos,
        *,
        relogio: Callable[[], datetime] = agora_utc,
        timezone_condominio: ZoneInfo = ZoneInfo("America/Sao_Paulo"),
        maximo_fotos: int = 5,
        logger: logging.Logger | None = None,
    ) -> None:
        if maximo_fotos <= 0:
            raise ValidacaoErro("O limite de fotos deve ser positivo.")
        self._fabrica_uow = fabrica_unidade_trabalho
        self._armazenamentos = armazenamentos
        self._relogio = relogio
        self._timezone = timezone_condominio
        self._maximo_fotos = maximo_fotos
        self._logger = logger or logging.getLogger(__name__)

    def listar_usuarios_demonstrativos(self) -> tuple[UsuarioDemonstrativo, ...]:
        with self._fabrica_uow() as uow:
            usuarios = uow.usuarios.listar_ativos()
        return tuple(
            UsuarioDemonstrativo(item.id_usuario, item.nome, item.papel)
            for item in usuarios
        )

    def obter_usuario_demonstrativo(self, ator: Ator) -> UsuarioDemonstrativo:
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator)
        return UsuarioDemonstrativo(
            id_usuario=usuario.id_usuario,
            nome=usuario.nome,
            papel=usuario.papel,
        )

    def obter_agora_condominio(self) -> datetime:
        return self._agora().astimezone(self._timezone)

    def validar_acesso_gestao(self, ator: Ator) -> None:
        with self._fabrica_uow() as uow:
            self._obter_usuario_autorizado(uow, ator, PAPEIS_GESTAO)

    def validar_acesso_morador(self, ator: Ator) -> None:
        with self._fabrica_uow() as uow:
            self._obter_usuario_autorizado(uow, ator, PAPEL_MORADOR)

    def cadastrar_manutencao(
        self, entrada: CadastroManutencaoEntrada, ator: Ator
    ) -> ManutencaoDetalhe:
        agora = self._agora()
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator, PAPEIS_GESTAO)
            manutencao = Manutencao.criar(
                titulo=entrada.titulo,
                tipo=entrada.tipo,
                data_prevista=entrada.data_prevista,
                descricao=entrada.descricao,
                prazo_estimado=entrada.prazo_estimado,
                criado_por=usuario.id_usuario,
                hoje=agora.astimezone(self._timezone).date(),
            )
            uow.manutencoes.adicionar(manutencao)
            uow.commit()
        return self._manutencao_detalhe(manutencao, manutencao.documentos)

    def anexar_documento(
        self, id_manutencao: int, entrada: AnexoDocumentoEntrada, ator: Ator
    ) -> DocumentoResumo:
        agora = self._agora()
        nome_salvo: str | None = None
        try:
            with self._fabrica_uow() as uow:
                self._obter_usuario_autorizado(uow, ator, PAPEIS_GESTAO)
                manutencao = uow.manutencoes.buscar_por_id(id_manutencao)
                salvo = self._armazenamentos.documentos.salvar(entrada.arquivo)
                nome_salvo = salvo.nome_armazenado
                documento = Documento.criar_metadados(
                    id_manutencao=manutencao.id_manutencao,
                    tipo_documento=entrada.tipo_documento,
                    nome_original=salvo.nome_original,
                    nome_armazenado=salvo.nome_armazenado,
                    mime_type=salvo.mime_type,
                    extensao=salvo.extensao,
                    tamanho_bytes=salvo.tamanho_bytes,
                    publico=entrada.publico,
                    criado_em=agora,
                    politica=self._armazenamentos.politica_documentos,
                )
                manutencao.adicionar_documento(documento)
                uow.manutencoes.adicionar_documento(documento)
                uow.commit()
        except Exception:
            if nome_salvo is not None:
                self._compensar(self._armazenamentos.documentos, (nome_salvo,))
            raise
        return self._documento_resumo(documento)

    def listar_manutencoes_em_curso(
        self, ator: Ator
    ) -> tuple[ManutencaoResumo, ...]:
        with self._fabrica_uow() as uow:
            self._obter_usuario_autorizado(uow, ator)
            itens = uow.manutencoes.listar_em_acompanhamento()
        return tuple(self._manutencao_resumo(item) for item in itens)

    def listar_manutencoes_para_votacao(
        self, ator: Ator
    ) -> tuple[ManutencaoResumo, ...]:
        with self._fabrica_uow() as uow:
            self._obter_usuario_autorizado(uow, ator, PAPEIS_GESTAO)
            itens = uow.manutencoes.listar()
        return tuple(self._manutencao_resumo(item) for item in itens)

    def detalhar_manutencao(
        self, id_manutencao: int, ator: Ator
    ) -> ManutencaoDetalhe:
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator)
            manutencao = uow.manutencoes.buscar_por_id(id_manutencao)
        documentos = (
            manutencao.documentos
            if usuario.papel in PAPEIS_GESTAO
            else tuple(item for item in manutencao.documentos if item.publico)
        )
        return self._manutencao_detalhe(manutencao, documentos)

    def baixar_documento(
        self, id_documento: int, ator: Ator
    ) -> DocumentoDownload:
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator)
            documento = uow.manutencoes.buscar_documento(id_documento)
            if not documento.publico and usuario.papel not in PAPEIS_GESTAO:
                raise PermissaoErro("O usuário não pode acessar este documento.")
            conteudo = self._armazenamentos.documentos.abrir(
                documento.nome_armazenado
            )
        return DocumentoDownload(
            nome_original=documento.nome_original,
            mime_type=documento.mime_type,
            tamanho_bytes=documento.tamanho_bytes,
            conteudo=conteudo,
        )

    def abrir_chamado_mudanca(
        self, entrada: ChamadoMudancaEntrada, ator: Ator
    ) -> ChamadoCriado:
        if not 1 <= len(entrada.fotos) <= self._maximo_fotos:
            raise ValidacaoErro(
                f"Informe entre uma e {self._maximo_fotos} fotos."
            )
        agora = self._agora()
        salvos = []
        try:
            with self._fabrica_uow() as uow:
                usuario = self._obter_usuario_autorizado(uow, ator, PAPEL_MORADOR)
                for arquivo in entrada.fotos:
                    salvos.append(self._armazenamentos.fotos.salvar(arquivo))
                fotos = tuple(
                    FotoChamado.criar_metadados(
                        id_chamado=None,
                        nome_original=item.nome_original,
                        nome_armazenado=item.nome_armazenado,
                        mime_type=item.mime_type,
                        extensao=item.extensao,
                        tamanho_bytes=item.tamanho_bytes,
                        criado_em=agora,
                        politica=self._armazenamentos.politica_fotos,
                    )
                    for item in salvos
                )
                chamado = Chamado.abrir(
                    id_morador=usuario.id_usuario,
                    localizacao=entrada.localizacao,
                    descricao=entrada.descricao,
                    fotos=fotos,
                    criado_em=agora,
                    maximo_fotos=self._maximo_fotos,
                )
                uow.chamados.adicionar(chamado)
                uow.commit()
        except Exception:
            self._compensar(
                self._armazenamentos.fotos,
                (item.nome_armazenado for item in salvos),
            )
            raise
        return ChamadoCriado(
            id_chamado=self._id_persistido(chamado.id_chamado, "chamado"),
            protocolo=chamado.protocolo,
        )

    def listar_reportes(
        self,
        ator: Ator,
        *,
        pagina: int = 1,
        filtros: FiltroReportes | None = None,
    ) -> PaginaReportes:
        if not isinstance(pagina, int) or isinstance(pagina, bool) or pagina <= 0:
            raise ValidacaoErro("A página deve ser um inteiro positivo.")
        filtros = filtros or FiltroReportes()
        criado_de = (
            datetime.combine(
                filtros.data_inicio, time.min, tzinfo=self._timezone
            )
            if filtros.data_inicio
            else None
        )
        criado_ate = (
            datetime.combine(
                filtros.data_fim + timedelta(days=1),
                time.min,
                tzinfo=self._timezone,
            )
            if filtros.data_fim
            else None
        )
        parametros_filtro = {
            "protocolo": filtros.protocolo.strip(),
            "nome_morador": filtros.nome_morador.strip(),
            "localizacao": filtros.localizacao.strip(),
            "status": filtros.status.value if filtros.status else None,
            "criado_de": criado_de,
            "criado_ate": criado_ate,
        }
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator)
            id_morador = (
                usuario.id_usuario if usuario.papel == "MORADOR" else None
            )
            if usuario.papel not in PAPEIS_GESTAO | PAPEL_MORADOR:
                raise PermissaoErro("O usuário não pode consultar reportes.")
            total = uow.chamados.contar(
                id_morador=id_morador, **parametros_filtro
            )
            total_paginas = max(
                1,
                (total + REPORTES_POR_PAGINA - 1) // REPORTES_POR_PAGINA,
            )
            if pagina > total_paginas:
                raise NaoEncontradoErro("Página de reportes não encontrada.")
            itens = uow.chamados.listar_paginado(
                limite=REPORTES_POR_PAGINA,
                deslocamento=(pagina - 1) * REPORTES_POR_PAGINA,
                id_morador=id_morador,
                **parametros_filtro,
            )
        return PaginaReportes(
            itens=tuple(
                ReporteResumo(
                    id_chamado=item.id_chamado,
                    id_morador=item.id_morador,
                    nome_morador=item.nome_morador,
                    protocolo=item.protocolo,
                    localizacao=item.localizacao,
                    status=item.status,
                    criado_em=item.criado_em.astimezone(self._timezone),
                )
                for item in itens
            ),
            pagina=pagina,
            por_pagina=REPORTES_POR_PAGINA,
            total_itens=total,
            total_paginas=total_paginas,
        )

    def detalhar_reporte(self, protocolo: str, ator: Ator) -> ReporteDetalhe:
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator)
            registro = uow.chamados.buscar_por_protocolo(protocolo)
            self._autorizar_reporte(usuario, registro.chamado)
        return self._reporte_detalhe(
            registro.chamado, registro.nome_morador
        )

    def baixar_foto_reporte(
        self, id_foto: int, ator: Ator
    ) -> FotoChamadoDownload:
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator)
            foto = uow.chamados.buscar_foto(id_foto)
            chamado = uow.chamados.buscar_por_id(
                self._id_persistido(foto.id_chamado, "chamado da foto")
            )
            self._autorizar_reporte(usuario, chamado)
            conteudo = self._armazenamentos.fotos.abrir(foto.nome_armazenado)
        return FotoChamadoDownload(
            nome_original=foto.nome_original,
            mime_type=foto.mime_type,
            tamanho_bytes=foto.tamanho_bytes,
            conteudo=conteudo,
        )

    def levantar_votacao_prioridade(
        self, entrada: VotacaoPrioridadeEntrada, ator: Ator
    ) -> VotacaoDetalhe:
        agora = self._agora()
        ids = tuple(entrada.ids_manutencao)
        if len(ids) != len(set(ids)):
            raise ValidacaoErro("As opções devem representar manutenções distintas.")
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator, PAPEIS_GESTAO)
            manutencoes = uow.manutencoes.buscar_por_ids(ids)
            encontrados = {item.id_manutencao for item in manutencoes}
            if set(ids) - encontrados:
                raise NaoEncontradoErro("Uma ou mais manutenções não existem.")
            votacao = Votacao.criar(
                opcoes=tuple(OpcaoVotacao(None, None, item) for item in ids),
                data_inicio=agora,
                data_fim=entrada.data_fim,
                criado_por=usuario.id_usuario,
                agora=agora,
            )
            uow.votacoes.adicionar(votacao)
            uow.commit()
        titulos = {item.id_manutencao: item.titulo for item in manutencoes}
        return self._votacao_detalhe(votacao, agora, titulos)

    def listar_votacoes(self, ator: Ator) -> tuple[VotacaoResumo, ...]:
        agora = self._agora()
        with self._fabrica_uow() as uow:
            self._obter_usuario_autorizado(uow, ator)
            votacoes = uow.votacoes.listar()
        return tuple(
            VotacaoResumo(
                id_votacao=self._id_persistido(item.id_votacao, "votação"),
                data_inicio=item.data_inicio,
                data_fim=item.data_fim,
                status=item.status(agora),
            )
            for item in votacoes
        )

    def detalhar_votacao(self, id_votacao: int, ator: Ator) -> VotacaoDetalhe:
        agora = self._agora()
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator)
            votacao = uow.votacoes.buscar_por_id(id_votacao)
            manutencoes = uow.manutencoes.buscar_por_ids(
                tuple(item.id_manutencao for item in votacao.opcoes)
            )
        titulos = {item.id_manutencao: item.titulo for item in manutencoes}
        id_opcao_votada = next(
            (
                voto.id_opcao
                for voto in votacao.votos
                if usuario.papel == "MORADOR"
                and voto.id_morador == usuario.id_usuario
            ),
            None,
        )
        return self._votacao_detalhe(
            votacao,
            agora,
            titulos,
            id_opcao_votada=id_opcao_votada,
        )

    def registrar_voto(
        self, id_votacao: int, id_opcao: int, ator: Ator
    ) -> VotoRegistrado:
        agora = self._agora()
        with self._fabrica_uow() as uow:
            usuario = self._obter_usuario_autorizado(uow, ator, PAPEL_MORADOR)
            votacao = uow.votacoes.buscar_por_id(id_votacao)
            opcao = next(
                (item for item in votacao.opcoes if item.id_opcao == id_opcao),
                None,
            )
            if opcao is None:
                raise ValidacaoErro("A opção não pertence à votação.")
            voto = votacao.registrar_voto(
                opcao=opcao, id_morador=usuario.id_usuario, agora=agora
            )
            uow.votacoes.adicionar_voto(voto)
            uow.commit()
        return VotoRegistrado(
            id_voto=self._id_persistido(voto.id_voto, "voto"),
            id_votacao=voto.id_votacao,
            id_opcao=voto.id_opcao,
            id_morador=voto.id_morador,
            votado_em=voto.votado_em,
        )

    def obter_resultado_votacao(
        self, id_votacao: int, ator: Ator
    ) -> Mapping[int, int]:
        agora = self._agora()
        with self._fabrica_uow() as uow:
            self._obter_usuario_autorizado(uow, ator)
            votacao = uow.votacoes.buscar_por_id(id_votacao)
        return MappingProxyType(dict(votacao.computar_resultado(agora)))

    def _agora(self) -> datetime:
        instante = self._relogio()
        if (
            not isinstance(instante, datetime)
            or instante.tzinfo is None
            or instante.utcoffset() is None
        ):
            raise RuntimeError("O relógio da aplicação deve possuir timezone.")
        return instante

    @staticmethod
    def _obter_usuario_autorizado(
        uow: Any, ator: Ator, papeis: frozenset[str] | None = None
    ) -> Any:
        usuario = uow.usuarios.buscar_por_id(ator.id_usuario)
        if not usuario.ativo:
            raise PermissaoErro("O usuário está inativo.")
        if papeis is not None and usuario.papel not in papeis:
            raise PermissaoErro("O usuário não pode executar esta operação.")
        return usuario

    def _compensar(self, armazenamento: Any, nomes: Iterable[str]) -> None:
        for nome in reversed(tuple(nomes)):
            try:
                armazenamento.remover(nome)
            except Exception:
                self._logger.exception("Falha ao compensar arquivo privado %s", nome)

    @staticmethod
    def _autorizar_reporte(usuario: Any, chamado: Chamado) -> None:
        if (
            usuario.papel not in PAPEIS_GESTAO
            and not (
                usuario.papel == "MORADOR"
                and chamado.id_morador == usuario.id_usuario
            )
        ):
            raise PermissaoErro("O usuário não pode acessar este reporte.")

    @staticmethod
    def _id_persistido(valor: int | None, entidade: str) -> int:
        if valor is None:
            raise RuntimeError(f"O repository não atribuiu o ID do {entidade}.")
        return valor

    @classmethod
    def _documento_resumo(cls, documento: Documento) -> DocumentoResumo:
        return DocumentoResumo(
            id_documento=cls._id_persistido(
                documento.id_documento, "documento"
            ),
            tipo_documento=documento.tipo_documento,
            nome_original=documento.nome_original,
            mime_type=documento.mime_type,
            tamanho_bytes=documento.tamanho_bytes,
            publico=documento.publico,
        )

    @classmethod
    def _manutencao_resumo(cls, manutencao: Manutencao) -> ManutencaoResumo:
        return ManutencaoResumo(
            id_manutencao=cls._id_persistido(
                manutencao.id_manutencao, "manutenção"
            ),
            titulo=manutencao.titulo,
            status=manutencao.status,
            data_prevista=manutencao.data_prevista,
            prazo_estimado=manutencao.prazo_estimado,
        )

    def _reporte_detalhe(
        self, chamado: Chamado, nome_morador: str
    ) -> ReporteDetalhe:
        return ReporteDetalhe(
            id_chamado=self._id_persistido(chamado.id_chamado, "reporte"),
            id_morador=chamado.id_morador,
            nome_morador=nome_morador,
            protocolo=chamado.protocolo,
            localizacao=chamado.localizacao,
            descricao=chamado.descricao,
            status=chamado.status,
            criado_em=chamado.criado_em.astimezone(self._timezone),
            fotos=tuple(
                FotoChamadoResumo(
                    id_foto=self._id_persistido(foto.id_foto, "foto"),
                    nome_original=foto.nome_original,
                    mime_type=foto.mime_type,
                    tamanho_bytes=foto.tamanho_bytes,
                )
                for foto in chamado.fotos
            ),
        )

    @classmethod
    def _manutencao_detalhe(
        cls, manutencao: Manutencao, documentos: Iterable[Documento]
    ) -> ManutencaoDetalhe:
        return ManutencaoDetalhe(
            id_manutencao=cls._id_persistido(
                manutencao.id_manutencao, "manutenção"
            ),
            titulo=manutencao.titulo,
            tipo=manutencao.tipo,
            data_prevista=manutencao.data_prevista,
            descricao=manutencao.descricao,
            status=manutencao.status,
            prazo_estimado=manutencao.prazo_estimado,
            documentos=tuple(cls._documento_resumo(item) for item in documentos),
        )

    @classmethod
    def _votacao_detalhe(
        cls,
        votacao: Votacao,
        agora: datetime,
        titulos_manutencao: Mapping[int, str],
        *,
        id_opcao_votada: int | None = None,
    ) -> VotacaoDetalhe:
        status = votacao.status(agora)
        votos_por_opcao = MappingProxyType(dict(votacao.contar_votos()))
        resultado = (
            votos_por_opcao
            if status is StatusVotacao.ENCERRADA
            else None
        )
        return VotacaoDetalhe(
            id_votacao=cls._id_persistido(votacao.id_votacao, "votação"),
            data_inicio=votacao.data_inicio,
            data_fim=votacao.data_fim,
            status=status,
            opcoes=tuple(
                OpcaoVotacaoResumo(
                    id_opcao=cls._id_persistido(item.id_opcao, "opção"),
                    id_manutencao=item.id_manutencao,
                    titulo_manutencao=titulos_manutencao[item.id_manutencao],
                )
                for item in votacao.opcoes
            ),
            votos_por_opcao=votos_por_opcao,
            resultado=resultado,
            id_opcao_votada=id_opcao_votada,
        )
