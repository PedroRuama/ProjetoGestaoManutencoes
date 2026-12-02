import unittest

from condominio.dominio import ValidacaoErro
from condominio.infra.armazenamento import detectar_formato


class DetectorFormatoTest(unittest.TestCase):
    def test_reconhece_formatos_suportados(self) -> None:
        casos = (
            (b"%PDF-1.7", "application/pdf", {".pdf"}),
            (b"\xff\xd8\xff\xe0", "image/jpeg", {".jpg", ".jpeg"}),
            (b"\x89PNG\r\n\x1a\n", "image/png", {".png"}),
            (b"RIFF\x00\x00\x00\x00WEBP", "image/webp", {".webp"}),
        )

        for conteudo, mime, extensoes in casos:
            with self.subTest(mime=mime):
                formato = detectar_formato(conteudo)
                self.assertEqual(formato.mime_type, mime)
                self.assertEqual(formato.extensoes_compativeis, extensoes)

    def test_rejeita_conteudo_desconhecido_incompleto_ou_nao_binario(self) -> None:
        for conteudo in (b"", b"GIF89a", b"MZ", b"RIFFcurto"):
            with self.subTest(conteudo=conteudo):
                with self.assertRaises(ValidacaoErro):
                    detectar_formato(conteudo)
        with self.assertRaises(ValidacaoErro):
            detectar_formato("%PDF-")  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
