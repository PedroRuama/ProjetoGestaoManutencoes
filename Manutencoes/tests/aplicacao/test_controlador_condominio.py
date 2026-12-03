from datetime import date, datetime, timedelta, timezone
from io import BytesIO
import unittest

from condominio.aplicacao import (
    AnexoDocumentoEntrada,
    Ator,
    CadastroManutencaoEntrada,
    ChamadoMudancaEntrada,
    ControladorCondominio,
    FiltroReportes,
    VotacaoPrioridadeEntrada,
)
from condominio.dominio import (
    ArquivoEntrada,
    ConflitoErro,
    NaoEncontradoErro,
    PermissaoErro,
    PoliticaUpload,
    TipoDocumento,
    ValidacaoErro,
    VotacaoEncerradaErro,
)
from condominio.infra.armazenamento import Armazenamentos
from condominio.infra.banco.repositorios import UsuarioRegistro
from tests.aplicacao.fakes import (
    ArmazenamentoFake,
    RepositorioUsuariosFake,
    UnidadeTrabalhoFake,
)


AGORA = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


class ControladorCondominioTest(unittest.TestCase):
    def setUp(self):
        usuarios = RepositorioUsuariosFake([
            UsuarioRegistro(1, "Morador", "MORADOR", True),
            UsuarioRegistro(2, "Síndica", "SINDICO", True),
            UsuarioRegistro(3, "Inativo", "MORADOR", False),
            UsuarioRegistro(4, "Outro morador", "MORADOR", True),
        ])
        self.uow = UnidadeTrabalhoFake(usuarios)
        self.documentos = ArmazenamentoFake(".pdf", "application/pdf")
        self.fotos = ArmazenamentoFake(".png", "image/png")
        politica_documentos = PoliticaUpload(
            frozenset({"application/pdf"}), frozenset({".pdf"}), 10 * 1024 * 1024
        )
        politica_fotos = PoliticaUpload(
            frozenset({"image/png"}), frozenset({".png"}), 10 * 1024 * 1024
        )
        self.controlador = ControladorCondominio(
            lambda: self.uow,
            Armazenamentos(
                self.documentos,
                self.fotos,
                politica_documentos,
                politica_fotos,
            ),
            relogio=lambda: AGORA,
        )

    def arquivo(self, nome="arquivo.png"):
        return ArquivoEntrada(nome, "ignorado", 100, BytesIO(b"conteudo"))

    def cadastrar(self):
        return self.controlador.cadastrar_manutencao(
            CadastroManutencaoEntrada(
                "Elevador", "Preventiva", date(2026, 12, 2),
                "Revisão completa", date(2026, 12, 3)
            ),
            Ator(2),
        )

    def test_cadastro_autoriza_gestao_e_rejeita_morador_data_passada(self):
        criado = self.cadastrar()
        self.assertEqual(criado.status.value, "AGENDADA")
        with self.assertRaises(PermissaoErro):
            self.controlador.cadastrar_manutencao(
                CadastroManutencaoEntrada(
                    "X", "Y", date(2026, 12, 2), "Z", date(2026, 12, 2)
                ), Ator(1)
            )
        with self.assertRaises(ValidacaoErro):
            self.controlador.cadastrar_manutencao(
                CadastroManutencaoEntrada(
                    "X", "Y", date(2026, 11, 30), "Z", date(2026, 12, 2)
                ), Ator(2)
            )

    def test_documento_interno_eh_filtrado_e_download_negado_ao_morador(self):
        manutencao = self.cadastrar()
        documento = self.controlador.anexar_documento(
            manutencao.id_manutencao,
            AnexoDocumentoEntrada(TipoDocumento.ORCAMENTO, self.arquivo("a.pdf"), False),
            Ator(2),
        )
        detalhe = self.controlador.detalhar_manutencao(manutencao.id_manutencao, Ator(1))
        self.assertEqual(detalhe.documentos, ())
        with self.assertRaises(PermissaoErro):
            self.controlador.baixar_documento(documento.id_documento, Ator(1))
        self.assertEqual(
            self.controlador.baixar_documento(documento.id_documento, Ator(2)).conteudo.read(),
            b"conteudo",
        )

    def test_falha_de_commit_compensa_documento(self):
        manutencao = self.cadastrar()
        self.uow.falhar_commit = True
        with self.assertRaisesRegex(RuntimeError, "commit"):
            self.controlador.anexar_documento(
                manutencao.id_manutencao,
                AnexoDocumentoEntrada(TipoDocumento.ORCAMENTO, self.arquivo("a.pdf"), True),
                Ator(2),
            )
        self.assertEqual(len(self.documentos.removidos), 1)

    def test_chamado_compensa_fotos_em_falha_parcial(self):
        self.fotos.falhar_no_salvamento = 2
        entrada = ChamadoMudancaEntrada(
            "Garagem", "Há infiltração extensa na parede.",
            (self.arquivo(), self.arquivo("b.png")),
        )
        with self.assertRaisesRegex(RuntimeError, "storage"):
            self.controlador.abrir_chamado_mudanca(entrada, Ator(1))
        self.assertEqual(self.fotos.removidos, [self.fotos.salvos[0].nome_armazenado])

    def test_reporte_pode_ser_consultado_pelo_autor_e_gestao(self):
        criado = self.controlador.abrir_chamado_mudanca(
            ChamadoMudancaEntrada(
                "Garagem",
                "Há infiltração extensa na parede.",
                (self.arquivo(),),
            ),
            Ator(1),
        )

        pagina_autor = self.controlador.listar_reportes(Ator(1))
        self.assertEqual(len(pagina_autor.itens), 1)
        self.assertEqual(pagina_autor.itens[0].protocolo, criado.protocolo)
        self.assertEqual(self.controlador.listar_reportes(Ator(4)).itens, ())
        self.assertEqual(len(self.controlador.listar_reportes(Ator(2)).itens), 1)

        detalhe = self.controlador.detalhar_reporte(criado.protocolo, Ator(1))
        self.assertEqual(detalhe.localizacao, "Garagem")
        self.assertEqual(detalhe.nome_morador, "Morador 1")
        self.assertEqual(detalhe.criado_em.hour, 9)
        self.assertEqual(len(detalhe.fotos), 1)
        with self.assertRaises(PermissaoErro):
            self.controlador.detalhar_reporte(criado.protocolo, Ator(4))

        foto = self.controlador.baixar_foto_reporte(
            detalhe.fotos[0].id_foto, Ator(2)
        )
        self.assertEqual(foto.conteudo.read(), b"conteudo")
        with self.assertRaises(PermissaoErro):
            self.controlador.baixar_foto_reporte(
                detalhe.fotos[0].id_foto, Ator(4)
            )

    def test_listagem_de_reportes_eh_paginada(self):
        for indice in range(11):
            self.controlador.abrir_chamado_mudanca(
                ChamadoMudancaEntrada(
                    f"Bloco {indice}",
                    "Há infiltração extensa na parede.",
                    (self.arquivo(f"foto-{indice}.png"),),
                ),
                Ator(1),
            )
        primeira = self.controlador.listar_reportes(Ator(1), pagina=1)
        segunda = self.controlador.listar_reportes(Ator(1), pagina=2)
        self.assertEqual(len(primeira.itens), 10)
        self.assertEqual(len(segunda.itens), 1)
        self.assertEqual(primeira.total_paginas, 2)
        with self.assertRaises(ValidacaoErro):
            self.controlador.listar_reportes(Ator(1), pagina=0)
        with self.assertRaises(NaoEncontradoErro) as contexto:
            self.controlador.listar_reportes(Ator(1), pagina=3)
        self.assertEqual(str(contexto.exception), "Página de reportes não encontrada.")

        filtrada = self.controlador.listar_reportes(
            Ator(2),
            filtros=FiltroReportes(
                protocolo=primeira.itens[0].protocolo,
                nome_morador="Morador 1",
                localizacao="Bloco",
            ),
        )
        self.assertEqual(len(filtrada.itens), 1)

    def test_votacao_voto_unico_e_resultado_somente_encerrado(self):
        primeira = self.cadastrar()
        segunda = self.cadastrar()
        detalhe = self.controlador.levantar_votacao_prioridade(
            VotacaoPrioridadeEntrada(
                (primeira.id_manutencao, segunda.id_manutencao),
                AGORA + timedelta(hours=1),
            ), Ator(2)
        )
        self.assertIsNone(detalhe.resultado)
        self.assertEqual(
            tuple(opcao.titulo_manutencao for opcao in detalhe.opcoes),
            ("Elevador", "Elevador"),
        )
        consultado = self.controlador.detalhar_votacao(detalhe.id_votacao, Ator(1))
        self.assertEqual(consultado.opcoes[0].titulo_manutencao, "Elevador")
        self.assertIsNone(consultado.id_opcao_votada)
        self.controlador.registrar_voto(detalhe.id_votacao, detalhe.opcoes[0].id_opcao, Ator(1))
        consultado_apos_voto = self.controlador.detalhar_votacao(detalhe.id_votacao, Ator(1))
        self.assertEqual(consultado_apos_voto.id_opcao_votada, detalhe.opcoes[0].id_opcao)
        self.assertEqual(
            consultado_apos_voto.votos_por_opcao,
            {detalhe.opcoes[0].id_opcao: 1, detalhe.opcoes[1].id_opcao: 0},
        )
        self.assertIsNone(consultado_apos_voto.resultado)
        consultado_outro_ator = self.controlador.detalhar_votacao(detalhe.id_votacao, Ator(2))
        self.assertIsNone(consultado_outro_ator.id_opcao_votada)
        with self.assertRaises(ConflitoErro):
            self.controlador.registrar_voto(detalhe.id_votacao, detalhe.opcoes[1].id_opcao, Ator(1))
        with self.assertRaises(ConflitoErro):
            self.controlador.obter_resultado_votacao(detalhe.id_votacao, Ator(2))

        encerrado = ControladorCondominio(
            lambda: self.uow, self.controlador._armazenamentos,
            relogio=lambda: AGORA + timedelta(hours=2),
        )
        resultado = encerrado.obter_resultado_votacao(detalhe.id_votacao, Ator(1))
        self.assertEqual(tuple(resultado.values()), (1, 0))
        with self.assertRaises(VotacaoEncerradaErro):
            encerrado.registrar_voto(detalhe.id_votacao, detalhe.opcoes[1].id_opcao, Ator(1))

    def test_rejeita_usuario_inativo_relogio_ingenuo_e_quantidade_de_fotos(self):
        with self.assertRaises(PermissaoErro):
            self.controlador.listar_manutencoes_em_curso(Ator(3))
        with self.assertRaises(ValidacaoErro):
            self.controlador.abrir_chamado_mudanca(
                ChamadoMudancaEntrada("A", "descrição suficientemente longa", ()), Ator(1)
            )
        with self.assertRaises(ValidacaoErro):
            self.controlador.abrir_chamado_mudanca(
                ChamadoMudancaEntrada(
                    "A", "descrição suficientemente longa",
                    tuple(self.arquivo() for _ in range(6)),
                ),
                Ator(1),
            )
        controlador = ControladorCondominio(
            lambda: self.uow, self.controlador._armazenamentos,
            relogio=lambda: datetime(2026, 12, 1),
        )
        with self.assertRaises(RuntimeError):
            controlador.listar_votacoes(Ator(1))


if __name__ == "__main__":
    unittest.main()
