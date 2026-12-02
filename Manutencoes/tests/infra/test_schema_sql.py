from pathlib import Path
import unittest


SCHEMA = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"
ALTERACAO_FOTOS = (
    Path(__file__).resolve().parents[2] / "sql" / "alteracao_fotos_10mib.sql"
)


class SchemaSQLTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sql = SCHEMA.read_text(encoding="utf-8")

    def test_contem_todas_as_tabelas_planejadas(self) -> None:
        tabelas = {
            "usuario",
            "manutencao",
            "documento_manutencao",
            "chamado_mudanca",
            "foto_chamado",
            "votacao",
            "opcao_votacao",
            "voto",
        }

        for tabela in tabelas:
            with self.subTest(tabela=tabela):
                self.assertIn(
                    f"CREATE TABLE IF NOT EXISTS {tabela}", self.sql
                )

    def test_reforca_regras_de_manutencao_e_documento(self) -> None:
        self.assertIn("DEFAULT 'AGENDADA'", self.sql)
        self.assertIn("'ORCAMENTO', 'NOTA_FISCAL'", self.sql)
        self.assertIn("tamanho_bytes <= 10485760", self.sql)
        self.assertIn("ON DELETE CASCADE", self.sql)

    def test_fotos_aceitam_ate_dez_mib(self) -> None:
        trecho = self.sql.split("CREATE TABLE IF NOT EXISTS foto_chamado", 1)[1]
        trecho = trecho.split("CREATE TABLE IF NOT EXISTS votacao", 1)[0]
        self.assertIn("tamanho_bytes <= 10485760", trecho)
        alteracao = ALTERACAO_FOTOS.read_text(encoding="utf-8")
        self.assertIn("DROP CHECK chk_foto_tamanho", alteracao)
        self.assertIn("tamanho_bytes <= 10485760", alteracao)

    def test_reforca_um_voto_por_morador(self) -> None:
        self.assertIn("UNIQUE (votacao_id, morador_id)", self.sql)

    def test_inclui_usuarios_ficticios_repetiveis(self) -> None:
        self.assertIn("INSERT IGNORE INTO usuario", self.sql)


if __name__ == "__main__":
    unittest.main()
