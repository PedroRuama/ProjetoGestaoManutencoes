"""API pública do domínio, independente de Flask e infraestrutura."""

from condominio.dominio.contratos import (
    ArquivoArmazenado,
    ArquivoEntrada,
    ArmazenamentoArquivo,
    PoliticaUpload,
)
from condominio.dominio.entidades import (
    Chamado,
    Documento,
    FotoChamado,
    Manutencao,
    OpcaoVotacao,
    Votacao,
    Voto,
)
from condominio.dominio.enums import (
    StatusChamado,
    StatusManutencao,
    StatusVotacao,
    TipoDocumento,
)
from condominio.dominio.excecoes import (
    ConflitoErro,
    ErroDominio,
    NaoEncontradoErro,
    PermissaoErro,
    ValidacaoErro,
    VotacaoEncerradaErro,
)

__all__ = [
    "ArquivoArmazenado",
    "ArquivoEntrada",
    "ArmazenamentoArquivo",
    "Chamado",
    "ConflitoErro",
    "Documento",
    "ErroDominio",
    "FotoChamado",
    "Manutencao",
    "NaoEncontradoErro",
    "OpcaoVotacao",
    "PermissaoErro",
    "PoliticaUpload",
    "StatusChamado",
    "StatusManutencao",
    "StatusVotacao",
    "TipoDocumento",
    "ValidacaoErro",
    "Votacao",
    "VotacaoEncerradaErro",
    "Voto",
]
