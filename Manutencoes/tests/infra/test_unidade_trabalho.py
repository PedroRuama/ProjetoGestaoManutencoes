import unittest

from condominio.infra.banco import UnidadeTrabalhoMySQL


class ConexaoFake:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0
        self.fechada = False

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def is_connected(self) -> bool:
        return not self.fechada

    def close(self) -> None:
        self.fechada = True


class UnidadeTrabalhoMySQLTest(unittest.TestCase):
    def test_confirma_somente_com_commit_explicito(self) -> None:
        conexao = ConexaoFake()

        with UnidadeTrabalhoMySQL(lambda: conexao) as unidade:
            unidade.commit()

        self.assertEqual(conexao.commits, 1)
        self.assertEqual(conexao.rollbacks, 0)

    def test_faz_rollback_sem_commit(self) -> None:
        conexao = ConexaoFake()

        with UnidadeTrabalhoMySQL(lambda: conexao):
            pass

        self.assertEqual(conexao.commits, 0)
        self.assertEqual(conexao.rollbacks, 1)

    def test_faz_rollback_e_propaga_excecao(self) -> None:
        conexao = ConexaoFake()

        with self.assertRaisesRegex(RuntimeError, "falha"):
            with UnidadeTrabalhoMySQL(
                lambda: conexao, fechar_ao_sair=True
            ):
                raise RuntimeError("falha")

        self.assertEqual(conexao.rollbacks, 1)
        self.assertTrue(conexao.fechada)

    def test_rejeita_operacao_fora_do_contexto(self) -> None:
        unidade = UnidadeTrabalhoMySQL(ConexaoFake)

        with self.assertRaisesRegex(RuntimeError, "não está ativa"):
            unidade.commit()


if __name__ == "__main__":
    unittest.main()
