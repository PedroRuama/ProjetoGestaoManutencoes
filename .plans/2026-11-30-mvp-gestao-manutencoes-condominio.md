# Plano: MVP da área de gestão de manutenções do condomínio (T8)

## 1. Objetivo

Planejar a implementação do MVP do módulo de gestão de manutenções do condomínio para concluir as User Stories US17, US18, US19, US20 e US21. A solução deverá permitir ao síndico cadastrar o cronograma, vincular documentos e abrir votações de prioridade, além de permitir ao morador acompanhar manutenções, consultar documentos públicos, reportar necessidades com fotos e votar uma única vez.

O plano adota Arquitetura em Camadas e MVC na apresentação. `ControladorCondominio` será a Facade da camada de aplicação: as rotas não acessarão SQL, arquivos ou regras de domínio diretamente.

Este documento é o contrato de implementação e também registra o progresso confirmado no repositório. Em 2026-12-01, os Passos 1 a 6 estão concluídos. O Passo 3 não usa ferramenta de migrations: o DDL versionado e seus ajustes são aplicados manualmente pelo phpMyAdmin.

### Progresso da implementação

| Etapa | Estado | Evidência principal |
|---|---|---|
| Passo 1 — Fundação/configuração/factory | **CONCLUÍDO** | `Manutencoes/app.py`, `Manutencoes/condominio/__init__.py`, `config.py`, `extensoes.py`, apresentação inicial e conexão lazy MySQL |
| Passo 2 — Domínio, erros e contratos | **CONCLUÍDO** | `Manutencoes/condominio/dominio/` e `Manutencoes/tests/dominio/` |
| Passo 3 — Schema e infraestrutura MySQL | **CONCLUÍDO** | `Manutencoes/sql/schema.sql`, `Manutencoes/condominio/infra/banco/{conexao.py,repositorios.py,unidade_trabalho.py}` e `Manutencoes/tests/infra/` |
| Passo 4 — Armazenamento privado | **CONCLUÍDO** | `Manutencoes/condominio/infra/armazenamento/`, composição na factory e `Manutencoes/tests/infra/armazenamento/` |
| Passo 5 — Facade e casos de uso | **CONCLUÍDO** | `Manutencoes/condominio/aplicacao/`, extensões dos repositories e `Manutencoes/tests/aplicacao/` |
| Passo 6 — Controllers HTTP e rotas | **CONCLUÍDO** | `Manutencoes/condominio/apresentacao/`, composição da Facade na factory e `Manutencoes/tests/apresentacao/` |
| Passos 7 a 9 | **PENDENTE** | Views completas e aceite integrado conforme a ordem da seção 18 |

## 2. Contexto e problema

O repositório contém somente um protótipo Flask de agenda de contatos, sem as entidades, tabelas, telas, rotas ou testes do domínio de manutenção. O arquivo `Manutencoes/app.py` concentra configuração, rotas, SQL e HTML; `Manutencoes/templates/agenda.html` contém a única View. Portanto, o MVP será uma substituição controlada do protótipo, e não uma extensão de um módulo de manutenção existente.

Problemas atuais relevantes:

- não há separação MVC ou em camadas;
- não há persistência para manutenções, documentos, reportes, fotos, votações ou votos;
- não há tratamento de upload nem controle de visibilidade de arquivos;
- não há identidade/autorização de morador e síndico no repositório;
- as credenciais MySQL estão escritas diretamente em `app.py` e devem sair do código;
- não há manifesto de dependências, migrations ou testes;
- o ambiente virtual está dentro de `Manutencoes/`, misturado ao código-fonte;
- o diagrama inicial não representa opções/votos nem múltiplas fotos de reporte.

## 3. Requisitos identificados

### US17 — Cadastrar cronograma de manutenções

- AC 17.1: o cadastro deve exigir, no mínimo, a descrição do serviço e a data prevista para realização;
- AC 17.2: a data prevista não pode ser anterior à data corrente do condomínio;
- AC 17.3: uma manutenção recém-cadastrada deve começar com status `AGENDADA`;
- somente síndico/administrador pode cadastrar manutenção;
- título, tipo e prazo final continuam no modelo do MVP para apoiar identificação e acompanhamento; a View deverá deixar explícitos os campos obrigatórios definidos no formulário;
- quando informado, o prazo final deve ser igual ou posterior à data prevista;
- o cadastro válido aparece imediatamente no cronograma/listagem.

### US18 — Anexar documentos de manutenção

- AC 18.1: aceitar somente PDF, JPG/JPEG ou PNG, com limite máximo de 10 MiB (10 × 1024 × 1024 bytes) por arquivo;
- AC 18.2: o tipo do documento é obrigatório e aceita somente `ORCAMENTO` ou `NOTA_FISCAL`, apresentados na interface como “Orçamento” e “Nota Fiscal”;
- AC 18.3: todo documento permanece vinculado à manutenção correspondente para consulta e download por usuários autorizados;
- somente síndico/administrador pode anexar documento a uma manutenção existente;
- extensão, MIME e tamanho são validados no servidor; o banco reforça os metadados possíveis, mas a inspeção real do conteúdo pertence ao Passo 4;
- documentos públicos são exibidos ao morador em US19; documentos internos não são expostos;
- o arquivo recebe nome físico seguro e os metadados/vínculo ficam no banco.

### US19 — Acompanhamento de manutenção

- AC 19.1: morador visualiza manutenções `AGENDADA`, `EM_ANDAMENTO` ou `ATRASADA`, com status e prazo estimado;
- AC 19.2: detalhes mostram título, descrição, status, prazo e somente documentos públicos;
- AC 19.3: lista vazia mostra mensagem explícita, sem erro ou tela em branco;
- atualização de status e automação de atraso não fazem parte desta sprint.

Correção do mapeamento inicial: as classes centrais desta história são `Manutencao`, `Documento` e `ControladorCondominio`; `Votacao` não é necessária para acompanhar uma manutenção.

### US20 — Reportar necessidade de mudança

- AC 20.1: localização obrigatória, descrição com no mínimo 20 caracteres e uma ou mais fotos;
- AC 20.2: todas as imagens respeitam formatos, MIME, quantidade e tamanho configurados;
- AC 20.3: criação atômica gera e apresenta protocolo único;
- triagem ou mudança de status pelo síndico fica fora do escopo desta sprint.

### US21 — Levantar votação sobre manutenção a priorizar

- AC 21.1: somente síndico cria votação; deve selecionar ao menos duas manutenções distintas e definir encerramento futuro;
- AC 21.2: morador autenticado vota uma única vez por votação enquanto ela estiver vigente;
- AC 21.3: após o encerramento, novos votos são rejeitados e o resultado consolidado é visível a moradores e síndicos;
- o estado vigente/encerrado deve ser derivado de `data_inicio`/`data_fim`, e não depender apenas de um texto persistido que possa ficar inconsistente.

### Fora do escopo

- análise/triagem dos reportes pelo síndico;
- edição ou exclusão de manutenção/documento/reporte/votação;
- alteração manual de status e job automático para marcar manutenção atrasada;
- notificações por e-mail/push;
- votação anônima, quórum, empate ou auditoria jurídica de assembleia;
- armazenamento em nuvem e antivírus (podem substituir o armazenamento local depois);
- criação completa do módulo de autenticação, salvo o contrato mínimo de usuário atual descrito nas Assunções.

## 4. Arquitetura atual relevante

### Arquivos confirmados

- `Manutencoes/app.py`: aplicação Flask monolítica; possui duas rotas de agenda, conexão MySQL direta e credenciais embutidas.
- `Manutencoes/templates/agenda.html`: formulário HTML da agenda de contatos.
- `diagrama_T8.md`: diagrama inicial fornecido como base.
- `.gitignore`: existe, mas atualmente ignora somente `.agents` e não cobre ambiente virtual, cache, uploads ou `.env`.

Não existem no projeto models, controllers separados, repositories, migrations, CSS/JS próprios, testes ou arquivo de dependências.

### Arquitetura-alvo em camadas

1. **Apresentação (MVC — View/Controller web):** Blueprints Flask recebem request, identificam o ator, chamam a Facade e renderizam templates. Não contêm SQL nem regra de negócio.
2. **Aplicação (Facade):** `ControladorCondominio` expõe casos de uso simples e coordena validação, repositórios, transações e armazenamento de arquivos.
3. **Domínio (Model):** entidades e enums expressam invariantes de manutenção, documento, chamado/reporte, fotos, votação, opções e votos.
4. **Infraestrutura:** conexão MySQL, repositories, unidade de trabalho, armazenamento local e schema SQL manual.

No MVC, os templates são a View; os Blueprints são os Controllers HTTP; entidades, regras e dados de exibição originados da Facade compõem o Model. A Facade não substitui o Controller HTTP: ela evita que ele conheça os detalhes das camadas inferiores.

## 5. Estratégia proposta

### Estrutura modular

Transformar `Manutencoes/` em um pacote Flask com application factory. Manter uma Facade única como porta de entrada dos casos de uso, mas dividi-la internamente por métodos coesos e delegar persistência aos repositories. Isso preserva o padrão Facade solicitado sem recriar um arquivo monolítico.

### Modelo de domínio proposto

Atualizar o diagrama para as seguintes responsabilidades e métodos:

- `Manutencao`: `criar(dados)`, `validar_cronograma()`, `esta_visivel_no_acompanhamento()` e `adicionar_documento(documento)`;
- `Documento`: `criar_metadados(...)`, `validar_upload(...)` e `eh_publico()`;
- `Chamado` (nome de domínio mantido por compatibilidade com o diagrama; na interface será “reporte”): `abrir(...)`, `validar_descricao()` e `gerar_protocolo()`;
- `FotoChamado` (nova): metadados independentes para permitir uma ou mais fotos;
- `Votacao`: `criar(...)`, `esta_aberta(agora)`, `esta_encerrada(agora)` e `validar_opcoes()`;
- `OpcaoVotacao` (nova): liga uma votação a uma manutenção selecionável;
- `Voto` (nova): registra morador, votação, opção e instante do voto; restrição única garante AC 21.2 mesmo sob concorrência;
- `ControladorCondominio`: métodos públicos da Facade descritos abaixo;
- repositories (novos): isolam consultas e comandos SQL de cada agregado;
- `ArmazenamentoArquivo` (novo contrato) e `ArmazenamentoLocal` (implementação): validam e salvam uploads fora da pasta pública.

Não é necessário criar uma entidade `Morador` duplicada neste módulo. `id_morador` será uma referência ao usuário fornecido pelo mecanismo de identidade da aplicação. Se nenhum mecanismo externo existir, será necessária uma decisão antes da implementação (Questão Q1).

### Métodos propostos para a Facade

- `cadastrar_manutencao(dados, ator)` — valida papel do síndico, cria e persiste o cronograma;
- `anexar_documento(id_manutencao, arquivo, metadados, ator)` — autoriza, valida, grava arquivo/metadados de forma compensável;
- `listar_manutencoes_em_curso(ator)` — retorna somente estados visíveis, ordenados por data/prazo;
- `detalhar_manutencao(id_manutencao, ator)` — retorna detalhes e filtra documentos conforme o papel/visibilidade;
- `baixar_documento_publico(id_documento, ator)` — valida vínculo e visibilidade antes de servir o arquivo;
- `abrir_chamado_mudanca(dados, fotos, ator)` — valida campos/fotos, gera protocolo e persiste atomicamente;
- `levantar_votacao_prioridade(opcoes_manutencao, data_fim, ator)` — cria votação e opções em uma transação;
- `listar_votacoes(ator)` e `detalhar_votacao(id_votacao, ator)` — apresentam situação, opções e, quando encerrada, totais;
- `registrar_voto(id_votacao, id_opcao, ator)` — valida prazo/opção e trata duplicidade;
- `obter_resultado_votacao(id_votacao, ator)` — consolida contagens após o encerramento.

### Segurança e arquivos

- configurações e segredos saem do código e são lidos de variáveis de ambiente;
- uploads ficam em diretório privado configurável (`UPLOAD_ROOT`), nunca diretamente em `static/`;
- nomes originais são apenas metadados; o nome físico usa UUID e extensão normalizada;
- downloads passam por Controller e autorização; caminhos enviados pelo cliente nunca são usados diretamente;
- validar extensão e MIME detectável, limite por arquivo e limite de quantidade;
- tamanho total da requisição também é limitado por `MAX_CONTENT_LENGTH`;
- formulários POST devem possuir proteção CSRF;
- queries usam parâmetros, transações e constraints do banco;
- mensagens ao usuário não exibem stack trace, SQL ou caminho físico.

### Parâmetros iniciais recomendados (configuráveis)

- fotos: JPEG, PNG e WebP; até 5 fotos; até 10 MiB por foto;
- documentos: PDF, JPEG e PNG; até 10 MiB por arquivo;
- timezone de negócio: `America/Sao_Paulo`, persistindo timestamps em UTC;
- protocolo: valor aleatório não sequencial, por exemplo prefixo `REP-` mais identificador único. O formato exato deverá ser confirmado.

## 6. Fluxo da solução

### Cadastro e documento (US17/US18)

1. Síndico abre formulário e envia os dados.
2. Controller obtém ator da sessão e chama `cadastrar_manutencao`.
3. Facade autoriza, normaliza/valida e persiste via repository.
4. Para documento, Facade valida manutenção e upload, salva o arquivo e persiste seus metadados.
5. Se o INSERT falhar depois de salvar o arquivo, a Facade remove o arquivo recém-criado como compensação.
6. View exibe confirmação e dados atuais do cronograma.

### Acompanhamento (US19)

1. Morador acessa a lista.
2. Facade consulta somente manutenções agendadas/ativas e retorna um View Model com status e prazo.
3. View apresenta cards/tabela ou estado vazio explícito.
4. No detalhe, a Facade inclui apenas documentos marcados como públicos.
5. O download é mediado por uma rota que revalida a visibilidade.

### Reporte (US20)

1. Morador envia localização, descrição e uma ou mais fotos.
2. Facade valida tudo antes de persistir, inclusive cada upload.
3. Arquivos são salvos com nomes seguros; chamado e fotos são gravados em uma transação.
4. Falha de banco remove arquivos já salvos; falha de qualquer foto cancela o conjunto.
5. View de sucesso exibe o protocolo único.

### Votação (US21)

1. Síndico seleciona ao menos duas manutenções distintas e encerramento futuro.
2. Facade cria votação e opções numa transação.
3. Morador acessa uma votação vigente e envia uma opção pertencente a ela.
4. Facade verifica prazo; constraint `UNIQUE(votacao_id, morador_id)` elimina voto duplo inclusive em requisições simultâneas.
5. Após o prazo, POST de voto retorna regra de negócio violada e o GET apresenta contagem consolidada.

### Diagrama de classes revisado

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

## 7. Etapas de implementação

### Passo 1 — Preparar fundação, configuração e application factory

**Estado: CONCLUÍDO em 2026-11-30.** Implementado em `Manutencoes/app.py`, `Manutencoes/condominio/__init__.py`, `config.py`, `extensoes.py`, `apresentacao/`, `infra/banco/conexao.py`, `.env.example` e `requirements.txt`.

1. **Objetivo:** separar inicialização/configuração do código web e remover segredos do fonte.
2. **Arquivos envolvidos:** modificar `Manutencoes/app.py` e `.gitignore`; criar `Manutencoes/requirements.txt`, `Manutencoes/.env.example`, `Manutencoes/condominio/__init__.py`, `Manutencoes/condominio/config.py` e módulos `__init__.py`.
3. **Alterações esperadas:** factory `create_app`, carregamento de ambiente, registro dos Blueprints, limites de upload, conexão e tratamento padronizado de erros. `app.py` vira apenas entry point.
4. **Dependências:** decisão Q1 sobre identidade; escolha de biblioteca CSRF e detecção MIME.
5. **Decisões:** nenhuma credencial real em `.env.example`; uploads e `.env` ignorados; preservar Python 3.14 somente se as dependências forem compatíveis.
6. **Validações/testes:** app inicia em configuração de teste sem MySQL real; ausência de segredo obrigatório falha com mensagem clara; segredos não aparecem no repositório.
7. **Critério de conclusão:** aplicação factory funcional, configuração externa e estrutura de camadas importável.

### Passo 2 — Modelar domínio, erros e contratos

**Estado: CONCLUÍDO em 2026-12-01.** Implementado em `Manutencoes/condominio/dominio/{enums.py,excecoes.py,entidades/,contratos/}` e validado por `Manutencoes/tests/dominio/`. Os ACs oficiais estão implementados por `StatusManutencao.AGENDADA`, `TipoDocumento`, política PDF/JPG/JPEG/PNG de 10 MiB, vínculo `Documento.id_manutencao` e rejeição de datas passadas em `Manutencao.criar()`.

1. **Objetivo:** representar regras sem acoplamento a Flask ou MySQL.
2. **Arquivos envolvidos:** criar arquivos em `condominio/dominio/` para entidades, enums, exceções e contrato de armazenamento.
3. **Alterações esperadas:** criar `Manutencao`, `Documento`, `Chamado`, `FotoChamado`, `Votacao`, `OpcaoVotacao`, `Voto`, enums e erros (`ValidacaoErro`, `NaoEncontradoErro`, `PermissaoErro`, `ConflitoErro`, `VotacaoEncerradaErro`).
4. **Dependências:** parâmetros de upload e formato do protocolo.
5. **Decisões:** datas timezone-aware; enums no código e `CHECK`/validação no banco; múltiplas fotos normalizadas.
6. **Validações/testes:** testes unitários de datas, descrição, quantidade de opções, estado da votação, estados visíveis e protocolo.
7. **Critério de conclusão:** todas as invariantes das cinco histórias são testáveis sem servidor ou banco.

### Passo 3 — Criar schema SQL manual e infraestrutura MySQL

**Estado: CONCLUÍDO em 2026-12-01.** Não há migration nem execução automática do DDL. O schema completo está em `Manutencoes/sql/schema.sql` para aplicação manual pelo usuário no phpMyAdmin. Os adaptadores estão em `Manutencoes/condominio/infra/banco/repositorios.py` e `unidade_trabalho.py`; os testes sem banco ativo estão em `Manutencoes/tests/infra/`.

1. **Objetivo:** persistir agregados com integridade e transações.
2. **Arquivos envolvidos:** criar `Manutencoes/sql/schema.sql`, unidade de trabalho e repositories em `condominio/infra/banco/`; reutilizar a conexão existente.
3. **Alterações esperadas:** script SQL manual com tabelas, usuários fictícios, FKs, índices e constraints; mapeamento linha-entidade; consultas parametrizadas; commit/rollback centralizados.
4. **Dependências:** Passo 2 e identificação da tabela/serviço de usuários para FKs de morador.
5. **Decisões:** não criar tabelas em runtime e não fornecer rollback automatizado; o usuário aplicará o SQL no phpMyAdmin; opção de votação referencia manutenção e voto referencia opção/votação.
6. **Validações/testes:** validar sintaxe/estrutura do SQL sem executá-lo automaticamente; FKs/uniques devem rejeitar inconsistências; repositories devem ser testáveis e rollback não pode deixar dados parciais.
7. **Critério de conclusão:** SQL completo disponível para aplicação manual, repositories/unidade de trabalho implementados, e unicidade de voto/protocolo garantida no schema.

### Passo 4 — Implementar armazenamento privado de uploads

**Estado: CONCLUÍDO em 2026-12-01.** Implementado em `Manutencoes/condominio/infra/armazenamento/{detector.py,local.py,__init__.py}`, integrado à factory em `Manutencoes/condominio/__init__.py` e validado por `Manutencoes/tests/infra/armazenamento/`. O contrato `ArquivoArmazenado` passou a fornecer também a extensão detectada.

1. **Objetivo:** suportar documentos e fotos de modo seguro e substituível.
2. **Arquivos envolvidos:** criar `infra/armazenamento/local.py` e utilitários de upload; configurar diretório/limites.
3. **Alterações esperadas:** validação de extensão/MIME/tamanho, UUID físico, metadados originais, leitura segura e remoção compensatória.
4. **Dependências:** Passos 1 e 2; biblioteca de MIME definida.
5. **Decisões:** nunca aceitar caminho do request; nunca servir diretório inteiro; gravação com nome não previsível.
6. **Validações/testes:** arquivo válido, extensão disfarçada, tamanho excedido, nome malicioso, arquivo vazio, compensação após falha.
7. **Critério de conclusão:** uploads válidos são recuperáveis por identificador e inválidos não deixam resíduos.

### Passo 5 — Implementar a Facade `ControladorCondominio`

**Estado: CONCLUÍDO em 2026-12-01.** Implementado em `Manutencoes/condominio/aplicacao/{dtos.py,controlador_condominio.py}`, com API pública em `aplicacao/__init__.py`, políticas expostas pelo container de storage e consultas complementares nos repositories. Os casos de uso das US17–US21 possuem autorização baseada no usuário fictício persistido, relógio/timezone injetáveis, DTOs imutáveis, compensação de arquivos e testes isolados. A composição da Facade na factory e a seleção HTTP do ator permanecem corretamente reservadas ao Passo 6.

1. **Objetivo:** centralizar os casos de uso e manter Controllers HTTP finos.
2. **Arquivos envolvidos:** criar `condominio/aplicacao/controlador_condominio.py`, DTOs/View Models e serviço de identidade/ator.
3. **Alterações esperadas:** implementar os métodos definidos na seção 5, autorização por papel, transações e conversão de falhas de infraestrutura em erros da aplicação.
4. **Dependências:** Passos 2 a 4.
5. **Decisões:** resultado só é liberado após fim; documentos são filtrados na consulta e revalidados no download; estado da votação usa relógio injetável para testes.
6. **Validações/testes:** testes unitários da Facade com doubles para repository/storage/relógio, cobrindo sucesso e erros.
7. **Critério de conclusão:** cada US possui caso de uso completo, independente de template e request Flask.

### Passo 6 — Implementar Controllers HTTP e contratos de rotas

**Estado: CONCLUÍDO em 2026-12-01.** Implementado com Blueprints em `condominio/apresentacao/controllers/`, identidade demonstrativa contendo somente `usuario_id` na sessão, parsers HTTP, handlers 400/401/403/404/409/413/500, PRG, download autorizado e composição de `ControladorCondominio`/`UnidadeTrabalhoMySQL` na factory. Foram criados templates contratuais mínimos para manter todos os GETs executáveis; o conteúdo visual e os formulários completos continuam nos Passos 7 e 8. A suíte HTTP usa Facade injetada, sem MySQL real, e valida os contratos de integração.

1. **Objetivo:** expor os casos de uso via Flask e garantir PRG (Post/Redirect/Get).
2. **Arquivos envolvidos:** criar Blueprints `manutencoes.py`, `reportes.py`, `votacoes.py`, integração de identidade e handlers de erro.
3. **Alterações esperadas:** parse/normalização de formulário, chamada exclusiva à Facade, flash messages, códigos HTTP coerentes, download autorizado.
4. **Dependências:** Passos 1 e 5.
5. **Decisões:** HTML server-side para o MVP; POST bem-sucedido redireciona; 400 validação, 401/403 identidade/permissão, 404 recurso e 409 conflito/voto repetido ou encerrado.
6. **Validações/testes:** client Flask verifica métodos, redirects, papéis, CSRF, status e que Controllers não acessam SQL.
7. **Critério de conclusão:** contratos da seção 10 respondem corretamente e somente por meio da Facade.

### Passo 7 — Construir Views do síndico (US17, US18 e criação da US21)

**Estado: CONCLUÍDO em 2026-12-01.** Foram implementados o layout compartilhado, seleção de identidade diretamente no início, navegação de acesso no conteúdo conforme o papel persistido, feedback por `flash`, formulários completos de cadastro de manutenção, anexo de documento e criação de votação, além das listas e detalhes necessários à jornada sem URLs manuais. Erros recuperáveis retornam ao formulário com status 400 e preservam apenas dados não sensíveis; arquivos nunca são repopulados. As opções de votação agora expõem títulos carregados em lote, a autorização de upload é verificada antes do parsing e a renderização do erro 500 não reconsulta a identidade. A suíte acumulada possui 70 testes aprovados. O voto, reporte e acabamento específico do morador permanecem no Passo 8.

1. **Objetivo:** oferecer formulários e feedback acessíveis ao síndico.
2. **Arquivos envolvidos:** criar layout, templates de cronograma/cadastro/detalhe/anexo e criação de votação; criar CSS mínimo.
3. **Alterações esperadas:** campos obrigatórios, erros por campo, seleção de duas ou mais manutenções, datas, visibilidade de documento e feedback de sucesso.
4. **Dependências:** Passo 6.
5. **Decisões:** validação HTML melhora UX, mas servidor continua sendo fonte da verdade.
6. **Validações/testes:** renderização, labels, estado de erro preservando dados não sensíveis, navegação por teclado e mensagens compreensíveis.
7. **Critério de conclusão:** síndico conclui os três fluxos ponta a ponta sem inserir URL manualmente.

### Passo 8 — Construir Views do morador (US19, US20 e voto da US21)

1. **Objetivo:** permitir acompanhamento, reporte e votação.
2. **Arquivos envolvidos:** criar templates de lista/detalhe/estado vazio, reporte/confirmação e lista/detalhe/resultado de votação.
3. **Alterações esperadas:** status/prazo visíveis, documentos públicos, múltiplas fotos, protocolo, bloqueio visual de segundo voto e resultado encerrado.
4. **Dependências:** Passo 6.
5. **Decisões:** bloqueio visual não substitui constraints; resultado vigente não mostra consolidação, salvo decisão contrária explícita.
6. **Validações/testes:** estados vazio/ativo/encerrado, documento interno ausente, erros de upload e protocolo exibido.
7. **Critério de conclusão:** todos os critérios AC 19.1–19.3, AC 20.1–20.3 e AC 21.2–21.3 são demonstráveis pela interface.

### Passo 9 — Testes integrados, segurança e aceite da sprint

1. **Objetivo:** provar o fluxo completo e evitar regressões.
2. **Arquivos envolvidos:** fixtures, testes unitários, integração MySQL, testes web e documentação de execução.
3. **Alterações esperadas:** massa isolada, storage temporário, relógio controlável, cenários das cinco histórias e comandos de setup/teste.
4. **Dependências:** Passos 1 a 8.
5. **Decisões:** testes não usam credenciais/arquivos reais; cada teste limpa banco e diretório temporário.
6. **Validações/testes:** matriz da seção 12, incluindo concorrência de voto e uploads adversariais.
7. **Critério de conclusão:** suíte verde, schema manual reproduzível e checklist da seção 13 atendido.

## 8. Arquivos envolvidos

Esta seção registra o estado real após o Passo 7. “Concluído” significa que a responsabilidade prevista até esta etapa está implementada; reporte, voto e acabamento específico do morador serão ampliados no Passo 8.

| Caminho | Operação realizada | Estado atual | Responsabilidade | Passo |
|---|---|---|---|---|
| `Manutencoes/app.py` | MODIFICADO | **CONCLUÍDO** | Entry point mínimo da application factory | 1 |
| `.gitignore` | MODIFICADO | **CONCLUÍDO** | Ignorar segredos, uploads, caches e ambiente virtual | 1 |
| `Manutencoes/requirements.txt` | CRIADO | **CONCLUÍDO** | Dependências reproduzíveis | 1 |
| `Manutencoes/.env.example` | CRIADO/MODIFICADO | **CONCLUÍDO** | Configurações sem segredos e limites coerentes de upload | 1/6 |
| `Manutencoes/condominio/{__init__.py,config.py,extensoes.py}` | CRIADO/MODIFICADO | **CONCLUÍDO** | Factory, composição da Facade/UoW, configuração, CSRF e contexto de identidade persistida | 1/6/7 |
| `Manutencoes/condominio/dominio/` | CRIADO | **CONCLUÍDO** | Entidades, enums, erros e contratos neutros | 2 |
| `diagrama_T8.md` | MODIFICADO | **CONCLUÍDO** | Modelo de domínio revisado | 2 |
| `Manutencoes/sql/schema.sql` | CRIADO/MODIFICADO | **CONCLUÍDO** | DDL completo, constraints e usuários fictícios | 3/6 |
| `Manutencoes/sql/alteracao_fotos_10mib.sql` | CRIADO | **CONCLUÍDO** | Ajuste manual de bancos já instalados para fotos de 10 MiB | 6 |
| `Manutencoes/condominio/infra/banco/` | CRIADO/MODIFICADO | **CONCLUÍDO** | Conexão lazy, repositories parametrizados e UoW | 3/5/6 |
| `Manutencoes/tests/infra/` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 6** | Schema, UoW e armazenamento sem banco ativo | 3/4/6 |
| `Manutencoes/condominio/infra/armazenamento/` | CRIADO | **CONCLUÍDO** | Detector binário e storage privado substituível | 4 |
| `Manutencoes/condominio/aplicacao/` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Facade, DTOs, identidade persistida, relógio local e casos de uso US17–US21 | 5/6/7 |
| `Manutencoes/tests/aplicacao/` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Testes isolados da Facade, doubles e títulos das opções de votação | 5/6/7 |
| `Manutencoes/condominio/apresentacao/{dependencias.py,identidade.py,parsers.py,erros.py}` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Dependências HTTP, usuário persistido no layout, parsing e erros seguros | 6/7 |
| `Manutencoes/condominio/apresentacao/controllers/` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Blueprints, PRG e recuperação dos formulários de gestão após validação | 1/6/7 |
| `Manutencoes/tests/apresentacao/` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Contratos HTTP, formulários, layout, PRG, CSRF, uploads, download e códigos de erro | 6/7 |
| `Manutencoes/condominio/templates/base.html` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Layout acessível, navegação por papel persistido e feedback compartilhado | 1/7/8 |
| `Manutencoes/condominio/templates/identidade/selecionar.html` | CRIADO | **CONCLUÍDO PARA DEMONSTRAÇÃO** | Seleção do usuário fictício ativo | 6 |
| `Manutencoes/condominio/templates/manutencoes/*.html` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Cadastro, cronograma, detalhe e anexo completos; acabamento do morador compartilhado com o Passo 8 | 6/7/8 |
| `Manutencoes/condominio/templates/reportes/*.html` | CRIADO | **CONTRATO CONCLUÍDO; VIEW PENDENTE** | Contextos executáveis; formulário completo no Passo 8 | 6/8 |
| `Manutencoes/condominio/templates/votacoes/*.html` | CRIADO/MODIFICADO | **CRIAÇÃO CONCLUÍDA; VOTO DO MORADOR PENDENTE** | Lista, criação e detalhe com títulos/resultados; interação de voto no Passo 8 | 6/7/8 |
| `Manutencoes/condominio/static/css/app.css` | CRIADO/MODIFICADO | **CONCLUÍDO ATÉ O PASSO 7** | Sistema visual responsivo e acessível compartilhado com o Passo 8 | 1/7/8 |
| `Manutencoes/README.md` | A CRIAR | **PENDENTE** | Setup, schema manual, execução e testes | 9 |

O protótipo `Manutencoes/templates/agenda.html` já não existe e não há rota de agenda remanescente. O ambiente virtual continua no diretório do projeto, mas está ignorado; sua remoção física não faz parte deste passo.

## 9. Banco de dados e schema SQL manual

Não será adotada ferramenta de migration neste MVP. `Manutencoes/sql/schema.sql` será a fonte versionada do schema e deverá ser aplicado manualmente no banco `condominio_manutencoes` pelo phpMyAdmin. A aplicação nunca executará DDL durante import ou inicialização.

### Tabelas propostas

- `usuario`: `id`, `nome`, `papel`, `ativo`, com moradores e perfis administrativos fictícios predefinidos para demonstração;
- `manutencao`: `id`, `titulo`, `tipo`, `data_prevista`, `descricao`, `status` (`AGENDADA` por padrão), `prazo_estimado`, `criado_por`, `criado_em`;
- `documento_manutencao`: `id`, `manutencao_id`, `tipo_documento`, `nome_original`, `nome_armazenado`, `mime_type`, `tamanho_bytes`, `publico`, `criado_em`;
- `chamado_mudanca`: `id`, `morador_id`, `protocolo`, `localizacao`, `descricao`, `status`, `criado_em`;
- `foto_chamado`: `id`, `chamado_id`, `nome_original`, `nome_armazenado`, `mime_type`, `tamanho_bytes`, `criado_em`;
- `votacao`: `id`, `data_inicio`, `data_fim`, `criado_por`, `criado_em`;
- `opcao_votacao`: `id`, `votacao_id`, `manutencao_id`, com unicidade do par;
- `voto`: `id`, `votacao_id`, `opcao_id`, `morador_id`, `votado_em`, com `UNIQUE(votacao_id, morador_id)`.

### Integridade e índices

- FKs de documento→manutenção, foto→chamado, opção→votação/manutenção e voto→votação/opção;
- `UNIQUE(protocolo)`;
- `UNIQUE(votacao_id, manutencao_id)` nas opções;
- `UNIQUE(votacao_id, morador_id)` nos votos;
- índices de acompanhamento em `(status, data_prevista, prazo_estimado)`;
- índices para `documento_manutencao(manutencao_id, publico)`, `opcao_votacao(votacao_id)` e `voto(votacao_id, opcao_id)`;
- validar no serviço que `opcao_id` pertence à `votacao_id`; se a versão MySQL/estrutura permitir, reforçar com FK composta;
- `data_fim > data_inicio`; se `CHECK` não for garantido pela versão alvo, manter validação obrigatória na Facade;
- FKs de `morador_id`/`criado_por` apontam para a tabela demonstrativa `usuario`, conforme resposta Q1.
- `documento_manutencao.tipo_documento` aceita somente `ORCAMENTO`/`NOTA_FISCAL`;
- documentos limitados por metadados a PDF/JPG/JPEG/PNG e no máximo 10 MiB; a validação de conteúdo continua obrigatória antes do INSERT;
- a regra “data prevista não pode estar no passado” é temporal e será aplicada no domínio/Facade, pois um `CHECK` com data corrente não é portável/confiável entre versões MySQL.

O schema deve ser aplicado manualmente e nunca automaticamente ao importar a aplicação. Alterações futuras exigirão novo script SQL explicitamente revisado.

Para bancos que já receberam o schema antes da decisão de 10 MiB por foto, aplicar também `Manutencoes/sql/alteracao_fotos_10mib.sql`. Instalações novas já recebem o limite correto diretamente de `schema.sql`.

## 10. APIs e contratos

O MVP será HTML server-side. “Contrato” abaixo define rotas, dados principais e resultado; não implica API JSON.

| Método e rota | Papel | Entrada | Saída principal |
|---|---|---|---|
| `GET /identidade` | público demonstrativo | — | seleção de usuário fictício ativo |
| `POST /identidade` | público demonstrativo | `usuario_id` | grava somente o ID na sessão e redireciona |
| `POST /identidade/sair` | usuário selecionado | — | remove identidade/última confirmação e redireciona |
| `GET /manutencoes` | morador/síndico | — | lista ativa/agendada ou estado vazio |
| `GET /manutencoes/<id>` | morador/síndico | id | detalhe; morador recebe só documentos públicos |
| `GET /sindico/manutencoes/nova` | síndico | — | formulário US17 |
| `POST /sindico/manutencoes` | síndico | título, tipo, data, descrição, prazo | redirect para detalhe |
| `POST /sindico/manutencoes/<id>/documentos` | síndico | multipart: arquivo, tipo, público | redirect com confirmação |
| `GET /documentos/<id>/download` | autorizado | id | arquivo se visível ao ator |
| `GET /reportes/novo` | morador | — | formulário US20 |
| `POST /reportes` | morador | localização, descrição, `fotos[]` | redirect para confirmação/protocolo |
| `GET /reportes/<protocolo>/confirmacao` | autor | protocolo | confirmação sem expor dados de terceiros |
| `GET /votacoes` | morador/síndico | — | lista com estado derivado |
| `GET /sindico/votacoes/nova` | síndico | — | formulário com manutenções elegíveis |
| `POST /sindico/votacoes` | síndico | `manutencao_ids[]`, data_fim | redirect para detalhe |
| `GET /votacoes/<id>` | morador/síndico | id | opções ou resultado se encerrada |
| `POST /votacoes/<id>/votos` | morador | opcao_id | redirect; rejeita repetido/encerrado |

Todos os POST recebem token CSRF. Datas HTML são interpretadas no timezone do condomínio e convertidas para UTC. Erros de domínio são mapeados para mensagens e códigos coerentes; erros internos são registrados sem detalhes sensíveis na tela.

## 11. Validações e regras de negócio

- `titulo`, `tipo`, `descricao`, `localizacao` não aceitam valor vazio após trim;
- descrição do reporte tem pelo menos 20 caracteres após trim;
- prazo estimado deve ser coerente com data prevista; a interpretação exata de `prazoEstimado` precisa de Q2;
- descrição do serviço e data prevista são o mínimo obrigatório de US17;
- data prevista anterior à data corrente do condomínio é rejeitada;
- status de manutenção pertence ao enum; neste MVP o cadastro usa `AGENDADA`;
- acompanhamento inclui apenas `AGENDADA`, `EM_ANDAMENTO`, `ATRASADA`; `CONCLUIDA`/`CANCELADA` ficam fora da lista principal;
- documento só referencia manutenção existente e só é público se flag explícita estiver verdadeira;
- documento aceita somente PDF/JPG/JPEG/PNG, até 10 MiB e tipos `ORCAMENTO`/`NOTA_FISCAL`;
- cada reporte exige de 1 a 5 fotos válidas; falha de uma invalida o envio completo;
- protocolo não pode colidir; em colisão rara, gerar novamente dentro de limite controlado;
- votação exige duas ou mais manutenções distintas e existentes;
- `data_fim` precisa ser futura no instante da criação;
- votação aceita voto quando `data_inicio <= agora < data_fim`;
- opção votada deve pertencer à votação;
- um morador tem no máximo um voto por votação; tentativa repetida não altera o primeiro voto;
- resultado consolidado é exibido somente quando `agora >= data_fim`;
- autorização é validada na Facade, não apenas escondendo botões;
- identificadores e nomes físicos nunca são confiados ao cliente.

## 12. Estratégia de testes

### Unitários de domínio

- manutenção válida/inválida, estados visíveis e intervalo de datas;
- descrição do reporte com 19/20 caracteres e localização vazia;
- votação com 0, 1, 2, opções repetidas e fim passado/futuro;
- fronteiras temporais exatamente em `data_inicio` e `data_fim`;
- protocolo no formato escolhido e sem dependência de ID sequencial.

### Unitários da Facade

- autorização de morador versus síndico em cada método;
- filtro de documentos públicos para morador;
- estado vazio de manutenções;
- rejeição de upload e compensação de arquivo;
- rollback de reporte/fotos e votação/opções;
- voto duplicado traduzido em conflito amigável;
- relógio injetável para votação vigente/encerrada;
- resultado agrupado por opção, inclusive opção com zero votos.

### Integração de banco/storage

- aplicação manual do `schema.sql` em banco limpo de teste e inspeção das tabelas/seeds;
- round-trip de todos os repositories;
- constraints de protocolo, opção repetida e voto por morador;
- duas tentativas concorrentes de voto resultam em exatamente um registro;
- arquivo válido é salvo fora de `static`; nomes com traversal não escapam do diretório;
- arquivo com extensão permitida/MIME inválido, vazio ou grande é rejeitado.

### Web/Controller

- GET/POST feliz de cada história com PRG;
- 401 sem identidade, 403 com papel errado, 404 inexistente, 400 inválido e 409 duplicidade/encerramento;
- CSRF ausente/inválido é rejeitado;
- listagem vazia contém a mensagem de AC 19.3;
- detalhe do morador não contém documento interno nem caminho físico;
- confirmação US20 contém protocolo;
- segundo voto não cria/atualiza registro;
- resultado antes do prazo não vaza contagem e após prazo fica visível aos dois papéis.

### Aceite manual/E2E do MVP

- jornada do síndico: cadastrar manutenção → anexar documento público → abrir votação;
- jornada do morador: visualizar manutenção/documento → enviar reporte/fotos → votar → visualizar resultado após avanço controlado do relógio;
- layout responsivo básico, labels associados, foco e mensagens compreensíveis.

## 13. Critérios de aceite

### Sprint / US17

- [ ] AC 17.1: cadastro exige, no mínimo, descrição do serviço e data prevista.
- [ ] AC 17.2: data prevista anterior à data corrente é rejeitada.
- [ ] AC 17.3: cadastro válido nasce com status `AGENDADA`.
- [ ] Síndico/administrador cadastra uma manutenção válida no cronograma e ela é persistida.
- [ ] Morador não consegue acessar/executar o cadastro.
- [ ] Dados obrigatórios/intervalo inválido produzem erros claros sem registro parcial.

### US18

- [ ] AC 18.1: somente PDF, JPG/JPEG ou PNG com até 10 MiB é aceito.
- [ ] AC 18.2: documento é obrigatoriamente classificado como `ORCAMENTO` ou `NOTA_FISCAL`.
- [ ] AC 18.3: documento permanece vinculado à manutenção e pode ser consultado/baixado apenas por usuário autorizado.
- [ ] Arquivo inválido ou acima do limite é rejeitado sem registro ou resíduo.
- [ ] Morador acessa documento público, mas não enumera nem baixa documento interno.

### US19

- [ ] AC 19.1: lista apresenta ativas/agendadas com status e prazo.
- [ ] AC 19.2: detalhe apresenta título, descrição, status, prazo e documentos públicos.
- [ ] AC 19.3: ausência de registros mostra mensagem explícita.
- [ ] Nenhuma regra de atualização automática de atraso é introduzida nesta sprint.

### US20

- [ ] AC 20.1: localização, descrição mínima e uma foto são exigidas no servidor.
- [ ] AC 20.2: formatos, MIME, quantidade e tamanho são validados.
- [ ] AC 20.3: envio válido gera protocolo único e o mostra ao morador.
- [ ] Falha parcial não deixa chamado sem fotos nem arquivos órfãos.

### US21

- [ ] AC 21.1: votação requer duas opções distintas e encerramento futuro.
- [ ] AC 21.2: morador registra no máximo um voto, inclusive sob concorrência.
- [ ] AC 21.3: encerrada não aceita voto e mostra resultado consolidado aos dois papéis.
- [ ] Opção de outra votação nunca pode receber o voto.

### Qualidade transversal

- [x] Controllers não executam SQL nem manipulam caminho físico diretamente.
- [x] Casos de uso passam pela Facade `ControladorCondominio`.
- [ ] Segredos não permanecem no código ou histórico novo; credencial exposta é rotacionada.
- [x] Uploads não são públicos por URL direta e POSTs usam CSRF.
- [ ] Schema SQL manual e setup são documentados e reproduzíveis.
- [ ] Testes unitários, integração e web definidos na seção 12 passam.
- [ ] Funcionalidades do protótipo de agenda são removidas sem deixar rotas mortas.

## 14. Riscos

- **Identidade demonstrativa:** resolvida no Passo 6 pela seleção de `usuario_id` ativo em sessão; o papel continua vindo da tabela `usuario`. Não é autenticação real e permanece uma limitação consciente do MVP.
- **Credencial exposta:** a senha MySQL atual está versionada em `app.py`; movê-la para ambiente não invalida a credencial. Ela deve ser rotacionada fora do repositório.
- **Ambiente virtual versionado:** aumenta ruído/tamanho, pode esconder dependências reais e contém binários específicos da máquina.
- **MySQL desconhecido:** versão/DDL e existência de tabelas de usuários não foram informadas; constraints/checks precisam ser confirmados.
- **Consistência banco–filesystem:** não há transação distribuída; é necessário compensar arquivos em falhas e monitorar órfãos.
- **Concorrência de voto:** checagem somente em Python teria corrida; a constraint única é obrigatória.
- **MIME:** confiar apenas na extensão é inseguro; biblioteca de inspeção deve ser compatível com o ambiente alvo.
- **Datas/timezone:** valores ingênuos podem encerrar votação no instante errado; conversão explícita é obrigatória.
- **Escopo de status:** US19 excluiu atualização/atraso, mas a lista menciona `ATRASADA`; o MVP apenas exibe esse valor se ele já existir.
- **Validação duplicada de arquivos:** constraints de metadados no MySQL não substituem inspeção MIME/bytes no Passo 4.

## 15. Decisões arquiteturais

- Usar Flask server-side e MySQL existentes para minimizar tecnologia nova no MVP.
- Usar application factory e Blueprints para realizar MVC sem transformar a Facade em roteador HTTP.
- Manter `ControladorCondominio` como Facade única e repositories/serviços atrás dela; evita SQL nas rotas sem criar uma “God Class” de infraestrutura.
- Adicionar `OpcaoVotacao` e `Voto`, pois uma relação direta Votacao–Manutencao não representa escolha, autor e unicidade.
- Adicionar `FotoChamado` 1:N, pois o critério exige ao menos uma foto e a modelagem deve suportar múltiplas.
- Remover `Chamado` de US18 e `Votacao` de US19 no mapa de classes.
- Derivar estado da votação pelas datas; persistir um `statusVotacao` mutável criaria divergência sem job.
- Guardar uploads fora de `static` e servir por rota autorizada.
- Garantir voto único no domínio e no banco; banco é a defesa contra concorrência.
- Não incluir automação de status atrasado nem triagem de reporte, conforme notas das histórias.
- Não introduzir ORM nesta primeira versão; repositories sobre `mysql.connector` preservam a dependência existente e o schema será aplicado manualmente pelo phpMyAdmin.

## 16. Assunções

- A aplicação continuará em Flask, Python e MySQL.
- Existe ou será disponibilizado um contrato de sessão com `usuario_id` e `papel` (`MORADOR`/`SINDICO`); autenticação completa não pertence a T8.
- Manutenções elegíveis para votação são registros existentes do mesmo condomínio.
- O MVP atende inicialmente um único condomínio. Para multi-condomínio, todas as tabelas e consultas precisarão de `condominio_id` e isolamento obrigatório.
- Documento “público” significa visível a usuários autenticados do condomínio, não internet pública.
- Resultado da votação fica oculto enquanto vigente para não influenciar votos; após encerrar, inclui contagem por opção. Percentual pode ser calculado na View.
- O voto não pode ser trocado após registrado.
- `Chamado.status` nasce `ABERTO`, mas triagem/alteração não será implementada.
- O storage local é suficiente para o MVP e o deploy terá volume persistente com backup.
- Limites sugeridos na seção 5 ainda devem ser aprovados.

## 17. Questões em aberto

1. **Q1 — Identidade/autorização (bloqueante):** haverá integração com login já desenvolvido em outro módulo? Qual tabela/contrato fornece `usuario_id`, papel e vínculo com o condomínio? Se não houver, o escopo precisa incluir autenticação mínima.
R: Não tem outro modulo de login para integração, o mvp será demonstrativo, então não necessita de autenticação, usuarios podem ser simulados ou pre definidos por uma tabela extra simples, quando for criar o banco de dados adicionar uma tabela com nomes ficticios de de usuarios

2. **Q2 — Prazo:** `prazoEstimado` é uma data final, uma duração textual ou ambos? Recomenda-se `prazo_estimado` como `DATETIME/DATE` final para ordenar e validar.
R: é uma data final 
3. **Q3 — Multi-condomínio:** o sistema será demonstrado com um condomínio único ou o MVP já deve isolar dados por `condominio_id`?
R: sera construido para condominio unico.

4. **Q4 — US17 (parcialmente respondida):** ACs oficiais recebidos; limites máximos de texto e catálogo de tipos de manutenção continuam não definidos.

5. **Q5 — US18 (respondida quanto a formato/tamanho/tipo):** PDF/JPG/PNG, 10 MiB, Orçamento/Nota Fiscal. Quantidade de documentos e visibilidade padrão continuam não definidas.
6. **Q6 — Fotos (respondida):** JPEG/PNG/WebP, até 10 MiB cada e máximo de cinco.
7. **Q7 — Votação:** resultados devem ficar ocultos durante a vigência? Empate exige apenas exibição ou alguma regra de desempate?
8. **Q8 — Elegibilidade (respondida):** qualquer manutenção existente pode ser opção; chamados não são opções de votação.
9. **Q9 — Protocolo:** há formato institucional obrigatório e o morador poderá consultar o reporte depois, ou somente receber confirmação?
10. **Q10 — Deploy:** qual versão de MySQL e onde ficará o volume persistente de uploads?

Q1 e Q2 já foram refletidas nos contratos e no schema manual. As demais podem usar as assunções registradas se o Product Owner aprovar explicitamente o plano como está.

## 18. Ordem recomendada de execução

1. Passo 1 concluído (fundação/configuração).
2. Passo 2 concluído e ajustado aos ACs oficiais de US17/US18.
3. Passo 3 concluído (schema manual, repositories e unidade de trabalho).
4. Passo 4 concluído (storage privado, detector e políticas de upload).
5. Passo 5 concluído (Facade, DTOs e casos de uso isolados).
6. Passo 6 concluído (Controllers/rotas, identidade demonstrativa e composição HTTP).
7. Executar Passos 7 e 8 (Views completas por perfil sobre os contratos já funcionais).
8. Executar Passo 9 (integração, segurança, documentação e aceite).

Não avançar para implementação até aprovação explícita deste plano. Alterações futuras de escopo devem atualizar este arquivo para que ele permaneça como contrato técnico da sprint.
