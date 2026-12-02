from datetime import datetime, timezone
from io import BytesIO
from unittest import TestCase

from condominio.dominio import (
    ArquivoArmazenado,
    ArquivoEntrada,
    ArmazenamentoArquivo,
    Documento,
    PoliticaUpload,
    TipoDocumento,
    ValidacaoErro,
)


AGORA = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


class ArmazenamentoMemoria:
    def __init__(self) -> None:
        self.arquivos: dict[str, bytes] = {}

    def salvar(self, arquivo: ArquivoEntrada) -> ArquivoArmazenado:
        nome_armazenado = "arquivo-seguro.pdf"
        self.arquivos[nome_armazenado] = arquivo.conteudo.read()
        return ArquivoArmazenado(
            nome_original=arquivo.nome_original,
            nome_armazenado=nome_armazenado,
            mime_type=arquivo.mime_type,
            extensao=".pdf",
            tamanho_bytes=arquivo.tamanho_bytes,
        )

    def abrir(self, nome_armazenado: str) -> BytesIO:
        return BytesIO(self.arquivos[nome_armazenado])

    def remover(self, nome_armazenado: str) -> None:
        self.arquivos.pop(nome_armazenado, None)


class DocumentoTest(TestCase):
    def setUp(self) -> None:
        self.politica = PoliticaUpload(
            mime_types_permitidos=frozenset({"application/pdf"}),
            extensoes_permitidas=frozenset({"pdf"}),
            tamanho_maximo_bytes=1024,
        )

    def criar_documento(self, **alteracoes: object) -> Documento:
        dados = {
            "id_manutencao": 1,
            "tipo_documento": TipoDocumento.ORCAMENTO,
            "nome_original": "laudo.pdf",
            "nome_armazenado": "uuid.pdf",
            "mime_type": "application/pdf",
            "extensao": ".pdf",
            "tamanho_bytes": 100,
            "publico": True,
            "criado_em": AGORA,
            "politica": self.politica,
        }
        dados.update(alteracoes)
        return Documento.criar_metadados(**dados)

    def test_cria_documento_publico_valido(self) -> None:
        documento = self.criar_documento()

        self.assertTrue(documento.eh_publico())
        self.assertEqual(documento.extensao, ".pdf")

    def test_rejeita_tamanho_e_formato_fora_da_politica(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.criar_documento(tamanho_bytes=1025)
        with self.assertRaises(ValidacaoErro):
            self.criar_documento(mime_type="image/png", extensao=".png")

    def test_rejeita_tipo_de_documento_nao_previsto(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.criar_documento(tipo_documento="LAUDO")

    def test_politica_oficial_aceita_pdf_jpg_jpeg_png_ate_dez_mib(self) -> None:
        politica = PoliticaUpload(
            mime_types_permitidos=frozenset(
                {"application/pdf", "image/jpeg", "image/png"}
            ),
            extensoes_permitidas=frozenset({".pdf", ".jpg", ".jpeg", ".png"}),
            tamanho_maximo_bytes=10 * 1024 * 1024,
        )
        for mime_type, extensao in (
            ("application/pdf", ".pdf"),
            ("image/jpeg", ".jpg"),
            ("image/jpeg", ".jpeg"),
            ("image/png", ".png"),
        ):
            with self.subTest(extensao=extensao):
                self.assertTrue(
                    politica.permite(
                        mime_type=mime_type,
                        extensao=extensao,
                        tamanho_bytes=10 * 1024 * 1024,
                    )
                )
        self.assertFalse(
            politica.permite(
                mime_type="application/pdf",
                extensao=".pdf",
                tamanho_bytes=(10 * 1024 * 1024) + 1,
            )
        )

    def test_rejeita_arquivo_vazio_e_caminho_fisico(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.criar_documento(tamanho_bytes=0)
        with self.assertRaises(ValidacaoErro):
            self.criar_documento(nome_armazenado="/tmp/laudo.pdf")

    def test_politica_normaliza_extensao_e_mime(self) -> None:
        politica = PoliticaUpload(
            mime_types_permitidos=frozenset({" APPLICATION/PDF "}),
            extensoes_permitidas=frozenset({"PDF"}),
            tamanho_maximo_bytes=10,
        )

        self.assertTrue(
            politica.permite(
                mime_type="application/pdf", extensao=".pdf", tamanho_bytes=10
            )
        )

    def test_fake_satisfaz_contrato_sem_filesystem(self) -> None:
        armazenamento = ArmazenamentoMemoria()
        self.assertIsInstance(armazenamento, ArmazenamentoArquivo)
        entrada = ArquivoEntrada(
            nome_original="laudo.pdf",
            mime_type="application/pdf",
            tamanho_bytes=3,
            conteudo=BytesIO(b"pdf"),
        )

        salvo = armazenamento.salvar(entrada)

        self.assertEqual(armazenamento.abrir(salvo.nome_armazenado).read(), b"pdf")
        armazenamento.remover(salvo.nome_armazenado)
        self.assertNotIn(salvo.nome_armazenado, armazenamento.arquivos)
