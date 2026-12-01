# Análise de Implementação: Passo 2 — Modelagem de domínio, erros e contratos

### 1. Objetivo

Orientar a implementação do Model da aplicação a partir exclusivamente do **Diagrama de classes revisado** incorporado ao plano, representando as regras de `Manutencao`, `Documento`, `Chamado`, `FotoChamado`, `Votacao`, `OpcaoVotacao` e `Voto` sem dependência de Flask, `mysql.connector`, filesystem ou templates.

O resultado do Passo 2 deve permitir testar as invariantes das US17–US21 exclusivamente em memória. Também deve fornecer exceções de domínio e o contrato de armazenamento que serão consumidos, respectivamente, pela Facade no Passo 5 do plano e pelo adaptador de arquivos no Passo 4.

**Estado: CONCLUÍDO em 2026-12-01.** As classes, contratos, exports e testes descritos nesta análise estão implementados. Após a entrega inicial, o documento foi atualizado para incorporar os ACs oficiais de US17 e US18.

### 2. Contexto atual

O Passo 1 está concluído no código atual:

- `Manutencoes/app.py` é apenas o entry point;
- `condominio.create_app()` compõe a aplicação;
- as camadas `aplicacao`, `dominio`, `infra` e `apresentacao` já existem;
- `condominio/dominio/__init__.py` é somente um marcador, sem entidades;
- a conexão MySQL está isolada em `condominio/infra/banco/conexao.py` e não deve ser importada pelo domínio;
- as configurações de upload existem em `condominio/config.py`, mas o domínio não deve ler `current_app` nem variáveis de ambiente;
- `condominio/apresentacao/erros.py` trata apenas erros HTTP genéricos. O mapeamento das novas exceções de domínio para HTTP pertence ao Passo 6, não a este passo.

Situação após a implementação:

- enums e exceções: `Manutencoes/condominio/dominio/enums.py` e `excecoes.py`;
- agregados: `Manutencoes/condominio/dominio/entidades/`;
- contrato/política de upload: `Manutencoes/condominio/dominio/contratos/armazenamento.py`;
- API pública: `Manutencoes/condominio/dominio/__init__.py`;
- testes: `Manutencoes/tests/dominio/`, com 27 cenários aprovados após a adequação aos ACs oficiais.

O modelo de referência desta análise é somente a seção **“Diagrama de classes revisado”** de `.plans/2026-11-30-mvp-gestao-manutencoes-condominio.md`. Todos os atributos, métodos, multiplicidades e dependências analisados abaixo partem dessa seção do plano.

Dentro desse diagrama revisado:

- `Manutencao`, `Documento`, `Chamado`, `FotoChamado`, `Votacao`, `OpcaoVotacao` e `Voto` compõem o Model a ser preparado no Passo 2;
- `ControladorCondominio` aparece como Facade consumidora dessas entidades, mas será implementado somente no Passo 5;
- as composições `Manutencao`–`Documento`, `Chamado`–`FotoChamado` e `Votacao`–`OpcaoVotacao`/`Voto` definem as fronteiras dos agregados;
- as regras das US17–US21 completam os detalhes que o diagrama deliberadamente omite nas classes sem atributos, sem substituir suas relações.

As respostas já confirmadas influenciam diretamente o modelo:

- não haverá autenticação no MVP; usuários serão fictícios e predefinidos em uma tabela simples no Passo 3. Neste passo, o diagrama mantém apenas `id_morador` em `Chamado` e `Voto`, sem introduzir uma entidade `Usuario`;
- `prazoEstimado` representa uma **data final**, portanto deve ser `date`, não texto;
- existe apenas um condomínio, logo nenhuma entidade deste passo precisa de `condominio_id`.

### 3. Solução proposta

#### Organização

Usar dataclasses Python com type hints e `slots=True`, separadas por agregado. As entidades devem aceitar IDs opcionais (`int | None`) porque são criadas antes de serem persistidas. Os objetos não devem executar SQL, ler sessão Flask, abrir arquivos ou consultar relógio global ocultamente quando isso prejudicar testes.

Estrutura recomendada:

```text
condominio/dominio/
├── __init__.py
├── enums.py
├── excecoes.py
├── entidades/
│   ├── __init__.py
│   ├── manutencao.py
│   ├── documento.py
│   ├── chamado.py
│   └── votacao.py
└── contratos/
    ├── __init__.py
    └── armazenamento.py
```

Conforme os relacionamentos do diagrama revisado, `Manutencao`, `Chamado` e `Votacao` são raízes de agregado. Elas protegem as regras que envolvem suas entidades filhas:

- `Manutencao` controla a associação com `Documento`;
- `Chamado` exige e controla uma ou mais `FotoChamado`;
- `Votacao` valida suas `OpcaoVotacao`, recebe `Voto` e calcula o resultado.

#### Ajustes necessários sobre os atributos do diagrama

| Parâmetro do Diagrama de classes revisado | Representação recomendada | Motivo |
|---|---|---|
| `Manutencao.idManutencao` | `id_manutencao: int | None` | Permite entidade ainda não persistida e segue convenção Python. |
| `dataPrevista` | `data_prevista: date` | O diagrama define `Date`. |
| `prazo-estimado`/`prazoEstimado` | `prazo_estimado: date` | Q2 confirmou data final; hífen não é identificador Python válido. |
| `status` | `StatusManutencao` | Impede strings arbitrárias. |
| `Documento.formato` | `mime_type` e `extensao` | Extensão sozinha não comprova formato; ambos serão necessários no upload. |
| `Documento.caminhoArquivo` | `nome_armazenado` | O domínio não deve conhecer caminho físico absoluto. |
| `Documento` sem visibilidade | `publico: bool` | Obrigatório para AC 19.2/US18. |
| `Chamado.caminhoFoto` | remover; usar `fotos: list[FotoChamado]` | O critério exige ao menos uma e permite múltiplas fotos. |
| `Chamado` sem localização/protocolo | adicionar `localizacao` e `protocolo` | Obrigatórios por AC 20.1 e AC 20.3. |
| `Votacao.statusVotacao` | propriedade/método `status(agora)` | O estado deve ser derivado de datas para não ficar desatualizado. |
| `OpcaoVotacao` sem atributos declarados | IDs opcionais de opção/votação e `id_manutencao` | Materializa a relação do diagrama e permite identificar a alternativa. |
| `Voto` sem atributos declarados | IDs opcionais de voto/votação/opção, `id_morador` e data | Materializa autoria, opção selecionada e unicidade futura. |
| `ControladorCondominio` | não implementar no Passo 2 | É consumidor futuro das entidades e pertence ao Passo 5. |

Além dos parâmetros visíveis no diagrama, os metadados previstos no plano devem ser mantidos: nome original, tamanho e MIME de arquivos; autor/data de criação; vínculo dos filhos ao agregado.

#### Enums

Criar enums baseados em `str` para facilitar serialização futura sem aceitar valores livres:

```python
class StatusManutencao(str, Enum):
    AGENDADA = "AGENDADA"
    EM_ANDAMENTO = "EM_ANDAMENTO"
    ATRASADA = "ATRASADA"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"

class StatusChamado(str, Enum):
    ABERTO = "ABERTO"

class StatusVotacao(str, Enum):
    AGENDADA = "AGENDADA"
    ABERTA = "ABERTA"
    ENCERRADA = "ENCERRADA"

```

Também deve existir `TipoDocumento(str, Enum)` com `ORCAMENTO` e `NOTA_FISCAL`, conforme AC 18.2.

`StatusChamado` contém apenas `ABERTO` neste MVP porque triagem e mudança de estado foram explicitamente excluídas. Novos estados só devem entrar quando a história correspondente existir.

#### Exceções

Todas as falhas previsíveis devem herdar de `ErroDominio`, possibilitando tratamento uniforme sem acoplamento HTTP:

```python
class ErroDominio(Exception): ...
class ValidacaoErro(ErroDominio): ...
class NaoEncontradoErro(ErroDominio): ...
class PermissaoErro(ErroDominio): ...
class ConflitoErro(ErroDominio): ...
class VotacaoEncerradaErro(ConflitoErro): ...
```

Neste passo, as entidades usarão principalmente `ValidacaoErro`, `ConflitoErro` e `VotacaoEncerradaErro`. `NaoEncontradoErro` e `PermissaoErro` ficam definidos para os repositories/Facade posteriores. As exceções não carregam status HTTP; essa tradução pertence à apresentação.

#### Contrato de arquivo

O domínio não pode depender de `werkzeug.FileStorage`. Definir DTOs e um `Protocol` com tipos da biblioteca padrão:

```python
@dataclass(frozen=True, slots=True)
class ArquivoEntrada:
    nome_original: str
    mime_type: str
    tamanho_bytes: int
    conteudo: BinaryIO

@dataclass(frozen=True, slots=True)
class ArquivoArmazenado:
    nome_original: str
    nome_armazenado: str
    mime_type: str
    tamanho_bytes: int

class ArmazenamentoArquivo(Protocol):
    def salvar(self, arquivo: ArquivoEntrada) -> ArquivoArmazenado: ...
    def abrir(self, nome_armazenado: str) -> BinaryIO: ...
    def remover(self, nome_armazenado: str) -> None: ...
```

O adaptador local do Passo 4 implementará esse protocolo. Limites vindos de `config.py` devem chegar como argumentos/política; o domínio não deve importar a configuração Flask.

### 4. Funções e componentes envolvidos

#### `Manutencao.criar(...)`

- **Localização proposta:** `entidades/manutencao.py`.
- **Entrada:** título, tipo, `data_prevista`, descrição, `prazo_estimado`, autor e status opcional.
- **Processamento:** normaliza espaços externos, rejeita data prevista passada, define `AGENDADA` por padrão e chama `validar_cronograma()`.
- **Saída:** uma `Manutencao` válida, com ID ausente e lista de documentos vazia.
- **Regras:** AC 17.1 exige ao menos descrição e data prevista; o modelo atual também mantém título, tipo e prazo; AC 17.2 rejeita data prevista passada; `prazo_estimado >= data_prevista`; AC 17.3 define status inicial `AGENDADA`.

Assinatura proposta:

```python
@classmethod
def criar(
    cls,
    *,
    titulo: str,
    tipo: str,
    data_prevista: date,
    descricao: str,
    prazo_estimado: date,
    criado_por: int,
    hoje: date | None = None,
) -> "Manutencao": ...
```

#### `Manutencao.validar_cronograma()`

- **Entrada:** estado da própria entidade.
- **Processamento:** valida obrigatoriedade e ordem das datas.
- **Saída:** `None`; lança `ValidacaoErro` em estado inválido.
- **Regra importante:** não marcar automaticamente como `ATRASADA`; essa automação está fora do escopo.

#### `Manutencao.esta_visivel_no_acompanhamento()`

- **Processamento:** compara o enum com `{AGENDADA, EM_ANDAMENTO, ATRASADA}`.
- **Saída:** `bool`.
- **Uso futuro:** Facade/repository aplicarão a mesma regra na listagem da US19.

#### `Manutencao.adicionar_documento(documento)`

- **Entrada:** `Documento` já validado.
- **Processamento:** assegura que o documento pertence a esta manutenção quando ambos já possuírem IDs; evita duplicação do mesmo ID.
- **Saída:** `None`, adicionando-o à coleção interna.
- **Cuidados:** expor documentos como `tuple`/cópia para evitar alteração externa da lista.

#### `Documento.criar_metadados(...)`

- **Localização proposta:** `entidades/documento.py`.
- **Entrada:** manutenção, tipo, nomes original/armazenado, MIME, extensão, tamanho, visibilidade e instante de criação.
- **Processamento:** normaliza o tipo e chama `validar_upload()` sobre os metadados.
- **Saída:** `Documento` válido.
- **Regra:** o objeto guarda `nome_armazenado`, não caminho absoluto.

#### `Documento.validar_upload(...)`

- **Entrada:** metadados e uma política explícita para PDF/JPG/JPEG/PNG com limite de 10 MiB.
- **Processamento:** rejeita nome vazio, tamanho `<= 0`, tamanho acima de 10 MiB, MIME/extensão não permitidos e tipo diferente de `ORCAMENTO`/`NOTA_FISCAL`.
- **Saída:** `None` ou `ValidacaoErro`.
- **Limite do passo:** não lê bytes nem detecta MIME real; isso cabe ao adaptador do Passo 4. A entidade valida os metadados produzidos pelo adaptador.

#### `Documento.eh_publico()`

- **Saída:** o valor booleano `publico`.
- **Uso futuro:** filtro de US19 e revalidação no download.

#### `Chamado.abrir(...)`

- **Localização proposta:** `entidades/chamado.py`.
- **Entrada:** morador, localização, descrição, coleção não vazia de fotos, instante e gerador de protocolo opcional/injetável.
- **Processamento:** normaliza campos, gera protocolo, define `ABERTO`, valida descrição e fotos.
- **Saída:** chamado válido, ainda sem ID.
- **Regras:** morador positivo, localização obrigatória, descrição com no mínimo 20 caracteres após `strip`, entre 1 e 5 fotos conforme política recebida.

```python
@classmethod
def abrir(
    cls,
    *,
    id_morador: int,
    localizacao: str,
    descricao: str,
    fotos: Sequence[FotoChamado],
    criado_em: datetime,
    gerar_identificador: Callable[[], UUID] = uuid4,
    maximo_fotos: int = 5,
) -> "Chamado": ...
```

#### `Chamado.validar_descricao()` e `Chamado.gerar_protocolo()`

- `validar_descricao()` aplica a fronteira exata de 20 caracteres após normalização.
- `gerar_protocolo()` produz `REP-` mais UUID/fragmento suficientemente não previsível.
- A unicidade definitiva será constraint do banco no Passo 3; geração em memória não substitui essa constraint.

#### `FotoChamado`

- **Localização:** junto de `Chamado` porque integra o mesmo agregado.
- **Atributos:** ID opcional, chamado opcional antes da persistência, nome original, nome armazenado, MIME, extensão, tamanho e criação.
- **Regras:** os mesmos princípios de metadados seguros de `Documento`, com formatos próprios de imagem.
- **Método proposto:** `validar_upload(politica)`; não conhece filesystem ou Werkzeug.

#### `Votacao.criar(...)`

- **Localização proposta:** `entidades/votacao.py`.
- **Entrada:** opções, `data_inicio`, `data_fim`, criador e `agora` explícito.
- **Processamento:** valida timezone, futuro e opções; cria votação sem votos.
- **Saída:** `Votacao` válida.
- **Regras:** no mínimo duas opções; manutenções distintas; `data_fim > agora` e `data_fim > data_inicio`.

#### `Votacao.validar_opcoes()`

- **Processamento:** exige ao menos duas `OpcaoVotacao` e compara `id_manutencao` para rejeitar repetição.
- **Cuidados:** uma manutenção ainda sem ID não deve ser opção; votação só referencia manutenções persistidas.

#### `Votacao.status(agora)`, `esta_aberta(agora)` e `esta_encerrada(agora)`

- **Entrada:** `datetime` timezone-aware, injetado pelo chamador.
- **Saída:** enum ou booleano.
- **Regras de fronteira:** antes de `data_inicio` = `AGENDADA`; `data_inicio <= agora < data_fim` = `ABERTA`; `agora >= data_fim` = `ENCERRADA`.
- **Cuidados:** não persistir `status_votacao` como fonte da verdade.

#### `Votacao.registrar_voto(...)`

- **Entrada:** opção, morador, instante atual.
- **Processamento:** exige votação aberta, opção pertencente à votação e ausência de voto anterior do morador.
- **Saída:** novo `Voto` e inclusão na coleção do agregado.
- **Erros:** `VotacaoEncerradaErro` fora da janela; `ValidacaoErro` para opção alheia; `ConflitoErro` para duplicidade.
- **Persistência futura:** a verificação em memória melhora feedback, mas `UNIQUE(votacao_id, morador_id)` continuará obrigatória no Passo 3 contra concorrência.

#### `Votacao.computar_resultado(agora)`

- **Entrada:** instante atual.
- **Processamento:** só permite votação encerrada e conta votos por opção.
- **Saída:** mapeamento imutável ou DTO simples contendo todas as opções, inclusive as com zero votos.
- **Erro:** votação vigente não deve revelar contagem; lançar `ConflitoErro`.

#### `OpcaoVotacao` e `Voto`

- `OpcaoVotacao`: ID opcional, votação opcional antes de persistir e `id_manutencao` positivo.
- `Voto`: ID opcional, `id_votacao`, `id_opcao`, `id_morador` e `votado_em` timezone-aware.
- Ambas validam consistência local, mas não consultam banco.

### 5. Arquivos envolvidos

Todos os arquivos listados como `CRIAR`/`MODIFICAR` nesta seção foram efetivamente entregues nos caminhos abaixo. Os ajustes posteriores dos ACs 17.2, 17.3, 18.1 e 18.2 devem ser aplicados sobre esses mesmos arquivos, sem criar uma segunda modelagem.

| Operação | Caminho | Situação atual | Responsabilidade |
|---|---|---|---|
| MODIFICAR | `Manutencoes/condominio/dominio/__init__.py` | Existe apenas como marcador | Exportar a API pública essencial do domínio sem importar Flask/infra. |
| CRIAR | `Manutencoes/condominio/dominio/enums.py` | Concluído | Estados controlados e tipo do documento. |
| CRIAR | `Manutencoes/condominio/dominio/excecoes.py` | Concluído | Hierarquia de falhas previsíveis do domínio. |
| CRIAR | `Manutencoes/condominio/dominio/entidades/__init__.py` | Concluído | Exports das entidades. |
| CRIAR | `Manutencoes/condominio/dominio/entidades/manutencao.py` | Concluído | Agregado de manutenção, rejeição de data passada e status inicial `AGENDADA`. |
| CRIAR | `Manutencoes/condominio/dominio/entidades/documento.py` | Concluído | Metadados, tipo controlado, vínculo e visibilidade. |
| CRIAR | `Manutencoes/condominio/dominio/entidades/chamado.py` | Concluído | Reporte e coleção de fotos. |
| CRIAR | `Manutencoes/condominio/dominio/entidades/votacao.py` | Concluído | Votação, opções, votos e resultado. |
| CRIAR | `Manutencoes/condominio/dominio/contratos/__init__.py` | Concluído | Exports dos contratos. |
| CRIAR | `Manutencoes/condominio/dominio/contratos/armazenamento.py` | Concluído | Porta independente e política de arquivos. |
| CRIAR | `Manutencoes/tests/dominio/test_manutencao.py` | Concluído | Invariantes US17/US19. |
| CRIAR | `Manutencoes/tests/dominio/test_documento.py` | Concluído | Metadados e visibilidade US18/US19. |
| CRIAR | `Manutencoes/tests/dominio/test_chamado.py` | Concluído | Descrição, fotos e protocolo US20. |
| CRIAR | `Manutencoes/tests/dominio/test_votacao.py` | Concluído | Opções, janela, voto e resultado US21. |
| REUTILIZAR | `Manutencoes/condominio/config.py` | Implementado no Passo 1 | Fonte dos limites na camada de composição; não importar no domínio. |
| REUTILIZAR | `Manutencoes/condominio/infra/banco/conexao.py` | Implementado no Passo 1 | Será usado no Passo 3, mas não participa das entidades. |

`condominio/apresentacao/erros.py`, `condominio/__init__.py`, Controllers e Views não precisam ser modificados no Passo 2. O mapeamento de `ErroDominio` para respostas HTTP será feito junto aos Controllers no Passo 6.

### 6. Diagrama de implementação

```mermaid
classDiagram
    direction LR

    class Manutencao {
        +int? id_manutencao
        +str titulo
        +str tipo
        +date data_prevista
        +str descricao
        +StatusManutencao status = AGENDADA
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

### 7. Passo a passo de implementação

#### Passo 1 — Criar enums e exceções

Arquivos: `dominio/enums.py`, `dominio/excecoes.py`.

1. Definir os enums de manutenção, chamado, votação e `TipoDocumento`.
2. Criar `ErroDominio` e as cinco subclasses com os nomes previstos no plano.
3. Não incluir Flask, códigos HTTP ou mensagens HTML.
4. Testar construção, igualdade com valores esperados e rejeição de valores desconhecidos.

#### Passo 2 — Implementar `Manutencao` e `Documento`

Arquivos: `entidades/manutencao.py`, `entidades/documento.py`.

1. Implementar primeiro `Documento` e seus metadados independentes de filesystem.
2. Implementar `Manutencao.criar()` e `validar_cronograma()` com `prazo_estimado` como data final.
3. Manter coleção privada de documentos e expor visualização imutável.
4. Adicionar `esta_visivel_no_acompanhamento()` e `adicionar_documento()`.
5. Rejeitar data prevista passada usando data corrente injetável e iniciar com `AGENDADA`; não criar regra automática de atraso nem persistência.

#### Passo 3 — Implementar `Chamado` e `FotoChamado`

Arquivo: `entidades/chamado.py`.

1. Criar metadados de `FotoChamado` sem caminho absoluto.
2. Implementar protocolo com gerador injetável para teste determinístico.
3. Implementar `Chamado.abrir()` exigindo localização, 20 caracteres e 1–5 fotos.
4. Preservar fotos como composição: uma foto não pertence simultaneamente a dois chamados.
5. Não implementar triagem ou mudança de status.

#### Passo 4 — Implementar `Votacao`, `OpcaoVotacao` e `Voto`

Arquivo: `entidades/votacao.py`.

1. Criar opções apenas para IDs de manutenção persistidos e distintos.
2. Exigir pelo menos duas opções e datas timezone-aware.
3. Calcular estado com `status(agora)` usando as fronteiras definidas.
4. Implementar voto apenas durante a janela, para opção pertencente e morador sem voto anterior.
5. Implementar resultado somente após encerramento, incluindo zero votos.
6. Não persistir status calculado nem confiar apenas na verificação em memória para unicidade futura.

Trecho de fronteira temporal proposto:

```python
def status(self, agora: datetime) -> StatusVotacao:
    validar_datetime_com_timezone(agora)
    if agora < self.data_inicio:
        return StatusVotacao.AGENDADA
    if agora < self.data_fim:
        return StatusVotacao.ABERTA
    return StatusVotacao.ENCERRADA
```

#### Passo 5 — Definir o contrato de armazenamento

Arquivo: `contratos/armazenamento.py`.

1. Definir `ArquivoEntrada`, `ArquivoArmazenado` e `ArmazenamentoArquivo`.
2. Usar `BinaryIO`/`Protocol` da biblioteca padrão.
3. Não importar Werkzeug, Flask ou implementação local.
4. Manter `salvar`, `abrir` e `remover` suficientes para o fluxo e compensação planejados.

#### Passo 6 — Consolidar exports sem criar ciclos

Arquivos: `dominio/__init__.py`, `entidades/__init__.py`, `contratos/__init__.py`.

1. Exportar enums, erros, entidades e contratos usados externamente.
2. Evitar imports cruzados circulares: usar `TYPE_CHECKING` quando uma anotação apontar para outra entidade.
3. Confirmar que `import condominio.dominio` não importa Flask, MySQL ou abre recursos.

#### Passo 7 — Implementar testes unitários do domínio

Arquivos: `tests/dominio/test_*.py`.

1. Testar cada fronteira descrita na seção 9.
2. Usar datas/UUIDs fixos e datetimes UTC; não depender do relógio real.
3. Criar fake em memória de `ArmazenamentoArquivo` apenas para validar o contrato, sem escrever em disco.
4. Executar testes sem application context e sem banco para provar o desacoplamento.

### 8. Regras e cuidados

- **Tipos temporais:** `data_prevista` e `prazo_estimado` são `date`; votação e timestamps são `datetime` timezone-aware. Não comparar `datetime` ingênuo com consciente.
- **Status de votação:** `statusVotacao` do diagrama não deve ser campo mutável/persistido como verdade. Ele é um resultado calculado.
- **Atraso:** `Manutencao` pode reconhecer `ATRASADA`, mas não deve alterar o próprio status com base na data neste passo.
- **Validação em duas camadas:** regras locais ficam nas entidades; unicidade global de protocolo/voto será reforçada no MySQL no Passo 3.
- **Arquivos:** domínio armazena apenas nomes opacos e metadados. Caminho físico, MIME detectado e limpeza compensatória pertencem ao adaptador do Passo 4.
- **Coleções:** não aceitar listas mutáveis externas como estado interno sem copiá-las; não expor a lista interna diretamente.
- **IDs:** IDs recebidos devem ser inteiros positivos. IDs `None` são aceitos apenas antes da persistência.
- **Normalização:** aplicar `strip()` antes de validar textos; não alterar internamente o conteúdo descritivo além de espaços externos sem requisito.
- **Comprimentos máximos:** Q4 continua sem resposta. Não inventar limites máximos no domínio neste passo; registrar limites posteriormente antes da DDL.
- **Uploads:** formatos e limites oficiais (Q5/Q6) continuam pendentes. O mecanismo deve receber uma política parametrizável, usando os valores configurados no Passo 1 somente na composição.
- **Usuários simulados:** não criar `Usuario` no Passo 2. Validar apenas que `id_morador`/`criado_por` sejam inteiros positivos; a tabela fictícia e suas referências pertencem ao Passo 3. A Facade futura ainda deverá controlar o papel do ator demonstrativo.
- **Um condomínio:** não adicionar `condominio_id`; a decisão deverá ser revista se o escopo mudar.
- **Resultado parcial:** não expor contagem de votos antes do encerramento, conforme assunção atual do plano.

 ### 9. Validação da solução

#### Manutenção

- criação válida resulta em `AGENDADA` e sem ID;
- data prevista anterior à data corrente é rejeitada;
- título/tipo/descrição vazios geram `ValidacaoErro`;
- `prazo_estimado < data_prevista` é rejeitado e igualdade é aceita;
- somente `AGENDADA`, `EM_ANDAMENTO` e `ATRASADA` são visíveis;
- documento de outra manutenção ou duplicado é rejeitado.

#### Documento e fotos

- tamanho zero, negativo ou acima da política é rejeitado;
- MIME/extensão fora da política é rejeitado;
- somente PDF/JPG/JPEG/PNG de até 10 MiB é aceito pela política de US18;
- somente `ORCAMENTO` e `NOTA_FISCAL` são aceitos como tipo;
- `eh_publico()` reflete a visibilidade;
- metadado nunca expõe caminho absoluto;
- `Chamado` rejeita zero fotos e quantidade acima da política.

#### Chamado

- 19 caracteres falham e 20 caracteres passam após `strip`;
- localização vazia e morador inválido falham;
- protocolo tem prefixo esperado e pode ser reproduzido com gerador fake;
- estado inicial é exclusivamente `ABERTO`.

#### Votação

- zero, uma e opções repetidas falham; duas opções distintas passam;
- data final passada, igual ao início ou datetime sem timezone falham;
- instante anterior/inicial/final produz, respectivamente, `AGENDADA`, `ABERTA`, `ENCERRADA`;
- opção alheia e segundo voto do morador são rejeitados;
- no instante exato de encerramento, voto é rejeitado com `VotacaoEncerradaErro`;
- resultado vigente não é retornado;
- resultado encerrado inclui todas as opções, inclusive zero votos.

#### Desacoplamento e conclusão

- testes do domínio executam sem Flask application context e sem MySQL;
- nenhum módulo de `condominio.dominio` importa `flask`, `mysql.connector` ou `werkzeug`;
- todas as exceções previsíveis derivam de `ErroDominio`;
- o contrato de armazenamento pode ser satisfeito por um fake em memória;
- a suíte unitária do Passo 2 passa integralmente.

### 10. Referências e pendências

#### Referências

- Plano prioritário: `.plans/2026-11-30-mvp-gestao-manutencoes-condominio.md`, especialmente seções 3, 5, 6, Passo 2, banco futuro e regras da seção 11.
- Fonte exclusiva de classes: seção **Diagrama de classes revisado** do plano arquitetural.
- Fundação existente: `Manutencoes/condominio/` criada no Passo 1.

#### Pendências não bloqueantes para o Passo 2

- Q4: limites máximos e catálogo de tipos de manutenção;
- Q5/Q6: formatos e limites finais de documentos/fotos;
- Q7: regra explícita de empate; por enquanto o domínio apenas devolve contagem;
- Q8: elegibilidade das manutenções como opção; por enquanto exige apenas manutenção persistida/distinta;
- Q9: formato institucional do protocolo; por enquanto `REP-` + UUID conforme assunção do plano;
- Q10: versão MySQL e storage de deploy, relevantes aos Passos 3/4.

Qualquer alteração futura do modelo deve ser feita primeiro no **Diagrama de classes revisado** do plano e depois refletida nesta análise.
