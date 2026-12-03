from datetime import date, datetime
from io import BytesIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from condominio import create_app
from condominio.aplicacao import (
    ChamadoCriado,
    DocumentoDownload,
    DocumentoResumo,
    FotoChamadoDownload,
    FotoChamadoResumo,
    PaginaReportes,
    ReporteDetalhe,
    ReporteResumo,
    UsuarioDemonstrativo,
)
from condominio.dominio import (
    PermissaoErro,
    StatusChamado,
    StatusManutencao,
    StatusVotacao,
    TipoDocumento,
    ValidacaoErro,
)


class ControladorHTTPFake:
    def __init__(self) -> None:
        self.chamadas = []
        self.erro = None
        self.id_opcao_votada = None
        self.votacao_encerrada = False
        self.erro_voto = None
        self.erro_download = None
        self.documento_mime_type = "application/pdf"
        self.documento_nome = "laudo.pdf"
        self.documento_conteudo = b"%PDF-ok"
        self.manutencoes_em_curso = ()
        self.documentos_detalhe = ()

    def _registrar(self, nome, *args):
        self.chamadas.append((nome, args))
        if self.erro is not None:
            raise self.erro

    def listar_usuarios_demonstrativos(self):
        self._registrar("listar_usuarios_demonstrativos")
        return (
            UsuarioDemonstrativo(1, "Moradora", "MORADOR"),
            UsuarioDemonstrativo(2, "Outro morador", "MORADOR"),
            UsuarioDemonstrativo(5, "Síndica", "SINDICO"),
        )

    def obter_usuario_demonstrativo(self, ator):
        self._registrar("obter_usuario_demonstrativo", ator)
        papel = "SINDICO" if ator.id_usuario == 5 else "MORADOR"
        nome = "Síndica" if papel == "SINDICO" else "Moradora"
        return UsuarioDemonstrativo(ator.id_usuario, nome, papel)

    def obter_agora_condominio(self):
        return datetime.fromisoformat("2026-12-01T12:00:00-03:00")

    def validar_acesso_gestao(self, ator):
        self._registrar("validar_acesso_gestao", ator)
        if ator.id_usuario != 5:
            raise PermissaoErro("Operação restrita à gestão.")

    def validar_acesso_morador(self, ator):
        self._registrar("validar_acesso_morador", ator)
        if ator.id_usuario == 5:
            raise PermissaoErro("Operação restrita a moradores.")

    def listar_manutencoes_em_curso(self, ator):
        self._registrar("listar_manutencoes_em_curso", ator)
        return self.manutencoes_em_curso

    def listar_manutencoes_para_votacao(self, ator):
        self._registrar("listar_manutencoes_para_votacao", ator)
        return ()

    def detalhar_manutencao(self, id_manutencao, ator):
        self._registrar("detalhar_manutencao", id_manutencao, ator)
        return SimpleNamespace(
            id_manutencao=id_manutencao,
            titulo="Elevador",
            tipo="Preventiva",
            data_prevista=date(2026, 12, 10),
            descricao="Revisão do elevador",
            status=StatusManutencao.AGENDADA,
            prazo_estimado=date(2026, 12, 12),
            documentos=self.documentos_detalhe,
        )

    def cadastrar_manutencao(self, entrada, ator):
        self._registrar("cadastrar_manutencao", entrada, ator)
        return SimpleNamespace(id_manutencao=7)

    def anexar_documento(self, id_manutencao, entrada, ator):
        self._registrar("anexar_documento", id_manutencao, entrada, ator)
        return SimpleNamespace(id_documento=8)

    def baixar_documento(self, id_documento, ator):
        self._registrar("baixar_documento", id_documento, ator)
        if self.erro_download is not None:
            raise self.erro_download
        return DocumentoDownload(
            self.documento_nome,
            self.documento_mime_type,
            8,
            BytesIO(self.documento_conteudo),
        )

    def abrir_chamado_mudanca(self, entrada, ator):
        self._registrar("abrir_chamado_mudanca", entrada, ator)
        if len(entrada.descricao.strip()) < 20:
            raise ValidacaoErro(
                "A descrição deve possuir ao menos 20 caracteres."
            )
        if not entrada.fotos:
            raise ValidacaoErro("Informe entre uma e 5 fotos.")
        return ChamadoCriado(3, "REP-TESTE")

    def listar_reportes(self, ator, *, pagina=1, filtros=None):
        self._registrar("listar_reportes", ator, pagina, filtros)
        item = ReporteResumo(
            3, 1, "Moradora", "REP-TESTE", "Garagem", StatusChamado.ABERTO,
            datetime.fromisoformat("2026-12-01T12:00:00-03:00"),
        )
        corresponde = not filtros or (
            (not filtros.protocolo or filtros.protocolo in item.protocolo)
            and (
                not filtros.nome_morador
                or filtros.nome_morador.lower() in item.nome_morador.lower()
            )
            and (
                not filtros.localizacao
                or filtros.localizacao.lower() in item.localizacao.lower()
            )
            and (not filtros.status or filtros.status is item.status)
        )
        itens = (item,) if ator.id_usuario in {1, 5} and corresponde else ()
        return PaginaReportes(itens, pagina, 10, len(itens), 1)

    def detalhar_reporte(self, protocolo, ator):
        self._registrar("detalhar_reporte", protocolo, ator)
        if ator.id_usuario not in {1, 5}:
            raise PermissaoErro("O usuário não pode acessar este reporte.")
        return ReporteDetalhe(
            3, 1, "Moradora", protocolo, "Garagem",
            "Infiltração extensa na parede.", StatusChamado.ABERTO,
            datetime.fromisoformat("2026-12-01T12:00:00-03:00"),
            (FotoChamadoResumo(4, "foto.png", "image/png", 8),),
        )

    def baixar_foto_reporte(self, id_foto, ator):
        self._registrar("baixar_foto_reporte", id_foto, ator)
        if ator.id_usuario not in {1, 5}:
            raise PermissaoErro("O usuário não pode acessar este reporte.")
        return FotoChamadoDownload(
            "foto.png", "image/png", 8, BytesIO(b"\x89PNG\r\n\x1a\n")
        )

    def listar_votacoes(self, ator):
        self._registrar("listar_votacoes", ator)
        return ()

    def detalhar_votacao(self, id_votacao, ator):
        self._registrar("detalhar_votacao", id_votacao, ator)
        status = (
            StatusVotacao.ENCERRADA
            if self.votacao_encerrada
            else StatusVotacao.ABERTA
        )
        resultado = {3: 1} if self.votacao_encerrada else None
        return SimpleNamespace(
            id_votacao=id_votacao,
            data_inicio=datetime.fromisoformat("2026-12-01T12:00:00-03:00"),
            data_fim=datetime.fromisoformat("2026-12-20T18:30:00-03:00"),
            status=status,
            opcoes=(SimpleNamespace(
                id_opcao=3,
                id_manutencao=7,
                titulo_manutencao="Elevador",
            ),),
            votos_por_opcao={3: 0 if not self.votacao_encerrada else 1},
            resultado=resultado,
            id_opcao_votada=self.id_opcao_votada,
        )

    def levantar_votacao_prioridade(self, entrada, ator):
        self._registrar("levantar_votacao_prioridade", entrada, ator)
        return SimpleNamespace(id_votacao=9)

    def registrar_voto(self, id_votacao, id_opcao, ator):
        self._registrar("registrar_voto", id_votacao, id_opcao, ator)
        if self.erro_voto is not None:
            raise self.erro_voto

class RotasTest(unittest.TestCase):
    def setUp(self) -> None:
        self.diretorio = TemporaryDirectory()
        self.controlador = ControladorHTTPFake()
        self.app = create_app(
            "testing",
            {
                "UPLOAD_ROOT": self.diretorio.name,
                "CONTROLADOR_CONDOMINIO": self.controlador,
            },
        )
        self.cliente = self.app.test_client()

    def tearDown(self) -> None:
        self.diretorio.cleanup()

    def identificar(self, id_usuario=1):
        with self.cliente.session_transaction() as sessao:
            sessao["usuario_id"] = id_usuario

    def test_rotas_protegidas_exigem_identidade(self):
        for caminho in ("/manutencoes", "/reportes", "/reportes/novo", "/votacoes"):
            with self.subTest(caminho=caminho):
                self.assertEqual(self.cliente.get(caminho).status_code, 401)

    def test_selecao_demonstrativa_armazena_somente_id(self):
        resposta = self.cliente.post("/identidade", data={"usuario_id": "5"})
        self.assertEqual(resposta.status_code, 302)
        with self.cliente.session_transaction() as sessao:
            self.assertEqual(sessao["usuario_id"], 5)
            self.assertNotIn("papel", sessao)

    def test_index_contem_selecao_de_identidade(self):
        resposta = self.cliente.get("/")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn(b'action="/identidade"', resposta.data)
        self.assertIn(b'name="usuario_id"', resposta.data)
        self.assertIn("Síndica — SINDICO".encode(), resposta.data)

    def test_acessos_principais_ficam_no_conteudo_conforme_papel(self):
        self.identificar(5)
        resposta = self.cliente.get("/")
        self.assertIn(b'class="navegacao-principal"', resposta.data)
        self.assertIn(b'href="/manutencoes"', resposta.data)
        self.assertIn(b'href="/votacoes"', resposta.data)
        self.assertIn(b'href="/reportes"', resposta.data)
        self.assertIn("Reportes recebidos".encode(), resposta.data)
        self.assertNotIn(b'href="/reportes/novo"', resposta.data)

        self.identificar(1)
        resposta = self.cliente.get("/")
        self.assertIn("Meus reportes".encode(), resposta.data)
        self.assertIn(b'href="/reportes/novo"', resposta.data)
        self.assertIn("Navegação da sessão".encode(), resposta.data)

    def test_gets_fornecem_contextos_sem_banco_direto(self):
        self.identificar()
        for caminho in (
            "/manutencoes", "/manutencoes/4", "/reportes/novo",
            "/reportes", "/reportes/REP-TESTE",
            "/votacoes", "/votacoes/2",
        ):
            with self.subTest(caminho=caminho):
                self.assertEqual(self.cliente.get(caminho).status_code, 200)

    def test_cadastro_converte_datas_e_aplica_prg(self):
        self.identificar(5)
        resposta = self.cliente.post(
            "/sindico/manutencoes",
            data={
                "titulo": "Elevador", "tipo": "Preventiva",
                "data_prevista": "2026-12-10", "descricao": "Revisão",
                "prazo_estimado": "2026-12-12",
            },
        )
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.location.endswith("/manutencoes/7"))
        entrada = self.controlador.chamadas[-1][1][0]
        self.assertEqual(entrada.data_prevista, date(2026, 12, 10))

    def test_cadastro_invalido_preserva_dados_no_formulario(self):
        self.identificar(5)
        resposta = self.cliente.post(
            "/sindico/manutencoes",
            data={
                "titulo": "Elevador",
                "tipo": "Preventiva",
                "data_prevista": "",
                "descricao": "Revisão",
                "prazo_estimado": "2026-12-12",
            },
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertIn(b'value="Elevador"', resposta.data)
        self.assertIn("Data prevista deve ser uma data válida".encode(), resposta.data)

    def test_layout_e_formulario_de_gestao_us17_us18(self):
        self.identificar(5)
        lista = self.cliente.get("/manutencoes")
        self.assertIn("Síndica · SINDICO".encode(), lista.data)
        self.assertIn("Cadastrar primeira manutenção".encode(), lista.data)
        cadastro = self.cliente.get("/sindico/manutencoes/nova")
        self.assertIn(b'name="descricao"', cadastro.data)
        self.assertIn(b'min="2026-12-01"', cadastro.data)
        detalhe = self.cliente.get("/manutencoes/7")
        self.assertIn(b'enctype="multipart/form-data"', detalhe.data)
        self.assertIn(b'application/pdf,image/jpeg,image/png', detalhe.data)

    def test_morador_visualiza_manutencao_e_apenas_documento_publico(self):
        self.identificar(1)
        self.controlador.manutencoes_em_curso = (
            SimpleNamespace(
                id_manutencao=7,
                titulo="Elevador",
                status=StatusManutencao.AGENDADA,
                data_prevista=date(2026, 12, 10),
                prazo_estimado=date(2026, 12, 12),
            ),
        )
        lista = self.cliente.get("/manutencoes")
        self.assertIn(b"Elevador", lista.data)
        self.assertIn(b"AGENDADA", lista.data)
        self.assertIn(b"12/12/2026", lista.data)
        self.assertNotIn(b"Nova manuten", lista.data)

        self.controlador.documentos_detalhe = (
            DocumentoResumo(
                8, TipoDocumento.ORCAMENTO, "publico.pdf",
                "application/pdf", 8, True,
            ),
            DocumentoResumo(
                9, TipoDocumento.NOTA_FISCAL, "nota.png",
                "image/png", 8, True,
            ),
        )
        detalhe = self.cliente.get("/manutencoes/7")
        self.assertIn(b"publico.pdf", detalhe.data)
        self.assertIn(b"nota.png", detalhe.data)
        self.assertIn(b"/documentos/9/visualizar", detalhe.data)
        self.assertNotIn(b"Anexar documento", detalhe.data)

        self.controlador.documento_nome = "publico.png"
        self.controlador.documento_mime_type = "image/png"
        self.controlador.documento_conteudo = b"\x89PNG\r\n\x1a\n"
        visualizacao = self.cliente.get("/documentos/8/visualizar")
        self.assertEqual(visualizacao.status_code, 200)
        self.assertEqual(visualizacao.mimetype, "image/png")
        self.assertTrue(
            visualizacao.headers["Content-Disposition"].startswith("inline")
        )

        self.controlador.erro_download = PermissaoErro(
            "O usuário não pode acessar este documento."
        )
        self.assertEqual(
            self.cliente.get("/documentos/99/download").status_code, 403
        )

    def test_anexo_multipart_e_download_autorizado(self):
        self.identificar(5)
        resposta = self.cliente.post(
            "/sindico/manutencoes/7/documentos",
            data={
                "tipo_documento": "ORCAMENTO", "publico": "on",
                "arquivo": (BytesIO(b"%PDF-ok"), "laudo.pdf"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(resposta.status_code, 302)
        entrada = self.controlador.chamadas[-1][1][1]
        self.assertEqual(entrada.arquivo.nome_original, "laudo.pdf")
        self.assertTrue(entrada.publico)
        resposta = self.cliente.get("/documentos/8/download")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data, b"%PDF-ok")
        self.assertEqual(resposta.mimetype, "application/pdf")

    def test_morador_nao_contorna_autorizacao_com_upload_invalido(self):
        self.identificar(1)
        resposta = self.cliente.post(
            "/sindico/manutencoes/7/documentos",
            data={"tipo_documento": ""},
        )
        self.assertEqual(resposta.status_code, 403)
        self.assertIn("Operação restrita à gestão".encode(), resposta.data)

    def test_reporte_redireciona_e_restringe_confirmacao(self):
        self.identificar(1)
        resposta = self.cliente.post(
            "/reportes",
            data={
                "localizacao": "Garagem",
                "descricao": "Infiltração extensa na parede.",
                "fotos[]": (BytesIO(b"\x89PNG\r\n\x1a\n"), "foto.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.location.endswith("/reportes/REP-TESTE/confirmacao"))
        self.assertEqual(self.cliente.get(resposta.location).status_code, 200)
        self.assertEqual(
            self.cliente.get("/reportes/REP-OUTRO/confirmacao").status_code, 404
        )
        self.assertIn(b"Ver detalhes", self.cliente.get(resposta.location).data)

        self.identificar(2)
        self.assertEqual(self.cliente.get(resposta.location).status_code, 404)

    def test_morador_e_gestao_consultam_reporte_e_foto(self):
        for id_usuario in (1, 5):
            with self.subTest(id_usuario=id_usuario):
                self.identificar(id_usuario)
                lista = self.cliente.get("/reportes")
                self.assertEqual(lista.status_code, 200)
                self.assertIn(b"REP-TESTE", lista.data)
                detalhe = self.cliente.get("/reportes/REP-TESTE")
                self.assertIn("Infiltração extensa".encode(), detalhe.data)
                foto = self.cliente.get("/reportes/fotos/4/download")
                self.assertEqual(foto.status_code, 200)
                self.assertEqual(foto.mimetype, "image/png")
                visualizacao = self.cliente.get(
                    "/reportes/fotos/4/visualizar"
                )
                self.assertEqual(visualizacao.status_code, 200)
                self.assertTrue(
                    visualizacao.headers["Content-Disposition"].startswith("inline")
                )

        self.identificar(2)
        self.assertEqual(
            self.cliente.get("/reportes/REP-TESTE").status_code, 403
        )
        self.assertEqual(
            self.cliente.get("/reportes/fotos/4/download").status_code, 403
        )
        self.assertEqual(
            self.cliente.get("/reportes/fotos/4/visualizar").status_code, 403
        )

    def test_gestao_visualiza_total_e_nome_sem_filtros(self):
        self.identificar(5)
        resposta = self.cliente.get("/reportes")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn(b"1</strong> reporte(s) encontrado(s)", resposta.data)
        self.assertIn(b"Moradora", resposta.data)
        self.assertNotIn(b"Filtrar reportes", resposta.data)
        self.assertNotIn(b"Aplicar filtros", resposta.data)

    def test_reporte_invalido_preserva_textos_e_exige_novas_fotos(self):
        self.identificar(1)
        resposta = self.cliente.post(
            "/reportes",
            data={"localizacao": "Garagem", "descricao": "curta"},
            content_type="multipart/form-data",
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertIn(b'value="Garagem"', resposta.data)
        self.assertIn(b">curta</textarea>", resposta.data)
        self.assertNotIn(b'value="foto.png"', resposta.data)

    def test_gestor_recebe_403_ao_postar_reporte_invalido(self):
        self.identificar(5)
        resposta = self.cliente.post("/reportes", data={})
        self.assertEqual(resposta.status_code, 403)

    def test_votacao_converte_ids_datetime_e_voto_aplica_prg(self):
        self.identificar(5)
        resposta = self.cliente.post(
            "/sindico/votacoes",
            data={
                "manutencao_ids[]": ["1", "2"],
                "data_fim": "2026-12-20T18:30",
            },
        )
        self.assertEqual(resposta.status_code, 302)
        entrada = self.controlador.chamadas[-1][1][0]
        self.assertEqual(entrada.ids_manutencao, (1, 2))
        self.assertIsNotNone(entrada.data_fim.utcoffset())
        self.identificar(1)
        resposta = self.cliente.post("/votacoes/9/votos", data={"opcao_id": "3"})
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.location.endswith("/votacoes/9"))

    def test_votacao_invalida_preserva_data_e_exibe_erro(self):
        self.identificar(5)
        resposta = self.cliente.post(
            "/sindico/votacoes",
            data={"data_fim": "", "manutencao_ids[]": ["1"]},
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("Data final deve ser uma data e hora válidas".encode(), resposta.data)

    def test_erros_da_facade_preservam_status(self):
        self.identificar()
        self.controlador.erro = PermissaoErro("Operação restrita.")
        resposta = self.cliente.get("/manutencoes")
        self.assertEqual(resposta.status_code, 403)
        self.assertIn("Operação restrita".encode(), resposta.data)

    def test_erro_500_nao_reconsulta_identidade_ao_renderizar(self):
        self.identificar()
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        self.controlador.erro = RuntimeError("Banco indisponível")
        resposta = self.cliente.get("/manutencoes")
        self.assertEqual(resposta.status_code, 500)
        self.assertIn("Erro interno".encode(), resposta.data)

    def test_csrf_eh_obrigatorio_quando_habilitado(self):
        with TemporaryDirectory() as diretorio:
            app = create_app(
                "testing",
                {
                    "UPLOAD_ROOT": diretorio,
                    "CONTROLADOR_CONDOMINIO": self.controlador,
                    "WTF_CSRF_ENABLED": True,
                },
            )
            resposta = app.test_client().post(
                "/identidade", data={"usuario_id": "1"}
            )
            self.assertEqual(resposta.status_code, 400)

    def test_morador_abre_formulario_reporte_com_formatos_e_limites(self):
        self.identificar(1)
        get_resp = self.cliente.get("/reportes/novo")
        self.assertEqual(get_resp.status_code, 200)
        self.assertIn(b'enctype="multipart/form-data"', get_resp.data)
        self.assertIn(b'name="fotos[]"', get_resp.data)
        self.assertIn(b"image/webp", get_resp.data)
        self.assertIn(b"1 a 5 fotos", get_resp.data)
        self.assertIn(b"10 MiB", get_resp.data)

    def test_gestor_nao_acessa_reporte(self):
        self.identificar(5)
        self.controlador.erro = PermissaoErro(
            "O usuário não pode executar esta operação."
        )
        self.assertEqual(self.cliente.get("/reportes/novo").status_code, 403)

    def test_morador_ve_formulario_apenas_em_votacao_aberta_sem_voto(self):
        self.identificar(1)
        resposta = self.cliente.get("/votacoes/2")
        self.assertIn(b'name="opcao_id"', resposta.data)
        self.assertIn(b"Registrar voto", resposta.data)
        self.assertIn(b"0 voto(s)", resposta.data)

    def test_morador_que_ja_votou_nao_ve_novo_formulario(self):
        self.identificar(1)
        self.controlador.id_opcao_votada = 3
        resposta = self.cliente.get("/votacoes/2")
        self.assertNotIn(b'name="opcao_id"', resposta.data)
        self.assertIn(b"Seu voto", resposta.data)

    def test_sindico_ve_total_de_votos_por_opcao_enquanto_aberta(self):
        self.identificar(5)
        resposta = self.cliente.get("/votacoes/2")
        self.assertIn(b"Total: 0 voto(s)", resposta.data)
        self.assertNotIn(b"Registrar voto", resposta.data)

    def test_votacao_encerrada_mostra_resultado_aos_dois_papeis(self):
        self.controlador.votacao_encerrada = True
        for id_usuario in (1, 5):
            with self.subTest(id_usuario=id_usuario):
                self.identificar(id_usuario)
                resposta = self.cliente.get("/votacoes/2")
                self.assertIn(b"Resultado final consolidado", resposta.data)
                self.assertIn(b"1 voto(s)", resposta.data)
                self.assertNotIn(b"Registrar voto", resposta.data)

    def test_opcao_alheia_retorna_detalhe_com_400(self):
        self.identificar(1)
        self.controlador.erro_voto = ValidacaoErro(
            "A opção não pertence à votação."
        )
        resposta = self.cliente.post("/votacoes/2/votos", data={"opcao_id": "999"})
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("A opção não pertence à votação".encode(), resposta.data)


if __name__ == "__main__":
    unittest.main()
