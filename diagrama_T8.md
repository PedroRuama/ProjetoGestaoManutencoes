
```mermaid
classDiagram
    

    class Manutencao {
        +int? id_manutencao
        +str titulo
        +str tipo
        +date data_prevista
        +str descricao
        +StatusManutencao status
        +date prazo_estimado
        +criar(...)
        +validar_cronograma()
        +esta_visivel_no_acompanhamento() bool
        +adicionar_documento(documento)
    }

    class Documento {
        +int? id_documento
        +int? id_manutencao
        +str tipo_documento
        +str nome_original
        +str nome_armazenado
        +str mime_type
        +str extensao
        +int tamanho_bytes
        +bool publico
        +criar_metadados(...)
        +validar_upload(politica)
        +eh_publico() bool
    }

    class Chamado {
        +int? id_chamado
        +int id_morador
        +str protocolo
        +str localizacao
        +str descricao
        +StatusChamado status
        +abrir(...)
        +validar_descricao()
        +gerar_protocolo()
    }

    class FotoChamado {
        +int? id_foto
        +str nome_armazenado
        +str mime_type
        +int tamanho_bytes
        +validar_upload(politica)
    }

    class Votacao {
        +int? id_votacao
        +datetime data_inicio
        +datetime data_fim
        +criar(...)
        +validar_opcoes()
        +status(agora) StatusVotacao
        +esta_aberta(agora) bool
        +esta_encerrada(agora) bool
        +registrar_voto(...)
        +computar_resultado(agora)
    }

    class OpcaoVotacao {
        +int? id_opcao
        +int id_manutencao
    }

    class Voto {
        +int? id_voto
        +int id_morador
        +datetime votado_em
    }

    class ArmazenamentoArquivo {
        <<Protocol>>
        +salvar(arquivo) ArquivoArmazenado
        +abrir(nome_armazenado) BinaryIO
        +remover(nome_armazenado)
    }

    class ControladorCondominio {
        <<Facade - Passo 5>>
        +cadastrar_manutencao(dados, ator)
        +anexar_documento(id, arquivo, metadados, ator)
        +listar_manutencoes_em_curso(ator)
        +detalhar_manutencao(id, ator)
        +abrir_chamado_mudanca(dados, fotos, ator)
        +levantar_votacao_prioridade(opcoes, data_fim, ator)
        +registrar_voto(votacao, opcao, ator)
        +obter_resultado_votacao(id, ator)
    }

    Manutencao "1" *-- "0..*" Documento
    Chamado "1" *-- "1..*" FotoChamado
    Votacao "1" *-- "2..*" OpcaoVotacao
    Votacao "1" *-- "0..*" Voto
    OpcaoVotacao "*" --> "1" Manutencao
    Voto "*" --> "1" OpcaoVotacao
    ControladorCondominio ..> Manutencao : futuro consumidor
    ControladorCondominio ..> Chamado : futuro consumidor
    ControladorCondominio ..> Votacao : futuro consumidor
```