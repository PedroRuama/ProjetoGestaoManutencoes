from datetime import datetime, timezone
from unittest import TestCase
from uuid import UUID

from condominio.dominio import (
    Chamado,
    FotoChamado,
    PoliticaUpload,
    StatusChamado,
    ValidacaoErro,
)


AGORA = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
UUID_FIXO = UUID("12345678-1234-5678-1234-567812345678")


class ChamadoTest(TestCase):
    def setUp(self) -> None:
        self.politica = PoliticaUpload(
            mime_types_permitidos=frozenset({"image/jpeg", "image/png"}),
            extensoes_permitidas=frozenset({".jpg", ".png"}),
            tamanho_maximo_bytes=5 * 1024 * 1024,
        )

    def criar_foto(self, indice: int = 1) -> FotoChamado:
        return FotoChamado.criar_metadados(
            id_chamado=None,
            nome_original=f"foto-{indice}.jpg",
            nome_armazenado=f"uuid-{indice}.jpg",
            mime_type="image/jpeg",
            extensao=".jpg",
            tamanho_bytes=100,
            criado_em=AGORA,
            politica=self.politica,
        )

    def abrir(self, **alteracoes: object) -> Chamado:
        dados = {
            "id_morador": 10,
            "localizacao": "Garagem do bloco A",
            "descricao": "Existe uma infiltração próxima à vaga 12.",
            "fotos": [self.criar_foto()],
            "criado_em": AGORA,
            "gerar_identificador": lambda: UUID_FIXO,
            "maximo_fotos": 5,
        }
        dados.update(alteracoes)
        return Chamado.abrir(**dados)

    def test_abre_chamado_com_protocolo_deterministico(self) -> None:
        chamado = self.abrir()

        self.assertEqual(
            chamado.protocolo, "REP-12345678123456781234567812345678"
        )
        self.assertIs(chamado.status, StatusChamado.ABERTO)
        self.assertEqual(len(chamado.fotos), 1)

    def test_fronteira_da_descricao_e_normalizacao(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.abrir(descricao="x" * 19)
        chamado = self.abrir(descricao=f"  {'x' * 20}  ")
        self.assertEqual(chamado.descricao, "x" * 20)

    def test_rejeita_localizacao_morador_e_data_invalidos(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.abrir(localizacao=" ")
        with self.assertRaises(ValidacaoErro):
            self.abrir(id_morador=0)
        with self.assertRaises(ValidacaoErro):
            self.abrir(id_morador=True)
        with self.assertRaises(ValidacaoErro):
            self.abrir(criado_em=datetime(2026, 12, 1))

    def test_exige_entre_uma_e_cinco_fotos(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.abrir(fotos=[])
        with self.assertRaises(ValidacaoErro):
            self.abrir(fotos=[self.criar_foto(i) for i in range(6)])

    def test_rejeita_foto_fora_da_politica(self) -> None:
        with self.assertRaises(ValidacaoErro):
            FotoChamado.criar_metadados(
                id_chamado=None,
                nome_original="foto.gif",
                nome_armazenado="uuid.gif",
                mime_type="image/gif",
                extensao=".gif",
                tamanho_bytes=100,
                criado_em=AGORA,
                politica=self.politica,
            )
