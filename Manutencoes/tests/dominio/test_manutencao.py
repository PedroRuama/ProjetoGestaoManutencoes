from datetime import date, datetime, timezone
from unittest import TestCase

from condominio.dominio import (
    ConflitoErro,
    Documento,
    Manutencao,
    PoliticaUpload,
    StatusManutencao,
    TipoDocumento,
    ValidacaoErro,
)


class ManutencaoTest(TestCase):
    def criar_manutencao(self, **alteracoes: object) -> Manutencao:
        dados = {
            "titulo": "Revisão dos elevadores",
            "tipo": "Preventiva",
            "data_prevista": date(2026, 12, 10),
            "descricao": "Inspeção periódica dos equipamentos",
            "prazo_estimado": date(2026, 12, 12),
            "criado_por": 1,
            "hoje": date(2026, 12, 1),
        }
        dados.update(alteracoes)
        return Manutencao.criar(**dados)

    def criar_documento(self, id_manutencao: int | None = None) -> Documento:
        return Documento.criar_metadados(
            id_manutencao=id_manutencao,
            tipo_documento=TipoDocumento.ORCAMENTO,
            nome_original="laudo.pdf",
            nome_armazenado="uuid.pdf",
            mime_type="application/pdf",
            extensao="pdf",
            tamanho_bytes=100,
            publico=True,
            criado_em=datetime(2026, 12, 1, tzinfo=timezone.utc),
            politica=PoliticaUpload(
                mime_types_permitidos=frozenset({"application/pdf"}),
                extensoes_permitidas=frozenset({".pdf"}),
                tamanho_maximo_bytes=1000,
            ),
        )

    def test_criar_define_status_agendada_e_aceita_prazo_igual(self) -> None:
        manutencao = self.criar_manutencao(
            data_prevista=date(2026, 12, 10),
            prazo_estimado=date(2026, 12, 10),
        )

        self.assertIsNone(manutencao.id_manutencao)
        self.assertIs(manutencao.status, StatusManutencao.AGENDADA)

    def test_rejeita_textos_vazios_e_prazo_anterior(self) -> None:
        for campo in ("titulo", "tipo", "descricao"):
            with self.subTest(campo=campo), self.assertRaises(ValidacaoErro):
                self.criar_manutencao(**{campo: "  "})
        with self.assertRaises(ValidacaoErro):
            self.criar_manutencao(
                data_prevista=date(2026, 12, 10),
                prazo_estimado=date(2026, 12, 9),
            )

    def test_rejeita_datetime_no_lugar_de_data_e_booleano_como_id(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.criar_manutencao(
                data_prevista=datetime(2026, 12, 10, tzinfo=timezone.utc)
            )
        with self.assertRaises(ValidacaoErro):
            self.criar_manutencao(criado_por=True)

    def test_rejeita_agendamento_em_data_passada(self) -> None:
        with self.assertRaises(ValidacaoErro):
            self.criar_manutencao(data_prevista=date(2026, 11, 30))

    def test_visibilidade_depende_somente_do_status(self) -> None:
        manutencao = self.criar_manutencao()
        visiveis = {
            StatusManutencao.AGENDADA,
            StatusManutencao.EM_ANDAMENTO,
            StatusManutencao.ATRASADA,
        }

        for status in StatusManutencao:
            manutencao.status = status
            self.assertEqual(
                manutencao.esta_visivel_no_acompanhamento(), status in visiveis
            )

    def test_documentos_sao_expostos_como_tupla(self) -> None:
        manutencao = self.criar_manutencao()
        documento = self.criar_documento()

        manutencao.adicionar_documento(documento)

        self.assertEqual(manutencao.documentos, (documento,))
        with self.assertRaises(ConflitoErro):
            manutencao.adicionar_documento(documento)

    def test_rejeita_documento_de_outra_manutencao(self) -> None:
        manutencao = Manutencao(
            id_manutencao=1,
            titulo="Elevadores",
            tipo="Preventiva",
            data_prevista=date(2026, 12, 10),
            descricao="Revisão",
            status=StatusManutencao.AGENDADA,
            prazo_estimado=date(2026, 12, 12),
            criado_por=1,
        )

        with self.assertRaises(ValidacaoErro):
            manutencao.adicionar_documento(self.criar_documento(id_manutencao=2))
