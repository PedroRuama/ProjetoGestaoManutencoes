<!-- ```mermaid -->



```mermaid
classDiagram
    class Manutencao {
        -int idManutencao
        -String titulo
        -String tipo
        -Date dataPrevista
        -String descricao
        -String status
        -String prazo-estimado
        +criar(dados)
        +validarCronograma()
        +estaVisivelNoAcompanhamento()
        +adicionarDocumento(documento)
    }
    class Documento {
        -int idDocumento
        -String tipoDocumento
        -String formato
        -String caminhoArquivo
        +validarUpload(arquivo)
        +ehPublico()
    }
    class Chamado {
        -int idChamado
        -int idMorador
        -String descricao
        -String caminhoFoto
        -String status
        +abrir(dados, fotos)
        +validarDescricao()
        +gerarProtocolo()
    }
    class FotoChamado
    class Votacao {
        -int idVotacao
        -Date dataInicio
        -Date dataFim
        -String statusVotacao
        +criar(opcoes, dataFim)
        +validarOpcoes()
        +estaAberta(agora)
        +estaEncerrada(agora)
    }
    class OpcaoVotacao
    class Voto
    class ControladorCondominio {
        +cadastrarManutencao(dados, ator)
        +anexarDocumento(id, arquivo, metadados, ator)
        +listarManutencoesEmCurso(ator)
        +detalharManutencao(id, ator)
        +abrirChamadoMudanca(dados, fotos, ator)
        +levantarVotacaoPrioridade(opcoes, dataFim, ator)
        +registrarVoto(votacao, opcao, ator)
        +obterResultadoVotacao(id, ator)
    }
    Manutencao "1" *-- "0..*" Documento
    Chamado "1" *-- "1..*" FotoChamado
    Votacao "1" *-- "2..*" OpcaoVotacao
    OpcaoVotacao "*" --> "1" Manutencao
    Votacao "1" *-- "0..*" Voto
    Voto "*" --> "1" OpcaoVotacao
    ControladorCondominio ..> Manutencao
    ControladorCondominio ..> Chamado
    ControladorCondominio ..> Votacao
```
