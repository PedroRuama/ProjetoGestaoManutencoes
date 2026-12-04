
```mermaid
classDiagram
    

    class ControladorCondominio {
        <<Facade de aplicação>>
        -fabrica_uow: Callable
        -armazenamentos: Armazenamentos
        -relogio: Callable
        -timezone: ZoneInfo
        -maximo_fotos: int
        +cadastrar_manutencao(entrada, ator) ManutencaoDetalhe
        +anexar_documento(id_manutencao, entrada, ator) DocumentoResumo
        +listar_manutencoes_em_curso(ator) tuple
        +listar_manutencoes_para_votacao(ator) tuple
        +detalhar_manutencao(id_manutencao, ator) ManutencaoDetalhe
        +baixar_documento(id_documento, ator) DocumentoDownload
        +abrir_chamado_mudanca(entrada, ator) ChamadoCriado
        +levantar_votacao_prioridade(entrada, ator) VotacaoDetalhe
        +listar_votacoes(ator) tuple
        +detalhar_votacao(id_votacao, ator) VotacaoDetalhe
        +registrar_voto(id_votacao, id_opcao, ator) VotoRegistrado
        +obter_resultado_votacao(id_votacao, ator) Mapping
    }

    class Manutencao {
        +int? id_manutencao
        +str titulo
        +str tipo
        +date data_prevista
        +str descricao
        +StatusManutencao status
        +date prazo_estimado
        +int criado_por
        -list documentos
        +criar(...) Manutencao
        +documentos tuple
        +validar_cronograma()
        +esta_visivel_no_acompanhamento() bool
        +adicionar_documento(documento)
    }

    class Documento {
        +int? id_documento
        +int? id_manutencao
        +TipoDocumento tipo_documento
        +str nome_original
        +str nome_armazenado
        +str mime_type
        +str extensao
        +int tamanho_bytes
        +bool publico
        +datetime criado_em
        +criar_metadados(...) Documento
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
        +datetime criado_em
        -list fotos
        -int maximo_fotos
        +abrir(...) Chamado
        +fotos tuple
        +validar_descricao()
        +gerar_protocolo() str
    }

    class FotoChamado {
        +int? id_foto
        +int? id_chamado
        +str nome_original
        +str nome_armazenado
        +str mime_type
        +str extensao
        +int tamanho_bytes
        +datetime criado_em
        +criar_metadados(...) FotoChamado
        +validar_upload(politica)
    }

    class Votacao {
        +int? id_votacao
        +datetime data_inicio
        +datetime data_fim
        +int criado_por
        -list opcoes
        -list votos
        +criar(...) Votacao
        +opcoes tuple
        +votos tuple
        +validar_opcoes()
        +status(agora) StatusVotacao
        +esta_aberta(agora) bool
        +esta_encerrada(agora) bool
        +registrar_voto(opcao, id_morador, agora) Voto
        +computar_resultado(agora) Mapping
    }

    class OpcaoVotacao {
        +int? id_opcao
        +int? id_votacao
        +int id_manutencao
    }

    class Voto {
        +int? id_voto
        +int id_votacao
        +int id_opcao
        +int id_morador
        +datetime votado_em
    }

    Manutencao "1" *-- "0..*" Documento : documentos
    Chamado "1" *-- "1..maximo_fotos" FotoChamado : fotos
    Votacao "1" *-- "2..*" OpcaoVotacao : opcoes
    Votacao "1" *-- "0..*" Voto : votos
    OpcaoVotacao "0..*" --> "1" Manutencao : prioriza
    Voto "0..*" --> "1" OpcaoVotacao : seleciona

    ControladorCondominio ..> Manutencao : cria e consulta
    ControladorCondominio ..> Documento : anexa e disponibiliza
    ControladorCondominio ..> Chamado : abre reporte
    ControladorCondominio ..> FotoChamado : cria metadados
    ControladorCondominio ..> Votacao : cria, consulta e apura
    ControladorCondominio ..> OpcaoVotacao : cria e seleciona
    ControladorCondominio ..> Voto : registra e persiste
```
