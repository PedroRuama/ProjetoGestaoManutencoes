from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID

from condominio import create_app
from condominio.dominio import (
    ArquivoEntrada,
    ConflitoErro,
    NaoEncontradoErro,
    PoliticaUpload,
    ValidacaoErro,
)
from condominio.infra.armazenamento import (
    ArmazenamentoLocal,
    Armazenamentos,
)


UUID_FIXO = UUID("12345678-1234-5678-1234-567812345678")
PDF = b"%PDF-1.7\nconteudo"
PNG = b"\x89PNG\r\n\x1a\nconteudo"


class ArmazenamentoLocalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.diretorio = TemporaryDirectory()
        self.raiz = Path(self.diretorio.name)
        self.politica = PoliticaUpload(
            mime_types_permitidos=frozenset(
                {"application/pdf", "image/png"}
            ),
            extensoes_permitidas=frozenset({".pdf", ".png"}),
            tamanho_maximo_bytes=64,
        )
        self.storage = ArmazenamentoLocal(
            self.raiz,
            self.politica,
            gerar_identificador=lambda: UUID_FIXO,
            tamanho_bloco=4,
        )

    def tearDown(self) -> None:
        self.diretorio.cleanup()

    def entrada(
        self,
        conteudo: bytes = PDF,
        nome: str = "laudo.pdf",
        *,
        mime_declarado: str = "text/plain",
        tamanho_declarado: int = 1,
    ) -> ArquivoEntrada:
        return ArquivoEntrada(
            nome_original=nome,
            mime_type=mime_declarado,
            tamanho_bytes=tamanho_declarado,
            conteudo=BytesIO(conteudo),
        )

    def test_salva_com_uuid_e_metadados_detectados(self) -> None:
        salvo = self.storage.salvar(self.entrada())

        self.assertEqual(
            salvo.nome_armazenado,
            "12345678123456781234567812345678.pdf",
        )
        self.assertEqual(salvo.mime_type, "application/pdf")
        self.assertEqual(salvo.extensao, ".pdf")
        self.assertEqual(salvo.tamanho_bytes, len(PDF))
        with self.storage.abrir(salvo.nome_armazenado) as arquivo:
            self.assertEqual(arquivo.read(), PDF)

    def test_normaliza_caminho_do_nome_somente_para_exibicao(self) -> None:
        salvo = self.storage.salvar(
            self.entrada(nome=r"C:\fakepath\orcamento.pdf")
        )

        self.assertEqual(salvo.nome_original, "orcamento.pdf")
        self.assertEqual(len(list(self.raiz.iterdir())), 1)

    def test_aceita_limite_exato_e_rejeita_excesso_sem_residuo(self) -> None:
        no_limite = b"%PDF-" + (b"x" * 59)
        self.storage.salvar(self.entrada(no_limite))
        self.storage.remover(
            "12345678123456781234567812345678.pdf"
        )

        with self.assertRaisesRegex(ValidacaoErro, "excede"):
            self.storage.salvar(self.entrada(no_limite + b"x"))

        self.assertEqual(list(self.raiz.iterdir()), [])

    def test_rejeita_vazio_extensao_disfarcada_e_formato_fora_da_politica(self) -> None:
        for entrada in (
            self.entrada(b""),
            self.entrada(PNG, nome="foto.pdf"),
            self.entrada(b"\xff\xd8\xfffoto", nome="foto.jpg"),
        ):
            with self.subTest(nome=entrada.nome_original):
                with self.assertRaises(ValidacaoErro):
                    self.storage.salvar(entrada)
        self.assertEqual(list(self.raiz.iterdir()), [])

    def test_abrir_e_remover_rejeitam_identificadores_inseguros(self) -> None:
        for nome in ("../segredo.pdf", "/tmp/segredo.pdf", "arquivo.pdf"):
            with self.subTest(nome=nome):
                with self.assertRaises(ValidacaoErro):
                    self.storage.abrir(nome)
                with self.assertRaises(ValidacaoErro):
                    self.storage.remover(nome)

    def test_ausente_e_remocao_idempotente(self) -> None:
        nome = "12345678123456781234567812345678.pdf"
        with self.assertRaises(NaoEncontradoErro):
            self.storage.abrir(nome)

        salvo = self.storage.salvar(self.entrada())
        self.storage.remover(salvo.nome_armazenado)
        self.storage.remover(salvo.nome_armazenado)
        self.assertFalse((self.raiz / salvo.nome_armazenado).exists())

    def test_colisao_nao_sobrescreve_existente(self) -> None:
        existente = self.raiz / "12345678123456781234567812345678.pdf"
        existente.write_bytes(b"original")

        with self.assertRaises(ConflitoErro):
            self.storage.salvar(self.entrada())

        self.assertEqual(existente.read_bytes(), b"original")
        self.assertEqual(list(self.raiz.glob(".upload-*")), [])

    def test_rejeita_symlink_sem_seguir_alvo(self) -> None:
        nome = "12345678123456781234567812345678.pdf"
        alvo = self.raiz / "alvo-interno"
        alvo.write_bytes(b"segredo")
        (self.raiz / nome).symlink_to(alvo)

        with self.assertRaises(NaoEncontradoErro):
            self.storage.abrir(nome)
        with self.assertRaises(ValidacaoErro):
            self.storage.remover(nome)
        self.assertEqual(alvo.read_bytes(), b"segredo")

    def test_valida_construtor_stream_e_gerador(self) -> None:
        with self.assertRaises(ValidacaoErro):
            ArmazenamentoLocal(self.raiz, self.politica, tamanho_bloco=0)
        storage = ArmazenamentoLocal(
            self.raiz / "gerador-invalido",
            self.politica,
            gerar_identificador=lambda: "uuid",  # type: ignore[return-value]
        )
        with self.assertRaises(ValidacaoErro):
            storage.salvar(self.entrada())


class ComposicaoArmazenamentoTest(unittest.TestCase):
    def test_factory_registra_storages_em_subdiretorios_privados(self) -> None:
        with TemporaryDirectory() as diretorio:
            app = create_app(
                "testing",
                {
                    "UPLOAD_ROOT": diretorio,
                    "MAX_DOCUMENT_SIZE": 10 * 1024 * 1024,
                    "MAX_PHOTO_SIZE": 5 * 1024 * 1024,
                },
            )

            storages = app.extensions["armazenamentos"]
            self.assertIsInstance(storages, Armazenamentos)
            self.assertEqual(
                storages.documentos.raiz, Path(diretorio) / "documentos"
            )
            self.assertEqual(storages.fotos.raiz, Path(diretorio) / "fotos")
            self.assertEqual(
                storages.politica_documentos.tamanho_maximo_bytes,
                10 * 1024 * 1024,
            )
            self.assertEqual(
                storages.politica_fotos.tamanho_maximo_bytes,
                5 * 1024 * 1024,
            )


if __name__ == "__main__":
    unittest.main()
