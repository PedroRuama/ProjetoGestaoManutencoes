from datetime import date, datetime
from io import BytesIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from condominio import create_app
from condominio.aplicacao import (
    ChamadoCriado,
    DocumentoDownload,
    UsuarioDemonstrativo,
)
from condominio.dominio import (
    PermissaoErro,
    StatusManutencao,
    StatusVotacao,
    ValidacaoErro,
)


class ControladorHTTPFake:
    def __init__(self) -> None:
        self.chamadas = []
        self.erro = None
        self.id_opcao_votada = None
        self.votacao_encerrada = False
        self.erro_voto = None

    def _registrar(self, nome, *args):
        self.chamadas.append((nome, args))
        if self.erro is not None:
            raise self.erro

    def listar_usuarios_demonstrativos(self):
        self._registrar("listar_usuarios_demonstrativos")
        return (
            UsuarioDemonstrativo(1, "Moradora", "MORADOR"),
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

    def listar_manutencoes_em_curso(self, ator):
        self._registrar("listar_manutencoes_em_curso", ator)
        return ()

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
            documentos=(),
        )

    def cadastrar_manutencao(self, entrada, ator):
        self._registrar("cadastrar_manutencao", entrada, ator)
        return SimpleNamespace(id_manutencao=7)

    def anexar_documento(self, id_manutencao, entrada, ator):
        self._registrar("anexar_documento", id_manutencao, entrada, ator)
        return SimpleNamespace(id_documento=8)

    def baixar_documento(self, id_documento, ator):
        self._registrar("baixar_documento", id_documento, ator)
        return DocumentoDownload(
            "laudo.pdf", "application/pdf", 8, BytesIO(b"%PDF-ok")
        )

    def abrir_chamado_mudanca(self, entrada, ator):
        self._registrar("abrir_chamado_mudanca", entrada, ator)
        return ChamadoCriado(3, "REP-TESTE")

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
        for caminho in ("/manutencoes", "/reportes/novo", "/votacoes"):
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
        self.assertNotIn(b'href="/reportes/novo"', resposta.data)

        self.identificar(1)
        resposta = self.cliente.get("/")
        self.assertIn(b'href="/reportes/novo"', resposta.data)
        self.assertIn("Navegação da sessão".encode(), resposta.data)

    def test_gets_fornecem_contextos_sem_banco_direto(self):
        self.identificar()
        for caminho in (
            "/manutencoes", "/manutencoes/4", "/reportes/novo",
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

    def test_morador_abre_formulario_reporte_e_envia_com_protocolo(self):
        self.identificar(1)
        get_resp = self.cliente.get("/reportes/novo")
        self.assertEqual(get_resp.status_code, 200)
        self.assertIn(b'enctype="multipart/form-data"', get_resp.data)
        self.assertIn(b'name="fotos[]"', get_resp.data)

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
        self.assertNotIn(b"voto(s)", resposta.data)

    def test_morador_que_ja_votou_nao_ve_novo_formulario(self):
        self.identificar(1)
        self.controlador.id_opcao_votada = 3
        resposta = self.cliente.get("/votacoes/2")
        self.assertNotIn(b'name="opcao_id"', resposta.data)
        self.assertIn(b"Seu voto", resposta.data)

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
