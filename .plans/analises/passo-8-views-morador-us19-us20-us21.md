# Análise de Implementação: Passo 8 — Views do morador (US19, US20 e voto da US21)

### 1. Objetivo

Completar a interface server-side do morador em três partes executáveis:

1. **US19:** acompanhar manutenções ativas/agendadas, abrir detalhes e baixar somente documentos públicos;
2. **US20:** abrir um reporte com localização, descrição e de uma a cinco fotos, receber erros no próprio formulário e visualizar o protocolo após sucesso;
3. **US21:** consultar votações, votar uma única vez em opção pertencente à votação e visualizar o resultado consolidado somente após o encerramento.

A implementação deve reutilizar a arquitetura atual: templates Jinja, Controllers Flask, DTOs imutáveis, `ControladorCondominio`, UoW, repositories MySQL, domínio e armazenamento privado. Validações HTML melhoram a experiência, mas domínio, Facade e constraints do banco permanecem como fonte de verdade.

Todos os caminhos de implementação são informados de forma completa dentro do projeto e começam por:

```text
Manutencoes/...
```

### 2. Contexto atual

O Passo 7 está concluído e deixou uma base reutilizável:

- seleção de identidade na página inicial e sessão contendo somente `usuario_id`;
- papel/nome sempre recarregados da Facade pelo context processor;
- navegação principal dentro de `main#conteudo`, com “Novo reporte” somente para `MORADOR`;
- templates responsivos de lista/detalhe de manutenção e lista/detalhe de votação;
- CSRF, flashes, handlers 400/401/403/404/409/413/500 e PRG;
- storage privado com detecção binária e compensação;
- 70 testes aprovados ao final do Passo 7.

#### Estado real por história

| História | Já existente | Lacuna do Passo 8 |
|---|---|---|
| US19 | Rotas GET, DTOs, filtro de status, filtro de documentos públicos, download reautorizado, lista/detalhe/estado vazio | consolidar comportamento do morador com testes de renderização e segurança; pequenos textos podem ser refinados |
| US20 | GET/POST/confirmacão, parser multipart, Facade transacional, 1–5 fotos, descrição mínima, storage, protocolo e sessão de confirmação | formulário e confirmação completos; recuperação de `ValidacaoErro` no próprio formulário; autorização antes do parsing |
| US21 | lista/detalhe, criação, POST de voto, domínio, FK composta, unique concorrente e resultado encerrado | expor no DTO a opção já votada pelo ator; formulário de voto; estado “já votou”; recuperação de erros de voto no detalhe |

#### Divergências relevantes entre plano e código

1. O plano descreve “criar templates” para US19, mas `manutencoes/listar.html`, `manutencoes/detalhar.html`, `votacoes/listar.html` e parte de `votacoes/detalhar.html` já foram implementados no Passo 7. Eles devem ser evoluídos, não recriados.
2. O backend carrega os votos da votação, mas `VotacaoDetalhe` não informa qual opção o ator atual escolheu. A View não deve consultar repository nem confiar em sessão para inferir isso.
3. O POST de reporte interpreta campos antes de revalidar o papel. Como já corrigido no upload de documentos, `validar_acesso_morador()` deve ocorrer antes do parsing para que um papel incorreto receba `403` mesmo com formulário inválido.
4. O backend aceita fotos JPEG/JPG, PNG e WebP, até 10 MiB cada, e no máximo cinco. O HTML deve refletir exatamente essa política; `accept` não substitui a inspeção de bytes.

### 3. Solução proposta

#### Parte 1 — US19

Reutilizar sem alterar contratos:

- `GET /manutencoes` → `listar_manutencoes_em_curso()`;
- `GET /manutencoes/<id>` → `detalhar_manutencao()`;
- `GET /documentos/<id>/download` → `baixar_documento()`.

O código atual já filtra `AGENDADA`, `EM_ANDAMENTO` e `ATRASADA`, exibe status/prazo, mostra estado vazio e remove documentos internos do DTO do morador. O trabalho principal é provar o fluxo na camada HTTP com dados representativos e garantir que o template compartilhado não revele documento interno, caminho físico ou ação de anexo.

#### Parte 2 — US20

Completar o formulário de reporte e sua confirmação. Criar um helper de contexto para valores preserváveis e limites configurados. No POST:

1. obter o ator;
2. validar papel de morador **antes** do parsing;
3. preservar apenas localização/descrição;
4. converter as fotos para `ArquivoEntrada`;
5. chamar `abrir_chamado_mudanca()`;
6. em `ValidacaoErro`, renderizar novamente com HTTP 400, sem tentar repopular arquivos;
7. em sucesso, manter PRG e confirmação vinculada ao mesmo ator.

Nenhuma mudança de domínio, banco ou storage é necessária.

#### Parte 3 — US21

Ampliar `VotacaoDetalhe` com `id_opcao_votada: int | None`. A Facade, que já carrega `votacao.votos`, deve preencher esse campo comparando `id_morador` com o usuário persistido. O template poderá então distinguir:

- `AGENDADA`: ainda não aceita voto;
- `ABERTA` + morador sem voto: formulário com radios e CSRF;
- `ABERTA` + morador já votou: confirmação da escolha, sem novo formulário;
- `ENCERRADA`: resultado consolidado para ambos os papéis, sem formulário.

O POST deve validar o papel antes do parsing. Erros recuperáveis de opção retornam ao detalhe com HTTP 400; conflitos de voto duplicado/encerramento retornam ao detalhe com HTTP 409. Permissão e inexistência continuam nos handlers globais.

### 4. Funções e componentes envolvidos

#### `listar_manutencoes_em_curso()` — existente, reutilizar

- **Caminho completo no projeto:** `Manutencoes/condominio/aplicacao/controlador_condominio.py`.
- **Entrada:** `Ator` da sessão.
- **Processamento:** autoriza usuário ativo e chama `uow.manutencoes.listar_em_acompanhamento()`.
- **Saída:** `tuple[ManutencaoResumo, ...]` com título, status, data e prazo.
- **Regra:** repository limita a `AGENDADA`, `EM_ANDAMENTO`, `ATRASADA`; não recalcula atraso.

#### `detalhar_manutencao()` — existente, reutilizar

- **Caminho completo no projeto:** `Manutencoes/condominio/aplicacao/controlador_condominio.py`.
- **Entrada:** ID da manutenção e `Ator`.
- **Processamento:** carrega usuário e agregado; para morador, filtra `documento.publico`.
- **Saída:** `ManutencaoDetalhe` sem documentos internos.
- **Integração:** template compartilhado e rota de download.

#### `baixar_documento()` — existente, reutilizar

- **Caminho completo no projeto:** `Manutencoes/condominio/aplicacao/controlador_condominio.py`.
- **Regra:** mesmo conhecendo o ID, morador recebe `PermissaoErro` para documento interno; o arquivo é aberto somente após autorização.

#### `_contexto_reporte()` — proposto

- **Caminho completo no projeto:** `Manutencoes/condominio/apresentacao/controllers/reportes.py`.
- **Entrada:** `dados` textuais e mensagem de erro opcionais.
- **Saída:** dados para Jinja, quantidade máxima e limite por foto.
- **Regra:** nunca recebe nem devolve conteúdo/caminho de arquivo.

#### `reportes.criar_formulario()` — modificar

- **Entrada:** identidade da sessão.
- **Processamento:** valida papel de morador e fornece contexto vazio.
- **Saída:** template completo da US20.

#### `reportes.criar()` — modificar

- **Entrada:** `localizacao`, `descricao`, `fotos[]`, CSRF.
- **Processamento:** autoriza antes do parsing, converte uploads e chama a Facade; captura somente `ValidacaoErro` como erro de formulário.
- **Sucesso:** guarda protocolo e ID do ator na sessão, flash e redirect.
- **Falha:** status 400, preserva textos, exige nova seleção das fotos.

#### `VotacaoDetalhe.id_opcao_votada` — proposto

- **Caminho completo no projeto:** `Manutencoes/condominio/aplicacao/dtos.py`.
- **Valor:** ID da opção escolhida pelo ator quando ele é morador e já votou; `None` para gestor ou morador sem voto.
- **Motivo:** permite UI confiável sem repository no Controller e sem dado de negócio na sessão.

#### `detalhar_votacao()` e `_votacao_detalhe()` — modificar

- **Caminho completo no projeto:** `Manutencoes/condominio/aplicacao/controlador_condominio.py`.
- **Processamento adicional:** manter o usuário autorizado, localizar seu voto nos votos já carregados e preencher o novo campo.
- **Desempenho:** títulos continuam carregados em lote; não criar consulta por opção.
- **Segurança:** `resultado` continua `None` antes do encerramento.

#### `_contexto_detalhe_votacao()` — proposto

- **Caminho completo no projeto:** `Manutencoes/condominio/apresentacao/controllers/votacoes.py`.
- **Entrada:** ID, ator e erro opcional.
- **Saída:** detalhe autorizado e feedback de voto.
- **Uso:** GET e recuperação de POST inválido/conflitante.

#### `votacoes.votar()` — modificar

- **Processamento:** validar morador antes de interpretar `opcao_id`; registrar pela Facade; reexibir detalhe em `ValidacaoErro` (400) ou `ConflitoErro` (409); manter PRG em sucesso.
- **Regra:** nunca aceitar ID só porque veio de radio; Facade/agregado/FK composta validam pertencimento.

### 5. Arquivos envolvidos

Todos os caminhos abaixo são completos dentro do projeto e começam por `Manutencoes/`.

| Operação | Caminho completo no projeto | Responsabilidade | Parte |
|---|---|---|---|
| REUTILIZAR | `Manutencoes/condominio/templates/manutencoes/listar.html` | lista e estado vazio já completos | US19 |
| REUTILIZAR | `Manutencoes/condominio/templates/manutencoes/detalhar.html` | detalhe compartilhado e documentos filtrados | US19 |
| REUTILIZAR | `Manutencoes/condominio/apresentacao/controllers/manutencoes.py` | rotas GET/download já corretas | US19 |
| MODIFICAR | `Manutencoes/condominio/apresentacao/controllers/reportes.py` | contexto, autorização antecipada e erro recuperável | US20 |
| MODIFICAR | `Manutencoes/condominio/templates/reportes/criar.html` | formulário multipart completo | US20 |
| MODIFICAR | `Manutencoes/condominio/templates/reportes/confirmacao.html` | confirmação acessível e protocolo | US20 |
| MODIFICAR | `Manutencoes/condominio/aplicacao/dtos.py` | opção votada no detalhe | US21 |
| MODIFICAR | `Manutencoes/condominio/aplicacao/controlador_condominio.py` | detalhe ator-específico | US21 |
| MODIFICAR | `Manutencoes/condominio/apresentacao/controllers/votacoes.py` | contexto e feedback de voto | US21 |
| MODIFICAR | `Manutencoes/condominio/templates/votacoes/detalhar.html` | voto, estado e resultado | US21 |
| REUTILIZAR | `Manutencoes/condominio/templates/votacoes/listar.html` | lista e estado vazio já completos | US21 |
| MODIFICAR | `Manutencoes/condominio/static/css/app.css` | reporte, protocolo e opção votada | US20/21 |
| MODIFICAR | `Manutencoes/tests/aplicacao/test_controlador_condominio.py` | opção já votada e resultado | US21 |
| MODIFICAR | `Manutencoes/tests/apresentacao/test_rotas.py` | cenários visuais/HTTP das três partes | US19/20/21 |
| REUTILIZAR | `Manutencoes/condominio/dominio/entidades/chamado.py` | localização, descrição ≥20 e 1–5 fotos | US20 |
| REUTILIZAR | `Manutencoes/condominio/dominio/entidades/votacao.py` | janela, pertencimento e voto único | US21 |
| REUTILIZAR | `Manutencoes/condominio/infra/banco/repositorios.py` e `Manutencoes/sql/schema.sql` | repositories, FK composta e `UNIQUE(votacao_id, morador_id)` já implementados | US19/20/21 |

Não é necessário criar arquivos de produção nem JavaScript. A seleção múltipla de fotos usa HTML nativo; todas as garantias continuam no servidor.

### 6. diagrama de implementação

```mermaid
flowchart TD
    B[base.html\natalhos por papel]
    B --> M[US19\nlista/detalhe manutenção]
    B --> R[US20\nformulário de reporte]
    B --> V[US21\nlista/detalhe votação]

    M --> MC[manutencoes.py]
    MC --> MF[ControladorCondominio\nlistar/detalhar/baixar]
    MF --> MR[RepositorioManutencao\nfiltro de status/documentos]

    R --> RC[reportes.py\nautoriza + parse + recuperação]
    RC --> RF[abrir_chamado_mudanca]
    RF --> RD[Chamado + FotoChamado]
    RF --> RS[Storage privado + UoW]
    RF --> RP[PRG + protocolo]

    V --> VC[votacoes.py]
    VC --> VF[detalhar_votacao/registrar_voto]
    VF --> VD[VotacaoDetalhe\nid_opcao_votada]
    VF --> VR[RepositorioVotacao + UNIQUE/FK]
    VD --> VUI[formulário ou resultado]
```

### 7. Passo a passo de implementação

## Parte 1 — US19: acompanhamento de manutenções

### Etapa 1.1 — Manter contratos existentes

Nenhuma alteração é necessária em aplicação/repository para US19. O fluxo atual é:

```text
GET /manutencoes
  → obter_ator_atual()
  → ControladorCondominio.listar_manutencoes_em_curso()
  → RepositorioManutencaoMySQL.listar_em_acompanhamento()
  → ManutencaoResumo[]
  → manutencoes/listar.html

GET /manutencoes/<id>
  → ControladorCondominio.detalhar_manutencao()
  → filtra documentos públicos quando papel = MORADOR
  → manutencoes/detalhar.html
```

O template atual já contém o código funcional exigido. Durante o Passo 8, ele deve ser preservado e validado, não substituído por uma variante exclusiva do morador. A condicional existente mantém as ações de gestão ocultas sem substituir a autorização de servidor.

### Etapa 1.2 — Acrescentar provas HTTP específicas

Adicionar em `Manutencoes/tests/apresentacao/test_rotas.py` cenários com DTOs representativos. Código proposto para os novos testes (adaptando o fake para permitir respostas configuráveis):

```python
def test_morador_visualiza_status_prazo_e_estado_vazio(self):
    self.identificar(1)
    resposta = self.cliente.get("/manutencoes")
    self.assertEqual(resposta.status_code, 200)
    self.assertIn("Nenhuma manutenção em acompanhamento".encode(), resposta.data)

    self.controlador.manutencoes_em_curso = (
        SimpleNamespace(
            id_manutencao=7,
            titulo="Elevador",
            status=StatusManutencao.AGENDADA,
            data_prevista=date(2026, 12, 10),
            prazo_estimado=date(2026, 12, 12),
        ),
    )
    resposta = self.cliente.get("/manutencoes")
    self.assertIn(b"Elevador", resposta.data)
    self.assertIn(b"AGENDADA", resposta.data)
    self.assertIn(b"12/12/2026", resposta.data)
    self.assertNotIn(b"Nova manuten", resposta.data)

def test_morador_recebe_detalhe_sem_documento_interno(self):
    self.identificar(1)
    resposta = self.cliente.get("/manutencoes/7")
    self.assertEqual(resposta.status_code, 200)
    self.assertIn(b"Revis", resposta.data)
    self.assertNotIn(b"Anexar documento", resposta.data)
    self.assertNotIn(b"interno.pdf", resposta.data)

def test_download_interno_direto_permanece_proibido(self):
    self.identificar(1)
    self.controlador.erro_download = PermissaoErro(
        "O usuário não pode acessar este documento."
    )
    resposta = self.cliente.get("/documentos/8/download")
    self.assertEqual(resposta.status_code, 403)
```

### Atendimento da US19

| AC | Onde é atendida |
|---|---|
| AC 19.1 | **Já resolvida:** `Manutencao.esta_visivel_no_acompanhamento()`, `RepositorioManutencaoMySQL.STATUS_ACOMPANHAMENTO`, Facade e `manutencoes/listar.html` exibem status/prazo. |
| AC 19.2 | **Já resolvida:** `ManutencaoDetalhe`, filtro da Facade e `manutencoes/detalhar.html` exibem título, descrição, status, prazo e documentos do DTO. |
| AC 19.3 | **Já resolvida no template:** “Nenhuma manutenção em acompanhamento”. O Passo 8 acrescenta prova HTTP. |
| Sem atualização automática de atraso | **Já respeitada:** não existe job nem mutação temporal de manutenção; repository apenas lê status persistido. |

## Parte 2 — US20: reporte de necessidade de mudança

### Etapa 2.1 — Completar Controller e recuperação de validação

Substituir o conteúdo funcional de `Manutencoes/condominio/apresentacao/controllers/reportes.py` pelo código proposto completo abaixo:

```python
"""Controllers HTTP dos reportes de necessidade de mudança."""

from collections.abc import Mapping

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from condominio.aplicacao import ChamadoMudancaEntrada
from condominio.dominio import NaoEncontradoErro, ValidacaoErro
from condominio.apresentacao.dependencias import obter_controlador
from condominio.apresentacao.identidade import obter_ator_atual
from condominio.apresentacao.parsers import arquivo_formulario, texto_formulario


reportes_bp = Blueprint("reportes", __name__)
CHAVE_CONFIRMACAO = "confirmacao_reporte"


def _contexto_reporte(
    *, dados: Mapping[str, str] | None = None, erro: str | None = None
) -> dict[str, object]:
    return {
        "dados": dados or {},
        "erro": erro,
        "maximo_fotos": current_app.config["MAX_REPORT_PHOTOS"],
        "maximo_foto_mib": current_app.config["MAX_PHOTO_SIZE"] // (1024 * 1024),
    }


@reportes_bp.get("/reportes/novo")
def criar_formulario() -> str:
    obter_controlador().validar_acesso_morador(obter_ator_atual())
    return render_template("reportes/criar.html", **_contexto_reporte())


@reportes_bp.post("/reportes")
def criar():
    ator = obter_ator_atual()
    controlador = obter_controlador()
    controlador.validar_acesso_morador(ator)
    dados = {
        "localizacao": request.form.get("localizacao", ""),
        "descricao": request.form.get("descricao", ""),
    }
    try:
        entrada = ChamadoMudancaEntrada(
            localizacao=texto_formulario(dados["localizacao"], "Localização"),
            descricao=texto_formulario(dados["descricao"], "Descrição"),
            fotos=tuple(
                arquivo_formulario(item, "Foto")
                for item in request.files.getlist("fotos[]")
                if item.filename
            ),
        )
        chamado = controlador.abrir_chamado_mudanca(entrada, ator)
    except ValidacaoErro as erro:
        return render_template(
            "reportes/criar.html",
            **_contexto_reporte(dados=dados, erro=str(erro)),
        ), 400

    session[CHAVE_CONFIRMACAO] = {
        "protocolo": chamado.protocolo,
        "id_morador": ator.id_usuario,
    }
    flash("Reporte enviado com sucesso.", "sucesso")
    return redirect(url_for("reportes.confirmar", protocolo=chamado.protocolo))


@reportes_bp.get("/reportes/<protocolo>/confirmacao")
def confirmar(protocolo: str) -> str:
    ator = obter_ator_atual()
    confirmacao = session.get(CHAVE_CONFIRMACAO, {})
    if (
        confirmacao.get("protocolo") != protocolo
        or confirmacao.get("id_morador") != ator.id_usuario
    ):
        raise NaoEncontradoErro("Confirmação de reporte não encontrada.")
    return render_template("reportes/confirmacao.html", protocolo=protocolo)
```

`PermissaoErro`, falhas internas e 413 não devem ser capturados como validação de formulário. O handler global já produz status/mensagem adequados.

### Etapa 2.2 — Implementar formulário completo

Substituir integralmente `Manutencoes/condominio/templates/reportes/criar.html` por:

```html
{% extends "base.html" %}
{% block titulo %}Novo reporte{% endblock %}
{% block conteudo %}
<nav class="migalhas" aria-label="Navegação estrutural">
    <a href="{{ url_for('principal.inicio') }}">Início</a>
    <span aria-hidden="true">/</span><span>Novo reporte</span>
</nav>
<header class="cabecalho-pagina">
    <div>
        <p class="sobrelinha">US20</p>
        <h1>Reportar necessidade de mudança</h1>
        <p>Descreva o local, o problema e envie de 1 a {{ maximo_fotos }} fotos.</p>
    </div>
</header>

{% if erro %}
<div class="alerta alerta-erro" role="alert">
    <strong>Não foi possível enviar o reporte.</strong> {{ erro }}
</div>
{% endif %}

<form class="painel formulario" method="post" enctype="multipart/form-data"
      action="{{ url_for('reportes.criar') }}">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <div class="campo">
        <label for="localizacao">Localização</label>
        <input id="localizacao" name="localizacao" maxlength="200" required
               value="{{ dados.get('localizacao', '') }}"
               placeholder="Ex.: garagem, bloco A, vaga 12">
    </div>
    <div class="campo">
        <label for="descricao">Descrição</label>
        <textarea id="descricao" name="descricao" rows="6" minlength="20"
                  required>{{ dados.get('descricao', '') }}</textarea>
        <small>Informe ao menos 20 caracteres.</small>
    </div>
    <div class="campo">
        <label for="fotos">Fotos</label>
        <input id="fotos" name="fotos[]" type="file" multiple required
               accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp">
        <small>Selecione de 1 a {{ maximo_fotos }} fotos JPEG, PNG ou WebP,
            com até {{ maximo_foto_mib }} MiB cada. Após erro, selecione-as novamente.</small>
    </div>
    <div class="acoes-formulario">
        <a class="botao botao-secundario" href="{{ url_for('principal.inicio') }}">Cancelar</a>
        <button class="botao" type="submit">Enviar reporte</button>
    </div>
</form>
{% endblock %}
```

### Etapa 2.3 — Implementar confirmação completa

Substituir integralmente `Manutencoes/condominio/templates/reportes/confirmacao.html` por:

```html
{% extends "base.html" %}
{% block titulo %}Reporte enviado{% endblock %}
{% block conteudo %}
<section class="painel confirmacao" aria-labelledby="titulo-confirmacao">
    <p class="sobrelinha">Reporte recebido</p>
    <h1 id="titulo-confirmacao">Reporte enviado com sucesso</h1>
    <p>Guarde o protocolo para identificar este envio:</p>
    <p class="protocolo"><strong>{{ protocolo }}</strong></p>
    <div class="acoes-formulario">
        <a class="botao botao-secundario" href="{{ url_for('principal.inicio') }}">Voltar ao início</a>
        <a class="botao" href="{{ url_for('reportes.criar_formulario') }}">Enviar outro reporte</a>
    </div>
</section>
{% endblock %}
```

### Etapa 2.4 — Testar recuperação, autorização e atomicidade já existente

Adicionar testes HTTP para:

- GET por morador contém `multipart/form-data`, `multiple`, formatos, limites e CSRF;
- GET/POST por gestor retorna 403, inclusive formulário inválido;
- localização/descrição/foto ausente retorna 400 no mesmo formulário;
- textos são preservados e arquivos não são repopulados;
- sucesso redireciona e confirmação mostra o protocolo somente ao mesmo ator;
- 413 exibe mensagem global clara.

Os testes da Facade/storage já cobrem compensação; manter e ampliar apenas se necessário para falha no segundo arquivo e falha de commit.

### Atendimento da US20

| AC | Onde é atendida |
|---|---|
| AC 20.1 | **Já resolvida no servidor:** `Chamado` exige localização, descrição ≥20 e foto; Facade exige 1–5. **View proposta:** `required`, `minlength=20`, file obrigatório. |
| AC 20.2 | **Já resolvida:** `ArmazenamentoLocal` detecta bytes; política aceita JPEG/PNG/WebP, 10 MiB; Facade limita quantidade. **View:** `accept`, `multiple` e texto de limites. |
| AC 20.3 | **Já resolvida:** `Chamado.gerar_protocolo()` usa UUID, banco possui unique, Controller vincula confirmação ao ator. **View proposta:** destaque explícito do protocolo. |
| Falha parcial | **Já resolvida:** UoW faz rollback e Facade remove, em ordem reversa, todas as fotos salvas. Nenhuma alteração visual pode substituir essa compensação. |

## Parte 3 — US21: voto e resultado do morador

### Etapa 3.1 — Expor a opção já votada

Modificar `Manutencoes/condominio/aplicacao/dtos.py`:

```python
@dataclass(frozen=True, slots=True)
class VotacaoDetalhe:
    id_votacao: int
    data_inicio: datetime
    data_fim: datetime
    status: StatusVotacao
    opcoes: tuple[OpcaoVotacaoResumo, ...]
    resultado: Mapping[int, int] | None
    id_opcao_votada: int | None
```

Modificar os trechos correspondentes em `Manutencoes/condominio/aplicacao/controlador_condominio.py`:

```python
def detalhar_votacao(self, id_votacao: int, ator: Ator) -> VotacaoDetalhe:
    agora = self._agora()
    with self._fabrica_uow() as uow:
        usuario = self._obter_usuario_autorizado(uow, ator)
        votacao = uow.votacoes.buscar_por_id(id_votacao)
        manutencoes = uow.manutencoes.buscar_por_ids(
            tuple(item.id_manutencao for item in votacao.opcoes)
        )
    titulos = {item.id_manutencao: item.titulo for item in manutencoes}
    id_opcao_votada = next(
        (
            voto.id_opcao
            for voto in votacao.votos
            if usuario.papel == "MORADOR"
            and voto.id_morador == usuario.id_usuario
        ),
        None,
    )
    return self._votacao_detalhe(
        votacao,
        agora,
        titulos,
        id_opcao_votada=id_opcao_votada,
    )

@classmethod
def _votacao_detalhe(
    cls,
    votacao: Votacao,
    agora: datetime,
    titulos_manutencao: Mapping[int, str],
    *,
    id_opcao_votada: int | None = None,
) -> VotacaoDetalhe:
    status = votacao.status(agora)
    resultado = (
        MappingProxyType(dict(votacao.computar_resultado(agora)))
        if status is StatusVotacao.ENCERRADA
        else None
    )
    return VotacaoDetalhe(
        id_votacao=cls._id_persistido(votacao.id_votacao, "votação"),
        data_inicio=votacao.data_inicio,
        data_fim=votacao.data_fim,
        status=status,
        opcoes=tuple(
            OpcaoVotacaoResumo(
                id_opcao=cls._id_persistido(item.id_opcao, "opção"),
                id_manutencao=item.id_manutencao,
                titulo_manutencao=titulos_manutencao[item.id_manutencao],
            )
            for item in votacao.opcoes
        ),
        resultado=resultado,
        id_opcao_votada=id_opcao_votada,
    )
```

A chamada existente em `levantar_votacao_prioridade()` continua válida porque o novo argumento tem default `None`.

### Etapa 3.2 — Integrar GET/POST ao mesmo contexto

Modificar `Manutencoes/condominio/apresentacao/controllers/votacoes.py`, acrescentando `ConflitoErro` ao import e substituindo GET/POST de detalhe/voto:

```python
from condominio.dominio import ConflitoErro, ValidacaoErro


def _contexto_detalhe_votacao(
    id_votacao: int,
    ator: Ator,
    *,
    erro_voto: str | None = None,
) -> dict[str, object]:
    return {
        "votacao": obter_controlador().detalhar_votacao(id_votacao, ator),
        "erro_voto": erro_voto,
    }


@votacoes_bp.get("/votacoes/<int:id_votacao>")
def detalhar(id_votacao: int) -> str:
    ator = obter_ator_atual()
    return render_template(
        "votacoes/detalhar.html",
        **_contexto_detalhe_votacao(id_votacao, ator),
    )


@votacoes_bp.post("/votacoes/<int:id_votacao>/votos")
def votar(id_votacao: int):
    ator = obter_ator_atual()
    controlador = obter_controlador()
    controlador.validar_acesso_morador(ator)
    try:
        id_opcao = inteiro_formulario(request.form.get("opcao_id"), "Opção")
        controlador.registrar_voto(id_votacao, id_opcao, ator)
    except ValidacaoErro as erro:
        return render_template(
            "votacoes/detalhar.html",
            **_contexto_detalhe_votacao(
                id_votacao, ator, erro_voto=str(erro)
            ),
        ), 400
    except ConflitoErro as erro:
        return render_template(
            "votacoes/detalhar.html",
            **_contexto_detalhe_votacao(
                id_votacao, ator, erro_voto=str(erro)
            ),
        ), 409
    flash("Voto registrado com sucesso.", "sucesso")
    return redirect(url_for("votacoes.detalhar", id_votacao=id_votacao))
```

Não capturar `PermissaoErro` ou `NaoEncontradoErro`. Eles continuam retornando 403/404 pelos handlers globais.

### Etapa 3.3 — Implementar detalhe completo com voto e resultado

Substituir integralmente `Manutencoes/condominio/templates/votacoes/detalhar.html` por:

```html
{% extends "base.html" %}
{% block titulo %}Votação #{{ votacao.id_votacao }}{% endblock %}
{% block conteudo %}
<nav class="migalhas" aria-label="Navegação estrutural">
    <a href="{{ url_for('votacoes.listar') }}">Votações</a>
    <span aria-hidden="true">/</span><span>#{{ votacao.id_votacao }}</span>
</nav>
<header class="cabecalho-pagina">
    <div>
        <p class="sobrelinha">Votação #{{ votacao.id_votacao }}</p>
        <h1>Prioridade de manutenção</h1>
        <span class="badge badge-{{ votacao.status.value|lower }}">
            {{ votacao.status.value }}
        </span>
    </div>
</header>

<section class="painel">
    <h2>Período</h2>
    <dl class="dados-detalhe">
        <div><dt>Início</dt><dd>{{ votacao.data_inicio.strftime('%d/%m/%Y %H:%M') }}</dd></div>
        <div><dt>Encerramento</dt><dd>{{ votacao.data_fim.strftime('%d/%m/%Y %H:%M') }}</dd></div>
    </dl>
</section>

<section class="painel">
    <h2>Opções</h2>
    {% if erro_voto %}
    <div class="alerta alerta-erro" role="alert">
        <strong>Voto não registrado.</strong> {{ erro_voto }}
    </div>
    {% endif %}
    {% if votacao.status.value == 'ABERTA'
          and usuario_atual.papel == 'MORADOR'
          and votacao.id_opcao_votada is none %}
        <form class="formulario" method="post"
              action="{{ url_for('votacoes.votar', id_votacao=votacao.id_votacao) }}">
            <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
            <fieldset>
                <legend>Escolha uma manutenção</legend>
                <div class="lista-selecao">
                    {% for opcao in votacao.opcoes %}
                    <label class="opcao-selecao">
                        <input type="radio" name="opcao_id"
                               value="{{ opcao.id_opcao }}" required>
                        <span><strong>{{ opcao.titulo_manutencao }}</strong>
                            <small>Manutenção #{{ opcao.id_manutencao }}</small>
                        </span>
                    </label>
                    {% endfor %}
                </div>
            </fieldset>
            <button class="botao" type="submit">Registrar voto</button>
        </form>
    {% else %}
        <ol class="lista-opcoes">
            {% for opcao in votacao.opcoes %}
            <li class="{% if votacao.id_opcao_votada == opcao.id_opcao %}opcao-votada{% endif %}">
                <div><strong>{{ opcao.titulo_manutencao }}</strong>
                    <span>Manutenção #{{ opcao.id_manutencao }}</span></div>
                {% if votacao.id_opcao_votada == opcao.id_opcao %}
                    <span class="badge">Seu voto</span>
                {% endif %}
                {% if votacao.resultado is not none %}
                    <span>{{ votacao.resultado.get(opcao.id_opcao, 0) }} voto(s)</span>
                {% endif %}
            </li>
            {% endfor %}
        </ol>
    {% endif %}

    {% if votacao.status.value == 'AGENDADA' %}
        <p class="ajuda">A votação ainda não está aberta.</p>
    {% elif votacao.status.value == 'ABERTA' and votacao.id_opcao_votada is not none %}
        <p class="alerta alerta-sucesso" role="status">Seu voto já foi registrado.</p>
    {% elif votacao.resultado is not none %}
        <p class="ajuda">Resultado final consolidado.</p>
    {% endif %}
</section>
{% endblock %}
```

O bloco de resultado só acessa contagens quando `resultado is not none`, portanto uma votação vigente não vaza totais nem em campos ocultos.

### Etapa 3.4 — Ajustar CSS compartilhado

Acrescentar ao final dos componentes, antes da media query, em `Manutencoes/condominio/static/css/app.css`:

```css
.confirmacao { max-width: 42rem; margin-inline: auto; text-align: center; }
.protocolo { padding: 1rem; overflow-wrap: anywhere; border: 1px dashed var(--cor-primaria); border-radius: .45rem; background: #ecfeff; font-size: 1.15rem; letter-spacing: .03em; }
.opcao-votada { margin-inline: -.5rem; padding-inline: .5rem !important; border-radius: .45rem; background: #f0fdf4; }
```

### Etapa 3.5 — Testar estados do voto

Atualizar o fake HTTP para devolver `id_opcao_votada` e criar cenários:

```python
def test_morador_ve_formulario_apenas_em_votacao_aberta_sem_voto(self):
    self.identificar(1)
    resposta = self.cliente.get("/votacoes/2")
    self.assertIn(b'name="opcao_id"', resposta.data)
    self.assertIn(b"Registrar voto", resposta.data)
    self.assertNotIn(b"voto(s)", resposta.data)

def test_morador_que_ja_votou_nao_ve_novo_formulario(self):
    self.identificar(1)
    self.controlador.id_opcao_votada = 3
    resposta = self.cliente.get("/votacoes/2")
    self.assertNotIn(b'name="opcao_id"', resposta.data)
    self.assertIn(b"Seu voto", resposta.data)

def test_votacao_encerrada_mostra_resultado_aos_dois_papeis(self):
    self.controlador.votacao_encerrada = True
    for id_usuario in (1, 5):
        with self.subTest(id_usuario=id_usuario):
            self.identificar(id_usuario)
            resposta = self.cliente.get("/votacoes/2")
            self.assertIn(b"Resultado final consolidado", resposta.data)
            self.assertIn(b"1 voto(s)", resposta.data)
            self.assertNotIn(b"Registrar voto", resposta.data)

def test_opcao_alheia_retorna_detalhe_com_400(self):
    self.identificar(1)
    self.controlador.erro_voto = ValidacaoErro(
        "A opção não pertence à votação."
    )
    resposta = self.cliente.post("/votacoes/2/votos", data={"opcao_id": "999"})
    self.assertEqual(resposta.status_code, 400)
    self.assertIn("A opção não pertence à votação".encode(), resposta.data)
```

Nos testes da Facade, verificar que `detalhar_votacao()` devolve o ID votado para o morador correto, `None` para outro morador/gestor e resultado somente encerrado. A concorrência real permanece como teste de integração MySQL no Passo 9, pois fake em memória não prova a constraint.

### Atendimento da US21

| AC | Onde é atendida |
|---|---|
| AC 21.1 | **Já resolvida:** Facade rejeita IDs repetidos/inexistentes, domínio exige ≥2 e fim futuro, schema reforça opções distintas. Formulário de criação foi concluído no Passo 7. |
| AC 21.2 | **Já resolvida no backend:** agregado rejeita repetição e `UNIQUE(votacao_id, morador_id)` resolve concorrência. **Passo 8:** `id_opcao_votada` remove o formulário após voto. |
| AC 21.3 | **Já resolvida no backend:** estado derivado rejeita voto fora de `ABERTA`; DTO só libera resultado encerrado. **Passo 8:** template mostra resultado aos dois papéis. |
| Opção de outra votação | **Já resolvida:** Facade procura a opção dentro do agregado, domínio revalida e FK composta `(opcao_id, votacao_id)` impede inconsistência. O Controller apenas melhora o feedback. |

## Matriz complementar das ACs do Passo 7

As ACs abaixo foram fornecidas novamente, mas não devem gerar alterações no Passo 8; elas são dependências já atendidas:

| AC | Evidência atual |
|---|---|
| 17.1 | `CadastroManutencaoEntrada`, parsers e `Manutencao` exigem descrição/data; formulário do Passo 7 usa `required`. |
| 17.2 | `Manutencao.criar(... hoje=timezone do condomínio)` rejeita passado; HTML usa `min`. |
| 17.3 | `Manutencao.criar()` define `AGENDADA`; lista/detalhe exibem status. |
| Persistência por gestor | Facade autoriza gestão, repository adiciona e UoW confirma. |
| Morador não cadastra | GET/POST reautorizam na Facade; testes do Passo 7 cobrem papel. |
| Erros sem parcial | UoW/rollback e formulário 400 preservam somente textos. |
| 18.1 | Política de documentos + detector binário + schema limitam PDF/JPEG/PNG a 10 MiB. |
| 18.2 | `TipoDocumento` e select fechado limitam `ORCAMENTO`/`NOTA_FISCAL`. |
| 18.3 | FK vincula manutenção; Facade filtra/reautoriza; storage é privado. |
| Inválido sem resíduo | Storage remove temporário e Facade compensa arquivo após falha. |
| Público x interno | `detalhar_manutencao()` não entrega interno ao morador e `baixar_documento()` retorna 403 para acesso direto. US19 deve provar isso na View. |

### 8. Regras e cuidados

- Autorizar o papel antes de parsear POSTs específicos de morador, evitando que payload inválido contorne o 403.
- Nunca armazenar papel, voto ou autorização na sessão; somente `usuario_id` e confirmação efêmera do protocolo.
- Não repopular `<input type="file">`; preservar apenas localização e descrição.
- Não confiar em `accept`, MIME do navegador ou `content_length`; o storage lê os bytes e aplica a política.
- Não incluir nome físico, diretório de upload ou `nome_armazenado` em nenhum DTO/template.
- Não adicionar JavaScript obrigatório. O fluxo deve funcionar apenas com HTML/POST/PRG.
- Não calcular atraso nem alterar status de manutenção neste passo.
- Não exibir resultado parcial, nem em atributos/inputs ocultos.
- `id_opcao_votada` é informação do ator; não deve conter votos de outros moradores.
- O bloqueio visual de segundo voto é UX; agregado e unique do banco continuam obrigatórios.
- Capturar no Controller apenas erros que podem ser reexibidos com segurança. Permissão, 404 e falhas internas seguem handlers globais.
- `MAX_CONTENT_LENGTH=55 MiB` limita a requisição inteira; `MAX_PHOTO_SIZE=10 MiB` limita cada foto; `MAX_REPORT_PHOTOS=5` limita quantidade.
- A confirmação do reporte não é consulta histórica: ela é efêmera e vinculada à sessão/ator atual. Uma tela de histórico não está no escopo.

### 9. Validação da solução

#### US19

- lista vazia exibe mensagem explícita;
- lista com itens exibe título, status, data e prazo;
- morador não vê ação de cadastrar/anexar;
- detalhe apresenta descrição e somente documentos públicos;
- ID direto de documento interno retorna 403;
- nenhum job/mutação de atraso é introduzido.

#### US20

- formulário GET por morador possui labels, CSRF, multipart, `multiple`, formatos e limites;
- gestor recebe 403 em GET e POST, inclusive com dados inválidos;
- zero ou mais de cinco fotos, descrição com 19 caracteres, localização vazia e formato/tamanho inválido retornam erro claro;
- erro preserva textos e não arquivo;
- falha na segunda foto ou no commit não deixa arquivo nem registro;
- sucesso gera exatamente um chamado com fotos, redireciona e mostra protocolo;
- confirmação de outro ator/protocolo retorna 404.

#### US21

- lista vazia e estados AGENDADA/ABERTA/ENCERRADA são legíveis;
- morador sem voto vê radios somente quando aberta;
- gestor nunca vê formulário de voto;
- morador que já votou vê sua escolha e não vê novo formulário;
- POST válido aplica PRG e flash;
- opção ausente/alheia retorna 400 sem voto;
- segundo voto/encerrada retorna 409 e não altera o primeiro;
- antes do fim não há contagens; após o fim ambos os papéis veem totais, inclusive zero;
- teste de integração MySQL concorrente confirma exatamente um voto persistido.

#### Transversal

- jornada completa sem URL manual: selecionar morador → manutenção/documento → reporte/protocolo → votação/voto/resultado;
- layout responsivo em 320 px e desktop, foco visível e labels associados;
- suíte acumulada permanece verde;
- `compileall` e `git diff --check` passam;
- nenhuma alteração de schema é necessária para o Passo 8.

Critério de conclusão: todas as ACs de US19, US20 e voto/resultado da US21 são demonstráveis pela interface, com regras críticas provadas no servidor e persistência.

### 10. Referências e pendências

Referências utilizadas:

- `.plans/2026-11-30-mvp-gestao-manutencoes-condominio.md`, Passo 8, contratos, regras, testes e ACs;
- `.plans/analises/passo-7-views-sindico-us17-us18-us21.md`;
- implementação real em `dominio/`, `aplicacao/`, `apresentacao/`, `infra/`, `templates/`, `sql/` e `tests/`.

Pendências não bloqueantes:

1. Não há consulta histórica de reportes; a confirmação atual é propositalmente efêmera e suficiente para AC 20.3.
2. Não há JavaScript para pré-validar quantidade/tamanho de fotos; mensagens e validação definitiva permanecem no servidor.
3. A colisão de UUID de protocolo é protegida por unique e convertida em conflito, mas não possui retry automático. É extremamente improvável e não impede a View; retry controlado pode ser considerado no Passo 9.
4. A prova de concorrência de voto exige MySQL real e pertence ao Passo 9; testes unitários/fakes não demonstram corrida.
5. O plano cita “administrador” em alguns textos, mas o seed usa `SINDICO` e `ADMINISTRADOR`; ambos são gestão e nunca devem receber o formulário de voto/reporte.
