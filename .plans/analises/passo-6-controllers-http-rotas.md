# Análise de Implementação: Passo 6 — Controllers HTTP e contratos de rotas

### 1. Objetivo

Implementar a camada HTTP Flask do módulo condominial, conectando os contratos de rota do plano à Facade `ControladorCondominio` sem introduzir SQL, regras de negócio ou manipulação de caminhos físicos nos Controllers.

O resultado deve disponibilizar identidade demonstrativa, rotas GET/POST para US17–US21, PRG após mutações, downloads autorizados, parsing seguro de formulários/uploads e mapeamento consistente de erros. O passo deve deixar contextos estáveis para que os templates definitivos dos Passos 7 e 8 possam ser construídos sem alterar os casos de uso ou repositories.

### 2. Contexto atual

Os Passos 1–5 estão implementados. A factory Flask registra apenas o Blueprint provisório `principal`; `apresentacao/erros.py` trata somente 404, 413 e 500; não há identidade na sessão nem composição da Facade. A Facade já oferece todos os casos de uso e recebe `Ator(id_usuario)`, mas abre uma `UnidadeTrabalhoMySQL` por operação e depende dos storages registrados na factory.

O banco possui usuários fictícios IDs 1–4 (`MORADOR`), 5 (`SINDICO`) e 6 (`ADMINISTRADOR`). O papel não deve ser guardado ou aceito como autoridade na sessão: a Facade consulta `usuario` em cada operação.

Divergências confirmadas durante a inspeção:

- `foto_chamado.chk_foto_tamanho` ainda limita 5 MiB, enquanto a decisão atual exige até 10 MiB;
- `MAX_CONTENT_LENGTH=25 MiB` não comporta cinco fotos de 10 MiB mais o multipart;
- não existe consulta HTTP específica para a confirmação por protocolo e autor. Como o DTO `ChamadoCriado` já contém ID/protocolo, a confirmação demonstrativa pode usar dados mínimos assinados na sessão após o POST, sem expor chamados de terceiros e sem ampliar o repository neste passo;
- os templates finais ainda não existem por decisão do plano. Controllers devem definir nomes e contextos de templates estáveis; os testes de rota podem substituir a renderização, deixando a criação visual para os Passos 7 e 8.

### 3. Solução proposta

Criar três Blueprints (`manutencoes`, `reportes`, `votacoes`) e um módulo de identidade demonstrativa. A factory compõe uma única instância de `ControladorCondominio` por aplicação usando uma fábrica de `UnidadeTrabalhoMySQL` que reutiliza a conexão lazy da requisição, e a registra em `app.extensions["controlador_condominio"]`.

Identidade demonstrativa:

- `POST /identidade` recebe somente `usuario_id`, valida inteiro positivo e armazena o ID na sessão;
- `POST /identidade/sair` remove o ID;
- `obter_ator_atual()` converte a sessão em `Ator`; ausência gera erro HTTP 401 controlado;
- papel e estado ativo continuam validados exclusivamente pela Facade/repository.

Controllers:

- convertem strings HTML para `date`, `datetime`, `int`, `TipoDocumento` e booleano;
- convertem `FileStorage` em `ArquivoEntrada` sem ler o arquivo inteiro;
- chamam apenas métodos públicos da Facade;
- em sucesso POST usam `flash()` e `redirect()` (PRG);
- GETs renderizam os templates futuros com DTOs da Facade;
- download usa `send_file()` sobre o stream retornado pela Facade e agenda fechamento do stream com `response.call_on_close()`;
- erros previsíveis são propagados para handlers centralizados.

O mapeamento HTTP será: entrada malformada/`ValidacaoErro` → 400; identidade ausente → 401; `PermissaoErro` → 403; `NaoEncontradoErro` → 404; `ConflitoErro`/`VotacaoEncerradaErro` → 409; limite global → 413; falha inesperada → 500 com log e mensagem genérica.

### 4. Funções e componentes envolvidos

#### `obter_controlador()`

- **Localização proposta:** `condominio/apresentacao/dependencias.py`.
- **Responsabilidade:** recuperar da factory a Facade já configurada.
- **Entrada:** contexto Flask atual.
- **Saída:** `ControladorCondominio`.
- **Regra:** Controllers não instanciam repositories nem conexão.

#### `obter_ator_atual()` e rotas de identidade

- **Localização proposta:** `condominio/apresentacao/identidade.py`.
- **Entrada:** `session["usuario_id"]` ou formulário `usuario_id`.
- **Processamento:** valida formato positivo e cria `Ator`; seleção grava apenas o ID.
- **Saída:** ator demonstrativo ou redirect após selecionar/sair.
- **Integração:** a Facade consulta papel/atividade na tabela `usuario`.

#### Parsers HTTP

- **Localização proposta:** `condominio/apresentacao/parsers.py`.
- **Responsabilidade:** normalizar campo obrigatório, inteiro, data ISO, datetime local no timezone configurado, checkbox e uploads.
- **Regras:** datetime HTML sem offset é interpretado em `APP_TIMEZONE`; upload vazio é rejeitado; nenhum parser aplica regra de domínio já existente.

#### `manutencoes_bp`

- `GET /manutencoes`: chama `listar_manutencoes_em_curso()` e fornece `manutencoes` ao template.
- `GET /manutencoes/<int:id>`: chama `detalhar_manutencao()` e fornece `manutencao`.
- `GET /sindico/manutencoes/nova`: exige identidade e fornece contexto do formulário; a autorização efetiva do POST permanece na Facade.
- `POST /sindico/manutencoes`: cria `CadastroManutencaoEntrada`, chama cadastro e redireciona ao detalhe.
- `POST /sindico/manutencoes/<int:id>/documentos`: cria `AnexoDocumentoEntrada`, chama anexo e redireciona ao detalhe.
- `GET /documentos/<int:id>/download`: chama download autorizado e serve stream sem expor caminho.

#### `reportes_bp`

- `GET /reportes/novo`: exige ator e renderiza formulário.
- `POST /reportes`: converte `fotos[]`, chama `abrir_chamado_mudanca()` e guarda confirmação mínima (`protocolo`, `id_morador`) na sessão.
- `GET /reportes/<protocolo>/confirmacao`: mostra somente a confirmação criada pelo mesmo ator/sessão; protocolo arbitrário retorna 404.

#### `votacoes_bp`

- `GET /votacoes`: chama `listar_votacoes()`.
- `GET /votacoes/<int:id>`: chama `detalhar_votacao()`; o DTO já oculta resultado vigente.
- `GET /sindico/votacoes/nova`: lista manutenções existentes elegíveis por meio do caso de uso disponível (`listar_manutencoes_em_curso`). A decisão aceita qualquer manutenção existente, portanto a Facade deve ganhar uma consulta de seleção que não filtre status, apoiada por `RepositorioManutencaoMySQL.listar()`; reutilizar a lista em curso excluiria registros válidos.
- `POST /sindico/votacoes`: converte IDs e fim local, chama criação e redireciona ao detalhe.
- `POST /votacoes/<int:id>/votos`: converte opção, chama registro e redireciona ao detalhe.

#### Factory e Unidade de Trabalho

- **Localização:** `condominio/__init__.py` e `infra/banco/unidade_trabalho.py`.
- **Processamento:** registrar storages, criar Facade com `UnidadeTrabalhoMySQL(obter_conexao)`, timezone e limite de fotos configurados; registrar Blueprints e handlers.
- **Saída:** aplicação pronta para receber templates.

### 5. Arquivos envolvidos

| Operação | Caminho | Situação atual | Responsabilidade | Etapa |
|---|---|---|---|---|
| CRIAR | `Manutencoes/condominio/apresentacao/dependencias.py` | inexistente | acesso à Facade composta | 1 |
| CRIAR | `Manutencoes/condominio/apresentacao/identidade.py` | inexistente | ator demonstrativo e sessão | 2 |
| CRIAR | `Manutencoes/condominio/apresentacao/parsers.py` | inexistente | conversão HTTP→DTO | 3 |
| CRIAR | `Manutencoes/condominio/apresentacao/controllers/manutencoes.py` | inexistente | rotas US17–US19/download | 4 |
| CRIAR | `Manutencoes/condominio/apresentacao/controllers/reportes.py` | inexistente | rotas US20/confirmação | 5 |
| CRIAR | `Manutencoes/condominio/apresentacao/controllers/votacoes.py` | inexistente | rotas US21 | 6 |
| MODIFICAR | `Manutencoes/condominio/apresentacao/erros.py` | handlers iniciais | mapear erros da aplicação/CSRF | 7 |
| MODIFICAR | `Manutencoes/condominio/__init__.py` | factory dos Passos 1/4 | compor Facade e registrar Blueprints | 8 |
| MODIFICAR | `Manutencoes/condominio/aplicacao/controlador_condominio.py` | Facade concluída | listar todas as manutenções para opções | 6 |
| MODIFICAR | `Manutencoes/condominio/infra/banco/repositorios.py` | repository concluído | consulta parametrizada de todas as manutenções | 6 |
| MODIFICAR | `Manutencoes/condominio/config.py`, `.env.example`, `sql/schema.sql` | limites divergentes | alinhar fotos individuais e requisição total | 8 |
| CRIAR | `Manutencoes/tests/apresentacao/` | inexistente | testes client Flask dos contratos | 9 |
| REUTILIZAR | `Manutencoes/condominio/aplicacao/dtos.py` | concluído | contratos de entrada/saída | 3–6 |
| REUTILIZAR | `Manutencoes/condominio/infra/banco/unidade_trabalho.py` | concluído | transações reais por requisição | 8 |

### 6. diagrama de implementação

```mermaid
flowchart LR
    B[Browser / futuro template] --> BP[Blueprint Flask]
    BP --> I[Identidade demonstrativa\nsession usuario_id]
    BP --> P[Parsers HTTP]
    BP --> F[ControladorCondominio]
    F --> U[UnidadeTrabalhoMySQL]
    U --> R[Repositories MySQL]
    F --> S[Storage privado]
    F --> D[DTO imutável]
    D --> BP
    BP --> T[Template Passos 7/8 ou redirect/download]
    E[Handlers de erro] -. Validacao/Permissao/Conflito .-> BP
```

### 7. Passo a passo de implementação

1. Criar acesso central à Facade e identidade demonstrativa por sessão, sem armazenar papel.
2. Criar parsers puros e pequenos para datas, inteiros, checkboxes e `FileStorage`.
3. Completar a consulta de todas as manutenções no repository/Facade para respeitar a elegibilidade respondida da votação.
4. Implementar Blueprint de manutenções e download, usando PRG em cadastro/anexo.
5. Implementar Blueprint de reportes e confirmação vinculada ao ator/sessão.
6. Implementar Blueprint de votações e parsing de `datetime-local` no timezone do condomínio.
7. Ampliar handlers de erro, incluindo CSRF, sem vazar exceções internas.
8. Compor Facade/UoW/timezone na factory, registrar Blueprints e alinhar limites de upload/schema.
9. Criar testes HTTP com Facade fake/injetada cobrindo rotas, payloads, redirects, autorização, status e downloads.
10. Executar suíte acumulada, compilação e inspeção de imports para garantir ausência de SQL nos Controllers.

### 8. Regras e cuidados

- Nunca aceitar papel do formulário, query string ou sessão como autoridade.
- Não realizar SQL, commit, rollback ou resolução de caminho nos Controllers.
- `FileStorage.stream` deve ser passado ao storage; não carregar arquivos inteiros em memória.
- POST bem-sucedido sempre redireciona; erros previsíveis preservam código HTTP correto.
- `data_fim` de `datetime-local` usa `APP_TIMEZONE`; a Facade/repository convertem para UTC.
- A rota de confirmação não pode permitir enumeração de chamados por protocolo.
- `send_file` recebe somente o stream autorizado e metadados públicos do DTO.
- Os contextos de template devem usar nomes estáveis (`manutencoes`, `manutencao`, `votacoes`, `votacao`, `protocolo`) para os Passos 7/8.
- CSRF permanece habilitado fora da configuração de testes.
- Qualquer manutenção existente é elegível para votação, inclusive concluída/cancelada.

### 9. Validação da solução

- Todas as rotas da seção 10 existem com métodos corretos.
- Sem sessão: rota protegida responde 401; ID inexistente/inativo/papel errado preserva 404/403 da Facade.
- Cadastro, anexo, reporte, criação de votação e voto usam PRG e DTOs corretos.
- Upload multipart preserva nome e stream e não expõe caminho.
- Download público/autorizado devolve conteúdo, MIME e nome; interno para morador retorna 403.
- Resultado vigente não aparece no contexto; encerrado aparece.
- Confirmação de reporte só funciona para o mesmo ator e protocolo recém-criado.
- Erros controlados resultam em 400/403/404/409; falhas inesperadas resultam em resposta genérica 500.
- Controllers não importam repositories, conexão MySQL ou storage concreto.
- Suíte acumulada permanece verde; testes HTTP não exigem MySQL real.

Critério de conclusão: Controllers e contratos estão completos e integrados à factory/Facade/UoW; os únicos artefatos pendentes para os fluxos visuais são os templates definitivos dos Passos 7 e 8.

### 10. Referências e pendências

Referência principal: `.plans/2026-11-30-mvp-gestao-manutencoes-condominio.md`, seções 7 (Passo 6), 10 (rotas), 11 (regras) e 12 (testes web).

Pendências não bloqueantes:

- Os templates finais serão criados nos Passos 7 e 8; os testes do Passo 6 devem isolar renderização ou usar stubs mínimos, sem antecipar o design visual.
- A confirmação de reporte não terá consulta histórica neste MVP; a sessão demonstrativa guarda apenas a última confirmação por ator.
- Testes reais contra MySQL continuam no Passo 9; neste passo a composição e as assinaturas reais são verificadas sem abrir banco na inicialização.
