# Análise de Implementação: Passo 5 — Facade `ControladorCondominio`

### 1. Objetivo

Implementar a camada de aplicação do módulo por meio da Facade `ControladorCondominio`, centralizando os casos de uso das US17–US21 sem acoplar Controllers HTTP a entidades, SQL, transações ou caminhos de arquivo.

A Facade deve:

- validar o usuário demonstrativo e seu papel usando a tabela `usuario`;
- criar e consultar os agregados do domínio;
- coordenar repositories pela `UnidadeTrabalhoMySQL`;
- salvar uploads e compensá-los quando a persistência falhar;
- aplicar relógio e timezone injetáveis;
- devolver DTOs imutáveis adequados à futura camada MVC;
- preservar `ValidacaoErro`, `PermissaoErro`, `NaoEncontradoErro`, `ConflitoErro` e `VotacaoEncerradaErro` para o mapeamento HTTP do Passo 6.

Este passo não cria rotas, formulários ou templates e não usa `request`, `session`, `flash`, `render_template` ou `send_file`.

### 2. Contexto atual

Os Passos 1–4 já fornecem:

- entidades e regras em `condominio/dominio/entidades/`;
- erros controlados em `condominio/dominio/excecoes.py`;
- repositories MySQL parametrizados em `infra/banco/repositorios.py`;
- `UnidadeTrabalhoMySQL`, com commit explícito e rollback automático;
- `ArmazenamentoLocal` e o Protocol `ArmazenamentoArquivo`;
- duas instâncias privadas em `app.extensions["armazenamentos"]`;
- usuários fictícios com papéis `MORADOR`, `SINDICO` e `ADMINISTRADOR`.

A pasta `Manutencoes/condominio/aplicacao/` contém somente `__init__.py`; portanto, a Facade e seus DTOs ainda não existem.

Lacunas que precisam ser resolvidas no Passo 5:

1. `Armazenamentos` expõe os storages, mas não as respectivas `PoliticaUpload`, exigidas por `Documento.criar_metadados()` e `FotoChamado.criar_metadados()`.
2. `RepositorioManutencaoMySQL` não possui busca em lote para validar opções de uma votação.
3. `RepositorioVotacaoMySQL` não possui listagem das votações.
4. `RepositorioChamadoMySQL` não converte colisão de protocolo em `ConflitoErro`.
5. A Unidade de Trabalho expõe repositories concretos somente após entrar no contexto; os testes da Facade devem usar um double estrutural, sem Flask ou MySQL.

### 3. Solução proposta

#### Fronteira da Facade

Criar uma única classe `ControladorCondominio` com métodos públicos correspondentes aos casos de uso do plano. Internamente ela terá auxiliares privados para autorização, relógio, filtragem de documentos e compensação de arquivos.

Dependências injetadas no construtor:

```python
class ControladorCondominio:
    def __init__(
        self,
        fabrica_unidade_trabalho: Callable[[], UnidadeTrabalho],
        armazenamentos: Armazenamentos,
        *,
        relogio: Callable[[], datetime] = agora_utc,
        timezone_condominio: ZoneInfo = ZoneInfo("America/Sao_Paulo"),
        maximo_fotos: int = 5,
    ) -> None: ...
```

O construtor não abre conexão nem arquivo. Cada método abre sua própria Unidade de Trabalho, garantindo uma fronteira transacional por caso de uso.

#### Identidade demonstrativa

Como não existe autenticação, o ator deve carregar somente o ID selecionado pelo fluxo demonstrativo. O papel não deve vir do formulário, query string ou cookie, pois isso permitiria elevar permissões.

```python
@dataclass(frozen=True, slots=True)
class Ator:
    id_usuario: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.id_usuario, int)
            or isinstance(self.id_usuario, bool)
            or self.id_usuario <= 0
        ):
            raise ValidacaoErro("Usuário demonstrativo inválido.")
```

A Facade consulta `uow.usuarios.buscar_por_id(ator.id_usuario)`, rejeita usuário inativo e compara o `papel` persistido. A seleção de qualquer ID fictício continua sendo uma limitação consciente do MVP sem login, mas o cliente não consegue declarar diretamente o papel.

Papéis por operação:

| Operação | Papéis permitidos |
|---|---|
| Cadastrar manutenção, anexar documento, criar votação | `SINDICO`, `ADMINISTRADOR` |
| Abrir chamado e votar | `MORADOR` |
| Listar/detalhar manutenções e votações | todos os usuários ativos |
| Baixar documento interno | `SINDICO`, `ADMINISTRADOR` |
| Baixar documento público | todos os usuários ativos |
| Consultar resultado encerrado | todos os usuários ativos |

#### DTOs de entrada e saída

As entradas devem ser dataclasses, evitando dicionários sem contrato:

```python
@dataclass(frozen=True, slots=True)
class CadastroManutencaoEntrada:
    titulo: str
    tipo: str
    data_prevista: date
    descricao: str
    prazo_estimado: date


@dataclass(frozen=True, slots=True)
class AnexoDocumentoEntrada:
    tipo_documento: TipoDocumento
    arquivo: ArquivoEntrada
    publico: bool


@dataclass(frozen=True, slots=True)
class ChamadoMudancaEntrada:
    localizacao: str
    descricao: str
    fotos: tuple[ArquivoEntrada, ...]


@dataclass(frozen=True, slots=True)
class VotacaoPrioridadeEntrada:
    ids_manutencao: tuple[int, ...]
    data_fim: datetime
```

Saídas recomendadas:

- `ManutencaoResumo`: ID, título, status, data prevista e prazo;
- `ManutencaoDetalhe`: dados completos e tupla de `DocumentoResumo` já filtrada;
- `DocumentoDownload`: nome original, MIME, tamanho e `BinaryIO`;
- `ChamadoCriado`: ID e protocolo;
- `VotacaoResumo`: ID, início, fim e status derivado;
- `VotacaoDetalhe`: opções, status e `resultado: Mapping[int, int] | None`;
- entidades recém-criadas podem ser convertidas para os DTOs antes do retorno.

Os DTOs não devem conter `nome_armazenado`, caminhos físicos, conexão ou repository.

#### Relógio e timezone

O relógio deve devolver `datetime` timezone-aware. A Facade captura o instante uma única vez por operação:

```python
def _agora(self) -> datetime:
    instante = self._relogio()
    if instante.tzinfo is None or instante.utcoffset() is None:
        raise RuntimeError("O relógio da aplicação deve possuir timezone.")
    return instante
```

Para AC 17.2, `hoje` deve ser calculado no timezone do condomínio:

```python
hoje = agora.astimezone(self._timezone_condominio).date()
```

Para votação e persistência, o mesmo instante consciente é usado; o repository já converte para UTC ingênuo no MySQL.

#### Transação e compensação

Banco e filesystem não compartilham transação. Para upload:

1. autorizar e validar o recurso pai antes de salvar;
2. salvar arquivo(s);
3. criar entidades com os metadados detectados;
4. persistir e chamar `uow.commit()`;
5. se qualquer etapa após o salvamento falhar, remover todos os arquivos salvos;
6. a falha de compensação deve ser registrada sem substituir a exceção original.

Código auxiliar proposto:

```python
def _compensar(
    self,
    armazenamento: ArmazenamentoArquivo,
    nomes: Iterable[str],
) -> None:
    for nome in reversed(tuple(nomes)):
        try:
            armazenamento.remover(nome)
        except Exception:
            self._logger.exception(
                "Falha ao compensar arquivo privado %s", nome
            )
```

### 4. Funções e componentes envolvidos

#### `_obter_usuario_autorizado()`

- **Localização proposta:** `aplicacao/controlador_condominio.py`.
- **Entrada:** Unidade de Trabalho, `Ator` e conjunto de papéis permitidos ou `None`.
- **Processamento:** busca o usuário pelo ID, verifica `ativo` e papel persistido.
- **Saída:** `UsuarioRegistro`.
- **Erros:** `NaoEncontradoErro` para ID inexistente; `PermissaoErro` para inativo/papel incompatível.
- **Regra:** nunca confiar em papel vindo da apresentação.

Código proposto:

```python
def _obter_usuario_autorizado(self, uow, ator, papeis=None):
    usuario = uow.usuarios.buscar_por_id(ator.id_usuario)
    if not usuario.ativo:
        raise PermissaoErro("O usuário está inativo.")
    if papeis is not None and usuario.papel not in papeis:
        raise PermissaoErro("O usuário não pode executar esta operação.")
    return usuario
```

#### `cadastrar_manutencao()` — US17

- **Entrada:** `CadastroManutencaoEntrada`, `Ator`.
- **Processamento:** captura agora, autoriza síndico/administrador, chama `Manutencao.criar(..., hoje=...)`, adiciona e confirma.
- **Saída:** `ManutencaoDetalhe` ou entidade persistida, conforme conversor definido.
- **Regras:** descrição/data obrigatórias; data não passada no condomínio; status inicial `AGENDADA`; prazo não anterior.

Código proposto:

```python
def cadastrar_manutencao(self, entrada, ator):
    agora = self._agora()
    with self._fabrica_uow() as uow:
        usuario = self._obter_usuario_autorizado(
            uow, ator, {"SINDICO", "ADMINISTRADOR"}
        )
        manutencao = Manutencao.criar(
            titulo=entrada.titulo,
            tipo=entrada.tipo,
            data_prevista=entrada.data_prevista,
            descricao=entrada.descricao,
            prazo_estimado=entrada.prazo_estimado,
            criado_por=usuario.id_usuario,
            hoje=agora.astimezone(self._timezone).date(),
        )
        uow.manutencoes.adicionar(manutencao)
        uow.commit()
        return manutencao
```

#### `anexar_documento()` — US18

- **Entrada:** ID da manutenção, `AnexoDocumentoEntrada`, `Ator`.
- **Processamento:** autoriza; garante manutenção existente; salva; cria `Documento` usando a política oficial; vincula no agregado; persiste; commit.
- **Saída:** `DocumentoResumo`.
- **Compensação:** remove o arquivo se criação da entidade, INSERT ou commit falhar.
- **Regras:** PDF/JPG/JPEG/PNG, até 10 MiB, tipo `ORCAMENTO`/`NOTA_FISCAL` e vínculo obrigatório.

Trecho central proposto:

```python
salvo = self._armazenamentos.documentos.salvar(entrada.arquivo)
try:
    documento = Documento.criar_metadados(
        id_manutencao=manutencao.id_manutencao,
        tipo_documento=entrada.tipo_documento,
        nome_original=salvo.nome_original,
        nome_armazenado=salvo.nome_armazenado,
        mime_type=salvo.mime_type,
        extensao=salvo.extensao,
        tamanho_bytes=salvo.tamanho_bytes,
        publico=entrada.publico,
        criado_em=agora,
        politica=self._armazenamentos.politica_documentos,
    )
    manutencao.adicionar_documento(documento)
    uow.manutencoes.adicionar_documento(documento)
    uow.commit()
except Exception:
    self._compensar(
        self._armazenamentos.documentos, [salvo.nome_armazenado]
    )
    raise
```

#### `listar_manutencoes_em_curso()` — US19 AC 19.1/19.3

- **Entrada:** `Ator`.
- **Processamento:** valida usuário ativo e chama `listar_em_acompanhamento()`.
- **Saída:** tupla de `ManutencaoResumo`, possivelmente vazia.
- **Regra:** nenhuma exceção para lista vazia; a View do Passo 8 exibirá AC 19.3.

#### `detalhar_manutencao()` — US19 AC 19.2

- **Entrada:** ID e `Ator`.
- **Processamento:** busca manutenção com documentos; morador recebe apenas `documento.publico`; síndico/administrador recebe todos.
- **Saída:** `ManutencaoDetalhe`.
- **Regra:** filtrar no servidor e não mutar a coleção do agregado.

#### `baixar_documento()` — US18 AC 18.3/US19

- **Entrada:** ID do documento e `Ator`.
- **Processamento:** busca metadados; autoriza internos somente para síndico/administrador; abre pelo `nome_armazenado` persistido.
- **Saída:** `DocumentoDownload` com stream e metadados públicos.
- **Regra:** a Facade não recebe nome físico nem caminho do Controller.

```python
@dataclass(frozen=True, slots=True)
class DocumentoDownload:
    nome_original: str
    mime_type: str
    tamanho_bytes: int
    conteudo: BinaryIO
```

O Controller será responsável por fechar o stream conforme o mecanismo do Flask.

#### `abrir_chamado_mudanca()` — US20

- **Entrada:** localização, descrição, 1–5 `ArquivoEntrada`, `Ator`.
- **Processamento:** autoriza morador; valida quantidade antes de I/O; salva todas as fotos; cria `FotoChamado`; cria `Chamado`; persiste chamado/fotos na mesma transação.
- **Saída:** `ChamadoCriado` com protocolo.
- **Compensação:** qualquer falha remove todas as fotos já salvas.
- **Regra:** o protocolo é gerado pelo domínio; a unicidade é reforçada no banco.

Pseudocódigo proposto:

```python
if not 1 <= len(entrada.fotos) <= self._maximo_fotos:
    raise ValidacaoErro("Informe entre uma e cinco fotos.")

salvos = []
try:
    for arquivo in entrada.fotos:
        salvo = self._armazenamentos.fotos.salvar(arquivo)
        salvos.append(salvo)
    fotos = tuple(
        FotoChamado.criar_metadados(
            id_chamado=None,
            nome_original=item.nome_original,
            nome_armazenado=item.nome_armazenado,
            mime_type=item.mime_type,
            extensao=item.extensao,
            tamanho_bytes=item.tamanho_bytes,
            criado_em=agora,
            politica=self._armazenamentos.politica_fotos,
        )
        for item in salvos
    )
    chamado = Chamado.abrir(
        id_morador=usuario.id_usuario,
        localizacao=entrada.localizacao,
        descricao=entrada.descricao,
        fotos=fotos,
        criado_em=agora,
        maximo_fotos=self._maximo_fotos,
    )
    uow.chamados.adicionar(chamado)
    uow.commit()
except Exception:
    self._compensar(
        self._armazenamentos.fotos,
        (item.nome_armazenado for item in salvos),
    )
    raise
```

O repository deve converter apenas a duplicidade de `protocolo` em `ConflitoErro`. Uma estratégia de três tentativas com nova UoW/protocolo pode ser adicionada, mas não deve repetir o salvamento das fotos. Outras violações de integridade não podem ser mascaradas como colisão de protocolo.

#### `levantar_votacao_prioridade()` — US21 AC 21.1

- **Entrada:** IDs de manutenção e data final, `Ator`.
- **Processamento:** autoriza síndico/administrador; normaliza para tupla; exige IDs distintos; busca todos em uma consulta; rejeita ausentes; cria `OpcaoVotacao`; usa `agora` como início; cria/persiste votação e opções atomicamente.
- **Saída:** `VotacaoDetalhe` sem resultado.
- **Regra:** pelo menos duas manutenções existentes e fim futuro.

```python
manutencoes = uow.manutencoes.buscar_por_ids(ids)
encontrados = {item.id_manutencao for item in manutencoes}
ausentes = set(ids) - encontrados
if ausentes:
    raise NaoEncontradoErro("Uma ou mais manutenções não existem.")
opcoes = tuple(
    OpcaoVotacao(None, None, id_manutencao) for id_manutencao in ids
)
votacao = Votacao.criar(
    opcoes=opcoes,
    data_inicio=agora,
    data_fim=entrada.data_fim,
    criado_por=usuario.id_usuario,
    agora=agora,
)
```

#### `listar_votacoes()` e `detalhar_votacao()`

- **Entrada:** `Ator`; detalhe recebe ID.
- **Processamento:** valida usuário; repository reconstrói votações; Facade deriva `status(agora)` e só inclui resultado se encerrada.
- **Saída:** tupla de resumos ou detalhe.
- **Regra:** contagens não aparecem antes de `data_fim`.

O repository deve carregar listagem em no máximo três consultas (votações, opções e votos), agrupando em memória; não chamar `buscar_por_id()` dentro de um loop.

#### `registrar_voto()` — US21 AC 21.2/21.3

- **Entrada:** IDs da votação/opção e `Ator`.
- **Processamento:** autoriza morador; busca agregado completo; localiza a opção; chama `votacao.registrar_voto()`; persiste; commit.
- **Saída:** DTO de confirmação do voto.
- **Regras:** janela `data_inicio <= agora < data_fim`, opção da votação, um voto por morador; a constraint MySQL continua sendo a defesa contra concorrência.

#### `obter_resultado_votacao()` — US21 AC 21.3

- **Entrada:** ID e `Ator`.
- **Processamento:** valida usuário, busca votação completa e chama `computar_resultado(agora)`.
- **Saída:** mapping imutável ou DTO com opção/manutenção/quantidade.
- **Erro:** `ConflitoErro` enquanto não encerrada.

### 5. Arquivos envolvidos

| Operação | Caminho | Situação atual | Responsabilidade | Etapa |
|---|---|---|---|---|
| CRIAR | `Manutencoes/condominio/aplicacao/dtos.py` | Inexistente | Ator, entradas e saídas imutáveis | 1 |
| CRIAR | `Manutencoes/condominio/aplicacao/controlador_condominio.py` | Inexistente | Facade e casos de uso US17–US21 | 4–7 |
| MODIFICAR | `Manutencoes/condominio/aplicacao/__init__.py` | Marcador vazio | Exportar Facade e DTOs públicos | 7 |
| MODIFICAR | `Manutencoes/condominio/infra/armazenamento/__init__.py` | Compõe storages, mas não expõe políticas | Acrescentar políticas ao container `Armazenamentos` | 2 |
| MODIFICAR | `Manutencoes/condominio/infra/banco/repositorios.py` | CRUD básico implementado | Busca em lote, listagem de votações e tradução específica da colisão de protocolo | 3 |
| REUTILIZAR | `Manutencoes/condominio/infra/banco/unidade_trabalho.py` | Implementado | Fronteira transacional por caso de uso | 4–7 |
| REUTILIZAR | `Manutencoes/condominio/dominio/` | Implementado | Regras e erros; não duplicar na Facade | 4–7 |
| REUTILIZAR | `Manutencoes/condominio/infra/armazenamento/local.py` | Implementado | Salvar, abrir e compensar uploads | 5 |
| CRIAR | `Manutencoes/tests/aplicacao/__init__.py` | Inexistente | Pacote de testes da aplicação | 8 |
| CRIAR | `Manutencoes/tests/aplicacao/fakes.py` | Inexistente | UoW, repositories, storage e relógio em memória | 8 |
| CRIAR | `Manutencoes/tests/aplicacao/test_controlador_manutencoes.py` | Inexistente | US17–US19 | 8 |
| CRIAR | `Manutencoes/tests/aplicacao/test_controlador_chamados.py` | Inexistente | US20 e compensação | 8 |
| CRIAR | `Manutencoes/tests/aplicacao/test_controlador_votacoes.py` | Inexistente | US21, relógio e concorrência lógica | 8 |

Não modificar Controllers/templates neste passo. A composição definitiva da Facade na factory pode esperar o Passo 6, pois a identidade do request e os Blueprints ainda não existem; os testes devem instanciá-la diretamente.

### 6. Diagrama de implementação

```mermaid
classDiagram
    direction LR

    class ControladorCondominio {
        -Callable fabrica_uow
        -Armazenamentos armazenamentos
        -Callable relogio
        -ZoneInfo timezone
        +cadastrar_manutencao(entrada, ator)
        +anexar_documento(id, entrada, ator)
        +listar_manutencoes_em_curso(ator)
        +detalhar_manutencao(id, ator)
        +baixar_documento(id, ator)
        +abrir_chamado_mudanca(entrada, ator)
        +levantar_votacao_prioridade(entrada, ator)
        +listar_votacoes(ator)
        +detalhar_votacao(id, ator)
        +registrar_voto(votacao, opcao, ator)
        +obter_resultado_votacao(id, ator)
    }

    class Ator {
        +int id_usuario
    }

    class UnidadeTrabalho {
        +usuarios
        +manutencoes
        +chamados
        +votacoes
        +commit()
        +rollback()
    }

    class Armazenamentos {
        +documentos
        +fotos
        +politica_documentos
        +politica_fotos
    }

    class Manutencao
    class Documento
    class Chamado
    class Votacao
    class Voto

    ControladorCondominio --> Ator
    ControladorCondominio --> UnidadeTrabalho
    ControladorCondominio --> Armazenamentos
    ControladorCondominio ..> Manutencao
    ControladorCondominio ..> Documento
    ControladorCondominio ..> Chamado
    ControladorCondominio ..> Votacao
    ControladorCondominio ..> Voto
```

```mermaid
flowchart TD
    A[Controller HTTP futuro] --> B[ControladorCondominio]
    B --> C{Autorizar usuário persistido}
    C -->|negado| D[PermissaoErro]
    C -->|permitido| E[Entidade de domínio]
    E --> F[Repository via UoW]
    B --> G[Storage privado]
    G --> H{Commit do banco}
    H -->|sucesso| I[DTO de saída]
    H -->|falha| J[Rollback automático]
    J --> K[Remoção compensatória]
```

### 7. Passo a passo de implementação

#### Passo 1 — Criar contratos da aplicação

Criar `dtos.py` com `Ator`, DTOs de entrada/saída e validações estruturais mínimas. Regras de negócio continuam nas entidades; DTOs verificam apenas tipos/forma necessários para impedir entradas ambíguas.

#### Passo 2 — Disponibilizar políticas junto aos storages

Ampliar `Armazenamentos`:

```python
@dataclass(frozen=True, slots=True)
class Armazenamentos:
    documentos: ArmazenamentoArquivo
    fotos: ArmazenamentoArquivo
    politica_documentos: PoliticaUpload
    politica_fotos: PoliticaUpload
```

Atualizar `criar_armazenamentos()` e o teste da factory para confirmar os quatro campos.

#### Passo 3 — Completar repositories necessários

Adicionar:

```python
RepositorioManutencaoMySQL.buscar_por_ids(ids: Sequence[int]) -> list[Manutencao]
RepositorioVotacaoMySQL.listar() -> list[Votacao]
```

`buscar_por_ids()` deve montar apenas placeholders, nunca interpolar IDs. `listar()` deve buscar agregados sem N+1. Traduzir duplicidade de `uq_chamado_protocolo` de forma específica; se o driver não expuser o nome da constraint de modo estável, manter a causa e mensagem controlada sem transformar toda `IntegrityError` em colisão.

#### Passo 4 — Implementar autorização e relógio

Criar construtor, `_agora()`, `_obter_usuario_autorizado()` e conversores entidade→DTO. Testar primeiro esses auxiliares por meio dos métodos públicos.

#### Passo 5 — Implementar US17–US20

Implementar cadastro, listagem, detalhe, documento/download e chamado. Nos dois fluxos de upload, delimitar claramente o trecho entre `salvar()` e `commit()` e executar compensação em qualquer exceção.

#### Passo 6 — Implementar US21

Implementar criação/listagem/detalhe/voto/resultado. Usar o mesmo `agora` em toda a operação; não chamar o relógio duas vezes no limite de encerramento.

#### Passo 7 — Exportar a API da aplicação

Atualizar `aplicacao/__init__.py` para expor somente Facade e DTOs necessários aos Controllers. Não exportar helpers privados ou repositories.

#### Passo 8 — Implementar testes isolados da Facade

Criar fakes em memória que respeitem as assinaturas usadas. O fake de UoW deve registrar `commit`, `rollback` e permitir simular falha no INSERT/commit. O fake de storage deve registrar salvos/removidos. Nenhum teste da Facade deve depender de Flask, diretório real ou MySQL.

Comando posterior:

```bash
cd Manutencoes
bin/python -m unittest discover -s tests -v
```

### 8. Regras e cuidados

- A Facade não deve importar `flask`, `request`, `session`, `FileStorage`, `send_file` ou templates.
- Não confiar no papel recebido da apresentação; usar `usuario.papel` do repository.
- Um usuário inativo não executa nem consultas protegidas.
- Cada método abre no máximo uma fronteira transacional, exceto retry explícito de protocolo.
- Não chamar `commit()` antes de todas as escritas do caso de uso.
- Não capturar `ErroDominio` para convertê-lo em mensagem genérica; o Passo 6 fará o mapeamento.
- Não retornar `nome_armazenado` ou caminho em DTO de apresentação/download.
- Morador nunca recebe documento interno, inclusive por ID direto.
- Não mostrar resultado parcial de votação vigente.
- Capturar `agora` uma vez para evitar inconsistência nas fronteiras temporais.
- Validar a quantidade de fotos antes de iniciar I/O.
- Em falha parcial de foto/documento, remover arquivos na ordem inversa.
- Falha de compensação deve ser registrada para limpeza operacional, sem ocultar a falha original.
- O resultado de votação deve incluir opções com zero votos, comportamento já garantido pelo domínio.
- A proteção concorrente de voto continua no `UNIQUE(votacao_id, morador_id)`; o teste unitário não substitui integração MySQL.
- Os fakes não devem reimplementar regras de domínio, apenas persistir/retornar objetos.

### 9. Validação da solução

#### US17

- síndico e administrador cadastram; morador recebe `PermissaoErro`;
- data passada no timezone do condomínio é rejeitada;
- cadastro nasce `AGENDADA` e commit ocorre uma vez;
- falha antes do commit resulta em rollback pelo contexto.

#### US18/US19

- documento válido é salvo, vinculado e persistido;
- falha de entidade, repository ou commit remove o arquivo;
- tipo/formato/tamanho inválidos não deixam resíduo;
- morador vê/baixa apenas público;
- síndico/administrador vê documento interno;
- download por ID inexistente gera `NaoEncontradoErro`;
- listagem retorna somente estados de acompanhamento, na ordem do repository;
- lista vazia retorna tupla vazia.

#### US20

- somente morador abre chamado;
- 0 ou mais de 5 fotos falha antes do storage;
- falha na segunda foto remove a primeira;
- falha do banco remove todas;
- sucesso persiste chamado/fotos, confirma uma vez e retorna protocolo;
- colisão de protocolo é controlada sem duplicar arquivos.

#### US21

- somente síndico/administrador cria votação;
- menos de duas opções, repetição, ID ausente e fim não futuro falham;
- criação válida persiste votação/opções em uma transação;
- somente morador vota;
- voto antes da abertura/no encerramento é rejeitado;
- opção alheia e segundo voto são rejeitados;
- duplicidade concorrente do banco vira `ConflitoErro`;
- resultado vigente não é retornado;
- encerrada rejeita voto e retorna totais incluindo zero;
- listagem não executa N+1.

#### Transversal

- ator inexistente/inativo/papel incorreto;
- relógio ingênuo falha cedo;
- Facade não importa Flask;
- DTOs não expõem nome físico;
- suíte acumulada dos Passos 1–4 permanece verde.

Critério de conclusão: todos os métodos públicos do plano existem; testes isolados cobrem sucesso, permissão, validação, rollback e compensação; não há SQL/Flask na Facade; e todos os critérios das histórias são orquestráveis antes da criação das rotas.

### 10. Referências e pendências

Referência principal: `.plans/2026-11-30-mvp-gestao-manutencoes-condominio.md`, especialmente “Métodos propostos para a Facade”, fluxos das US17–US21 e Passo 5.

Decisões usadas:

- condomínio único;
- usuários fictícios persistidos, sem autenticação real;
- síndico/administrador gerenciam manutenção/documentos/votação;
- morador reporta e vota;
- documentos internos não são expostos ao morador;
- resultados ficam ocultos até o encerramento;
- timestamps persistidos em UTC e regra diária calculada em `America/Sao_Paulo`.

Pendências não bloqueantes:

1. O plano ainda não confirma definitivamente se qualquer manutenção pode entrar em votação ou somente `AGENDADA`. A análise aceita qualquer manutenção existente, conforme texto atual da US21.
Resposta 1: Pode ser Qualquer manuteção existente
2. Formatos/limites de fotos seguem os valores já implementados: JPEG/PNG/WebP, 5 MiB e máximo cinco.
Resposta 2: os formatos estão corretos mas garanta que seja no maximo 10 MiB
3. Sem autenticação, selecionar outro usuário fictício equivale a assumir sua identidade. Isso é aceitável apenas para demonstração e deve aparecer na documentação do MVP.
Resposta 3: o que deve ser implementado é a demonstração utilizando o usuario ficticio
4. A política de retry de colisão de protocolo precisa ser fechada na implementação. Recomendação: até três tentativas, reaproveitando as fotos já salvas e abrindo nova transação por tentativa.
Resposta 4:Não é necessario a implementação do retry
5. A composição da Facade com a factory/Controllers deve ser realizada no Passo 6, quando o mecanismo de seleção do ator demonstrativo for definido.
