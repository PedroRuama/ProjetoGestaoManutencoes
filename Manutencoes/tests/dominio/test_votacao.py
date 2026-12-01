from datetime import datetime, timedelta, timezone
from unittest import TestCase

from condominio.dominio import (
    ConflitoErro,
    ErroDominio,
    NaoEncontradoErro,
    OpcaoVotacao,
    PermissaoErro,
    StatusVotacao,
    ValidacaoErro,
    Votacao,
    VotacaoEncerradaErro,
)


AGORA = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


def opcoes_novas() -> list[OpcaoVotacao]:
    return [
        OpcaoVotacao(id_opcao=None, id_votacao=None, id_manutencao=10),
        OpcaoVotacao(id_opcao=None, id_votacao=None, id_manutencao=20),
    ]


def votacao_persistida() -> tuple[Votacao, OpcaoVotacao, OpcaoVotacao]:
    primeira = OpcaoVotacao(id_opcao=100, id_votacao=1, id_manutencao=10)
    segunda = OpcaoVotacao(id_opcao=200, id_votacao=1, id_manutencao=20)
    votacao = Votacao(
        id_votacao=1,
        data_inicio=AGORA - timedelta(hours=1),
        data_fim=AGORA + timedelta(hours=1),
        criado_por=2,
        _opcoes=[primeira, segunda],
    )
    return votacao, primeira, segunda


class VotacaoTest(TestCase):
    def test_cria_com_duas_opcoes_e_fim_futuro(self) -> None:
        votacao = Votacao.criar(
            opcoes=opcoes_novas(),
            data_inicio=AGORA,
            data_fim=AGORA + timedelta(days=1),
            criado_por=2,
            agora=AGORA,
        )

        self.assertIsNone(votacao.id_votacao)
        self.assertEqual(len(votacao.opcoes), 2)

    def test_rejeita_poucas_opcoes_repeticao_e_fim_invalido(self) -> None:
        with self.assertRaises(ValidacaoErro):
            Votacao.criar(
                opcoes=opcoes_novas()[:1],
                data_inicio=AGORA,
                data_fim=AGORA + timedelta(days=1),
                criado_por=2,
                agora=AGORA,
            )
        repetidas = [
            OpcaoVotacao(None, None, 10),
            OpcaoVotacao(None, None, 10),
        ]
        with self.assertRaises(ValidacaoErro):
            Votacao.criar(
                opcoes=repetidas,
                data_inicio=AGORA,
                data_fim=AGORA + timedelta(days=1),
                criado_por=2,
                agora=AGORA,
            )
        with self.assertRaises(ValidacaoErro):
            Votacao.criar(
                opcoes=opcoes_novas(),
                data_inicio=AGORA - timedelta(days=2),
                data_fim=AGORA,
                criado_por=2,
                agora=AGORA,
            )

    def test_rejeita_datas_sem_timezone(self) -> None:
        with self.assertRaises(ValidacaoErro):
            Votacao.criar(
                opcoes=opcoes_novas(),
                data_inicio=datetime(2026, 12, 1),
                data_fim=datetime(2026, 12, 2),
                criado_por=2,
                agora=datetime(2026, 12, 1),
            )
        with self.assertRaises(ValidacaoErro):
            Votacao.criar(
                opcoes=opcoes_novas(),
                data_inicio=datetime(2026, 12, 1),
                data_fim=AGORA + timedelta(days=1),
                criado_por=2,
                agora=AGORA,
            )

    def test_fronteiras_do_status(self) -> None:
        inicio = AGORA + timedelta(hours=1)
        fim = AGORA + timedelta(hours=2)
        votacao = Votacao.criar(
            opcoes=opcoes_novas(),
            data_inicio=inicio,
            data_fim=fim,
            criado_por=2,
            agora=AGORA,
        )

        self.assertIs(votacao.status(AGORA), StatusVotacao.AGENDADA)
        self.assertIs(votacao.status(inicio), StatusVotacao.ABERTA)
        self.assertIs(votacao.status(fim), StatusVotacao.ENCERRADA)

    def test_registra_um_unico_voto_em_opcao_pertencente(self) -> None:
        votacao, primeira, _ = votacao_persistida()

        voto = votacao.registrar_voto(
            opcao=primeira, id_morador=50, agora=AGORA
        )

        self.assertEqual(voto.id_opcao, primeira.id_opcao)
        self.assertEqual(votacao.votos, (voto,))
        with self.assertRaises(ConflitoErro):
            votacao.registrar_voto(opcao=primeira, id_morador=50, agora=AGORA)

    def test_rejeita_opcao_alheia_e_instante_de_encerramento(self) -> None:
        votacao, _, _ = votacao_persistida()
        alheia = OpcaoVotacao(id_opcao=999, id_votacao=2, id_manutencao=30)

        with self.assertRaises(ValidacaoErro):
            votacao.registrar_voto(opcao=alheia, id_morador=50, agora=AGORA)
        with self.assertRaises(VotacaoEncerradaErro):
            votacao.registrar_voto(
                opcao=votacao.opcoes[0],
                id_morador=50,
                agora=votacao.data_fim,
            )

    def test_resultado_so_depois_do_fim_e_inclui_zero(self) -> None:
        votacao, primeira, segunda = votacao_persistida()
        votacao.registrar_voto(opcao=primeira, id_morador=50, agora=AGORA)

        with self.assertRaises(ConflitoErro):
            votacao.computar_resultado(AGORA)
        resultado = votacao.computar_resultado(votacao.data_fim)

        self.assertEqual(resultado[primeira.id_opcao], 1)
        self.assertEqual(resultado[segunda.id_opcao], 0)
        with self.assertRaises(TypeError):
            resultado[primeira.id_opcao] = 3

    def test_hierarquia_de_erros_do_dominio(self) -> None:
        for classe in (
            ValidacaoErro,
            NaoEncontradoErro,
            PermissaoErro,
            ConflitoErro,
            VotacaoEncerradaErro,
        ):
            self.assertTrue(issubclass(classe, ErroDominio))
