from datetime import datetime
import unittest

from condominio.dominio import StatusChamado
from condominio.infra.banco.repositorios import RepositorioChamadoMySQL


class CursorFake:
    def __init__(self, linhas):
        self._linhas = linhas
        self.comando = None
        self.parametros = None

    def execute(self, comando, parametros=()):
        self.comando = comando
        self.parametros = parametros

    def fetchall(self):
        return self._linhas

    def close(self):
        pass


class ConexaoFake:
    def __init__(self, linhas):
        self.cursor_criado = CursorFake(linhas)

    def cursor(self, *, dictionary=False):
        return self.cursor_criado


class RepositorioChamadoMySQLTest(unittest.TestCase):
    def test_listagem_usa_projecao_sem_reconstruir_chamado_sem_fotos(self):
        conexao = ConexaoFake([
            {
                "id": 7,
                "morador_id": 3,
                "nome_morador": "Maria",
                "protocolo": "REP-ABC",
                "localizacao": "Garagem",
                "descricao": "Infiltração extensa na parede da garagem.",
                "status": "ABERTO",
                "criado_em": datetime(2026, 12, 2, 15, 30),
            }
        ])
        repositorio = RepositorioChamadoMySQL(conexao)

        itens = repositorio.listar_paginado(limite=10, deslocamento=0)

        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0].id_chamado, 7)
        self.assertEqual(itens[0].nome_morador, "Maria")
        self.assertEqual(itens[0].status, StatusChamado.ABERTO)
        self.assertIsNotNone(itens[0].criado_em.tzinfo)


if __name__ == "__main__":
    unittest.main()
