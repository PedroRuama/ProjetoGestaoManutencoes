# Análise de Implementação: Passo 7 — Views do síndico (US17, US18 e criação da US21)

### 1. Objetivo

Construir as Views server-side do perfil de gestão em três partes independentes e executáveis:

1. **US17:** cadastro e acompanhamento visual da manutenção criada;
2. **US18:** anexo, classificação, visibilidade e download autorizado de documentos;
3. **US21:** criação de votação com duas ou mais manutenções existentes e encerramento futuro.

Cada parte deve reutilizar as rotas, DTOs, Facade, regras de domínio e repositories já implementados, acrescentando somente os contextos que faltam para uma experiência HTML completa. Validação HTML servirá como apoio de UX; Facade/domínio/banco continuam sendo a fonte de verdade.

Esta análise também localiza todas as ACs fornecidas. US19, US20 e a parte de voto/resultado da US21 pertencem ao Passo 8; elas não serão antecipadas no Passo 7, embora suas garantias de backend já existentes sejam registradas.

### 2. Contexto atual

Os Passos 1–6 estão concluídos. Existem:

- application factory, CSRF e identidade demonstrativa baseada somente em `session["usuario_id"]`;
- `ControladorCondominio` com autorização consultada em `usuario`, UoW e DTOs imutáveis;
- Blueprints `manutencoes` e `votacoes` com rotas GET/POST, PRG e download seguro;
- parsers de datas, inteiros, checkboxes e uploads;
- handlers globais 400/401/403/404/409/413/500;
- templates contratuais mínimos, ainda sem formulários ou conteúdo completo;
- CSS apenas com base tipográfica/cabeçalho;
- 63 testes acumulados, incluindo contratos HTTP.

Fluxos já disponíveis:

| Fluxo | GET | POST/ação | Aplicação |
|---|---|---|---|
| US17 cadastro | `/sindico/manutencoes/nova` | `/sindico/manutencoes` | `validar_acesso_gestao()`, `cadastrar_manutencao()` |
| US18 detalhe/anexo | `/manutencoes/<id>` | `/sindico/manutencoes/<id>/documentos` | `detalhar_manutencao()`, `anexar_documento()` |
| US18 download | — | `/documentos/<id>/download` | `baixar_documento()` |
| US21 criação | `/sindico/votacoes/nova` | `/sindico/votacoes` | `listar_manutencoes_para_votacao()`, `levantar_votacao_prioridade()` |
| US21 confirmação | `/votacoes/<id>` | — | `detalhar_votacao()` |

Lacunas confirmadas no código atual:

1. POST inválido é tratado pela página global de erro; os dados não sensíveis não são preservados no formulário.
2. `base.html` não exibe mensagens `flash`, navegação ou usuário demonstrativo atual.
3. A View não deve confiar em papel de sessão. É necessário fornecer ao layout um `UsuarioDemonstrativo` vindo da Facade.
4. `OpcaoVotacaoResumo` expõe apenas `id_manutencao`; o detalhe não consegue mostrar o título da opção.
5. GETs de cadastro/criação não recebem data mínima coerente com o relógio/timezone injetado da Facade.
6. Templates são stubs e CSS não contempla formulários, cards, tabelas, alertas, estados vazios ou responsividade.

### 3. Solução proposta

#### Base compartilhada

Antes das três partes, ampliar contratos comuns:

- acrescentar `ControladorCondominio.obter_usuario_demonstrativo(ator)` para fornecer nome/papel persistidos;
- acrescentar `ControladorCondominio.obter_agora_condominio()` para gerar `min` de datas usando o mesmo relógio do domínio;
- registrar um context processor que disponibilize `usuario_atual` ao layout sem confiar em papel da sessão;
- acrescentar `titulo_manutencao` a `OpcaoVotacaoResumo` e carregar títulos em lote no detalhe da votação;
- alterar somente os POSTs do Passo 7 para capturar erros recuperáveis de validação, renderizar o formulário correspondente com status 400 e preservar campos não sensíveis;
- manter `PermissaoErro`, conflitos inesperados e recursos inexistentes nos handlers globais;
- nunca tentar repopular `<input type="file">`.

#### Parte 1 — US17

Substituir `manutencoes/cadastrar.html` por formulário completo com CSRF, labels, `required`, datas, ajuda contextual, valor preservado e resumo de erro. Em sucesso, manter PRG para o detalhe. O detalhe exibirá status `AGENDADA`, datas e ação de anexar documento.

#### Parte 2 — US18

Completar `manutencoes/detalhar.html` com lista de documentos, badges de tipo/visibilidade, download e formulário multipart exclusivo de gestor. O formulário aceitará somente extensões compatíveis no navegador, mas o detector binário/storage continuará decidindo no servidor. Falha de upload reexibe o detalhe e não preserva o arquivo.

#### Parte 3 — criação da US21

Substituir `votacoes/criar.html` por formulário de checkboxes com título/status/prazo de todas as manutenções existentes, mínimo visual de duas opções, `datetime-local`, CSRF e preservação de seleção. O servidor continua validando quantidade, distinção, existência e fim futuro. O detalhe da votação exibirá títulos das opções e estado derivado.

### 4. Funções e componentes envolvidos

#### `obter_usuario_demonstrativo()` — proposta

- **Localização:** `condominio/aplicacao/controlador_condominio.py`.
- **Entrada:** `Ator` obtido da sessão.
- **Processamento:** consulta `uow.usuarios.buscar_por_id()`, reutiliza `_obter_usuario_autorizado()` e converte para `UsuarioDemonstrativo`.
- **Saída:** ID, nome e papel persistidos.
- **Uso:** context processor e navegação condicional.
- **Regra:** a View pode ocultar ações para UX, mas os métodos da Facade continuam reautorizando toda operação.

#### `obter_agora_condominio()` — proposta

- **Localização:** `condominio/aplicacao/controlador_condominio.py`.
- **Entrada:** nenhuma.
- **Processamento:** chama `_agora()` uma vez e converte para `_timezone`.
- **Saída:** `datetime` aware local.
- **Uso:** `data_minima` de US17 e `data_hora_minima` de US21.

#### `injetar_identidade_demonstrativa()` — proposta

- **Localização:** `condominio/__init__.py` ou `apresentacao/identidade.py`, registrado pela factory.
- **Entrada:** sessão atual.
- **Processamento:** se não há ID retorna `None`; se existe, cria `Ator` e chama a Facade; identidade inválida é removida.
- **Saída:** `{"usuario_atual": UsuarioDemonstrativo | None}`.
- **Uso:** `base.html` exibe nome, papel e links de gestão.

#### `cadastrar()` — modificar para US17

- **Localização:** `apresentacao/controllers/manutencoes.py`.
- **Entrada:** `titulo`, `tipo`, `data_prevista`, `descricao`, `prazo_estimado` e CSRF.
- **Processamento:** mantém parsers/DTO/Facade atuais; captura apenas `ValidacaoErro`; revalida acesso de gestão e renderiza `cadastrar.html` com `dados`, `erro`, `data_minima`, status 400.
- **Sucesso:** flash + redirect ao detalhe.
- **Regra:** nenhum INSERT parcial; a UoW da Facade faz rollback.

#### `anexar_documento()` — modificar para US18

- **Localização:** `apresentacao/controllers/manutencoes.py`.
- **Entrada:** `arquivo`, `tipo_documento`, `publico`, CSRF e ID da manutenção pela URL.
- **Processamento:** mantém `TipoDocumento`, `ArquivoEntrada` e Facade; em `ValidacaoErro`, recarrega detalhe autorizado e renderiza com `erro_documento` e valores de metadados.
- **Sucesso:** flash + redirect ao detalhe.
- **Regra:** arquivo nunca é repopulado nem exposto; compensação já é responsabilidade da Facade.

#### `criar()` — modificar para US21

- **Localização:** `apresentacao/controllers/votacoes.py`.
- **Entrada:** `manutencao_ids[]`, `data_fim`, CSRF.
- **Processamento:** mantém parser/DTO/Facade; em `ValidacaoErro` ou ausência de manutenção selecionada, recarrega todas as manutenções elegíveis e renderiza com IDs selecionados e data preservada.
- **Sucesso:** flash + redirect ao detalhe.
- **Regras:** qualquer manutenção existente é elegível; no mínimo duas distintas; fim futuro.

#### `_votacao_detalhe()` — modificar

- **Localização:** `aplicacao/controlador_condominio.py`.
- **Processamento:** buscar manutenções das opções em uma consulta por IDs, criar mapa `id → título` e preencher `OpcaoVotacaoResumo.titulo_manutencao`.
- **Regra de desempenho:** não chamar `buscar_por_id()` dentro de loop.

#### Templates e CSS

- `base.html`: navegação, identidade, mensagens flash e landmarks.
- `manutencoes/cadastrar.html`: formulário US17.
- `manutencoes/detalhar.html`: dados e formulário US18.
- `manutencoes/listar.html`: cronograma compartilhado e estado vazio; necessário para o síndico navegar sem URL manual e já prepara US19.
- `votacoes/criar.html`: formulário de criação US21.
- `votacoes/detalhar.html`: confirmação/estado/opções; o voto do morador continua para o Passo 8.
- `app.css`: componentes responsivos, foco visível, alertas, formulário, tabela/cards e badges.

### 5. Arquivos envolvidos

| Operação | Caminho | Situação atual | Responsabilidade no Passo 7 | Parte |
|---|---|---|---|---|
| MODIFICAR | `Manutencoes/condominio/aplicacao/dtos.py` | implementado | título da manutenção em opção de votação | US21 |
| MODIFICAR | `Manutencoes/condominio/aplicacao/controlador_condominio.py` | implementado | identidade para layout, relógio local e títulos em lote | comum/US21 |
| MODIFICAR | `Manutencoes/condominio/apresentacao/controllers/manutencoes.py` | implementado | contextos de formulário e recuperação de validação | US17/US18 |
| MODIFICAR | `Manutencoes/condominio/apresentacao/controllers/votacoes.py` | implementado | contexto, preservação e recuperação de validação | US21 |
| MODIFICAR | `Manutencoes/condominio/apresentacao/identidade.py` | implementado | context processor seguro para usuário persistido | comum |
| MODIFICAR | `Manutencoes/condominio/__init__.py` | implementado | registrar context processor, se definido fora do Blueprint | comum |
| MODIFICAR | `Manutencoes/condominio/templates/base.html` | base mínima | navegação, identidade, flash e acessibilidade | comum |
| MODIFICAR | `Manutencoes/condominio/templates/manutencoes/listar.html` | stub | cronograma, ações de gestão e estado vazio | US17/US19 compartilhada |
| MODIFICAR | `Manutencoes/condominio/templates/manutencoes/cadastrar.html` | stub | formulário completo | US17 |
| MODIFICAR | `Manutencoes/condominio/templates/manutencoes/detalhar.html` | stub | detalhe e anexo | US17/US18 |
| MODIFICAR | `Manutencoes/condominio/templates/votacoes/criar.html` | stub | seleção múltipla e fim | US21 |
| MODIFICAR | `Manutencoes/condominio/templates/votacoes/detalhar.html` | stub | confirmação, opções e estado | US21 |
| MODIFICAR | `Manutencoes/condominio/static/css/app.css` | CSS mínimo | sistema visual responsivo e acessível | comum |
| MODIFICAR | `Manutencoes/tests/apresentacao/test_rotas.py` | contratos HTTP | renderização, preservação, CSRF, papéis e PRG | todas |
| REUTILIZAR | `dominio/entidades/{manutencao,documento,votacao}.py` | concluído | invariantes AC17/18/21 | todas |
| REUTILIZAR | `infra/armazenamento/` e `infra/banco/` | concluído | inspeção de arquivo e persistência transacional | US17/18/21 |

Nenhum arquivo JavaScript é necessário. A exigência de duas opções será comunicada no HTML e validada definitivamente no servidor.

### 6. diagrama de implementação

```mermaid
flowchart TD
    N[base.html\nnavegação + flash + identidade]
    N --> U17[US17\ncadastrar.html]
    N --> U18[US18\ndetalhar.html + anexo]
    N --> U21[US21\nvotacoes/criar.html]

    U17 -->|POST + CSRF| CM[manutencoes.cadastrar]
    CM -->|DTO| F[ControladorCondominio]
    U18 -->|multipart + CSRF| AD[manutencoes.anexar_documento]
    AD -->|DTO + stream| F
    U21 -->|IDs + datetime-local + CSRF| CV[votacoes.criar]
    CV -->|DTO| F

    F --> D[Domínio]
    F --> U[UoW + Repositories]
    F --> S[Storage privado]
    F -->|DTO de saída| R[Redirect / detalhe]

    CM -->|ValidacaoErro| U17
    AD -->|ValidacaoErro| U18
    CV -->|ValidacaoErro| U21
```

### 7. Passo a passo de implementação

## Parte 1 — US17: cadastro de manutenção

### Etapa 1.1 — Expor identidade e data local confiáveis

Adicionar à Facade:

```python
def obter_usuario_demonstrativo(self, ator: Ator) -> UsuarioDemonstrativo:
    with self._fabrica_uow() as uow:
        usuario = self._obter_usuario_autorizado(uow, ator)
    return UsuarioDemonstrativo(
        id_usuario=usuario.id_usuario,
        nome=usuario.nome,
        papel=usuario.papel,
    )

def obter_agora_condominio(self) -> datetime:
    return self._agora().astimezone(self._timezone)
```

Context processor proposto em `identidade.py`:

```python
def contexto_identidade() -> dict[str, UsuarioDemonstrativo | None]:
    id_usuario = session.get(CHAVE_USUARIO)
    if id_usuario is None:
        return {"usuario_atual": None}
    try:
        ator = Ator(int(id_usuario))
        usuario = obter_controlador().obter_usuario_demonstrativo(ator)
    except (TypeError, ValueError, ValidacaoErro, NaoEncontradoErro, PermissaoErro):
        session.pop(CHAVE_USUARIO, None)
        return {"usuario_atual": None}
    return {"usuario_atual": usuario}
```

Registrar na factory:

```python
app.context_processor(contexto_identidade)
```

### Etapa 1.2 — Completar Controller de cadastro com recuperação de erro

Código proposto para substituir as funções GET/POST correspondentes:

```python
def _contexto_cadastro(
    *, dados: Mapping[str, str] | None = None, erro: str | None = None
) -> dict[str, object]:
    agora = obter_controlador().obter_agora_condominio()
    return {
        "dados": dados or {},
        "erro": erro,
        "data_minima": agora.date().isoformat(),
    }


@manutencoes_bp.get("/sindico/manutencoes/nova")
def cadastrar_formulario() -> str:
    obter_controlador().validar_acesso_gestao(obter_ator_atual())
    return render_template("manutencoes/cadastrar.html", **_contexto_cadastro())


@manutencoes_bp.post("/sindico/manutencoes")
def cadastrar():
    ator = obter_ator_atual()
    dados = {
        "titulo": request.form.get("titulo", ""),
        "tipo": request.form.get("tipo", ""),
        "data_prevista": request.form.get("data_prevista", ""),
        "descricao": request.form.get("descricao", ""),
        "prazo_estimado": request.form.get("prazo_estimado", ""),
    }
    try:
        entrada = CadastroManutencaoEntrada(
            titulo=texto_formulario(dados["titulo"], "Título"),
            tipo=texto_formulario(dados["tipo"], "Tipo"),
            data_prevista=data_formulario(dados["data_prevista"], "Data prevista"),
            descricao=texto_formulario(dados["descricao"], "Descrição"),
            prazo_estimado=data_formulario(
                dados["prazo_estimado"], "Prazo estimado"
            ),
        )
        manutencao = obter_controlador().cadastrar_manutencao(entrada, ator)
    except ValidacaoErro as erro:
        obter_controlador().validar_acesso_gestao(ator)
        return render_template(
            "manutencoes/cadastrar.html",
            **_contexto_cadastro(dados=dados, erro=str(erro)),
        ), 400
    flash("Manutenção cadastrada com sucesso.", "sucesso")
    return redirect(
        url_for("manutencoes.detalhar", id_manutencao=manutencao.id_manutencao)
    )
```

### Etapa 1.3 — Implementar formulário US17 completo

Conteúdo completo proposto para `manutencoes/cadastrar.html`:

```html
{% extends "base.html" %}
{% block titulo %}Cadastrar manutenção{% endblock %}
{% block conteudo %}
<nav class="migalhas" aria-label="Navegação estrutural">
  <a href="{{ url_for('manutencoes.listar') }}">Manutenções</a>
  <span aria-hidden="true">/</span><span>Nova manutenção</span>
</nav>
<header class="cabecalho-pagina">
  <div><p class="sobrelinha">US17</p><h1>Cadastrar manutenção</h1>
  <p>Inclua a atividade no cronograma do condomínio.</p></div>
</header>
{% if erro %}<div class="alerta alerta-erro" role="alert"><strong>Não foi possível cadastrar.</strong> {{ erro }}</div>{% endif %}
<form class="painel formulario" method="post" action="{{ url_for('manutencoes.cadastrar') }}">
  <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
  <div class="campo"><label for="titulo">Título</label>
    <input id="titulo" name="titulo" maxlength="160" required value="{{ dados.get('titulo', '') }}" autocomplete="off">
  </div>
  <div class="campo"><label for="tipo">Tipo</label>
    <input id="tipo" name="tipo" maxlength="80" required value="{{ dados.get('tipo', '') }}" autocomplete="off">
  </div>
  <div class="grade-formulario">
    <div class="campo"><label for="data_prevista">Data prevista</label>
      <input id="data_prevista" name="data_prevista" type="date" min="{{ data_minima }}" required value="{{ dados.get('data_prevista', '') }}">
      <small>Não pode ser anterior a {{ data_minima|replace('-', '/') }}.</small>
    </div>
    <div class="campo"><label for="prazo_estimado">Prazo final estimado</label>
      <input id="prazo_estimado" name="prazo_estimado" type="date" min="{{ data_minima }}" required value="{{ dados.get('prazo_estimado', '') }}">
      <small>Deve ser igual ou posterior à data prevista.</small>
    </div>
  </div>
  <div class="campo"><label for="descricao">Descrição do serviço</label>
    <textarea id="descricao" name="descricao" rows="6" required>{{ dados.get('descricao', '') }}</textarea>
  </div>
  <div class="acoes-formulario">
    <a class="botao botao-secundario" href="{{ url_for('manutencoes.listar') }}">Cancelar</a>
    <button class="botao" type="submit">Cadastrar manutenção</button>
  </div>
</form>
{% endblock %}
```

### Etapa 1.4 — Implementar cronograma navegável

Conteúdo completo proposto para `manutencoes/listar.html`:

```html
{% extends "base.html" %}
{% block titulo %}Cronograma de manutenções{% endblock %}
{% block conteudo %}
<header class="cabecalho-pagina"><div><p class="sobrelinha">Cronograma</p>
  <h1>Manutenções</h1><p>Acompanhe status, realização e prazo final.</p></div>
  {% if usuario_atual and usuario_atual.papel in ['SINDICO', 'ADMINISTRADOR'] %}
  <a class="botao" href="{{ url_for('manutencoes.cadastrar_formulario') }}">Nova manutenção</a>{% endif %}
</header>
{% if manutencoes %}
<div class="grade-cartoes">
  {% for item in manutencoes %}
  <article class="cartao"><div class="cartao-topo">
    <span class="badge badge-{{ item.status.value|lower }}">{{ item.status.value|replace('_', ' ') }}</span>
    <span>#{{ item.id_manutencao }}</span></div>
    <h2><a href="{{ url_for('manutencoes.detalhar', id_manutencao=item.id_manutencao) }}">{{ item.titulo }}</a></h2>
    <dl class="dados-resumo"><div><dt>Prevista</dt><dd>{{ item.data_prevista.strftime('%d/%m/%Y') }}</dd></div>
    <div><dt>Prazo</dt><dd>{{ item.prazo_estimado.strftime('%d/%m/%Y') }}</dd></div></dl>
  </article>{% endfor %}
</div>
{% else %}<section class="estado-vazio"><h2>Nenhuma manutenção em acompanhamento</h2>
<p>Quando houver atividades agendadas, em andamento ou atrasadas, elas aparecerão aqui.</p>
{% if usuario_atual and usuario_atual.papel in ['SINDICO', 'ADMINISTRADOR'] %}<a class="botao" href="{{ url_for('manutencoes.cadastrar_formulario') }}">Cadastrar primeira manutenção</a>{% endif %}</section>{% endif %}
{% endblock %}
```

### Como a Parte 1 cumpre US17

| AC | Situação e ponto de atendimento |
|---|---|
| AC 17.1 | **Já resolvida no servidor:** `Manutencao` exige descrição/data e Controller faz parsing. **View:** `required` em descrição e data. |
| AC 17.2 | **Já resolvida:** `Manutencao.criar(..., hoje=timezone do condomínio)` rejeita passado. **View:** `min=data_minima` melhora UX. |
| AC 17.3 | **Já resolvida:** `Manutencao.criar()` define `StatusManutencao.AGENDADA`. Detalhe/lista exibirão o badge. |
| Persistência por gestor | **Já resolvida:** Facade autoriza e `uow.manutencoes.adicionar()` + `commit()`. View oferece fluxo navegável. |
| Morador bloqueado | **Já resolvida:** GET chama `validar_acesso_gestao()` e POST reautoriza em `cadastrar_manutencao()`. Link oculto é apenas UX. |
| Erro claro/sem parcial | **Sem parcial já resolvido:** UoW rollback. **Passo 7:** captura `ValidacaoErro`, mostra alerta e preserva campos. |

## Parte 2 — US18: anexo e consulta de documentos

### Etapa 2.1 — Recuperar validação de upload no detalhe

Código proposto para o POST:

```python
@manutencoes_bp.post("/sindico/manutencoes/<int:id_manutencao>/documentos")
def anexar_documento(id_manutencao: int):
    ator = obter_ator_atual()
    dados_documento = {
        "tipo_documento": request.form.get("tipo_documento", ""),
        "publico": checkbox_formulario(request.form.get("publico")),
    }
    try:
        try:
            tipo = TipoDocumento(dados_documento["tipo_documento"])
        except ValueError as erro:
            raise ValidacaoErro(
                "Tipo do documento deve ser ORCAMENTO ou NOTA_FISCAL."
            ) from erro
        entrada = AnexoDocumentoEntrada(
            tipo_documento=tipo,
            arquivo=arquivo_formulario(request.files.get("arquivo"), "Arquivo"),
            publico=dados_documento["publico"],
        )
        obter_controlador().anexar_documento(id_manutencao, entrada, ator)
    except ValidacaoErro as erro:
        manutencao = obter_controlador().detalhar_manutencao(id_manutencao, ator)
        return render_template(
            "manutencoes/detalhar.html",
            manutencao=manutencao,
            erro_documento=str(erro),
            dados_documento=dados_documento,
        ), 400
    flash("Documento anexado com sucesso.", "sucesso")
    return redirect(url_for("manutencoes.detalhar", id_manutencao=id_manutencao))
```

O GET `detalhar()` deve passar defaults:

```python
return render_template(
    "manutencoes/detalhar.html",
    manutencao=manutencao,
    erro_documento=None,
    dados_documento={},
)
```

### Etapa 2.2 — Implementar detalhe e formulário multipart completos

Conteúdo proposto para `manutencoes/detalhar.html`:

```html
{% extends "base.html" %}
{% block titulo %}{{ manutencao.titulo }}{% endblock %}
{% block conteudo %}
<nav class="migalhas" aria-label="Navegação estrutural"><a href="{{ url_for('manutencoes.listar') }}">Manutenções</a><span aria-hidden="true">/</span><span>{{ manutencao.titulo }}</span></nav>
<header class="cabecalho-pagina"><div><p class="sobrelinha">Manutenção #{{ manutencao.id_manutencao }}</p><h1>{{ manutencao.titulo }}</h1>
<span class="badge badge-{{ manutencao.status.value|lower }}">{{ manutencao.status.value|replace('_', ' ') }}</span></div></header>
<section class="painel"><h2>Dados do cronograma</h2><dl class="dados-detalhe">
<div><dt>Tipo</dt><dd>{{ manutencao.tipo }}</dd></div><div><dt>Data prevista</dt><dd>{{ manutencao.data_prevista.strftime('%d/%m/%Y') }}</dd></div>
<div><dt>Prazo final</dt><dd>{{ manutencao.prazo_estimado.strftime('%d/%m/%Y') }}</dd></div><div class="linha-completa"><dt>Descrição</dt><dd>{{ manutencao.descricao }}</dd></div></dl></section>
<section class="painel"><div class="titulo-secao"><h2>Documentos</h2><span>{{ manutencao.documentos|length }} arquivo(s)</span></div>
{% if manutencao.documentos %}<ul class="lista-documentos">{% for documento in manutencao.documentos %}<li><div><strong>{{ documento.nome_original }}</strong>
<span>{{ 'Orçamento' if documento.tipo_documento.value == 'ORCAMENTO' else 'Nota fiscal' }} · {{ (documento.tamanho_bytes / 1048576)|round(2) }} MiB</span></div>
<div class="acoes-inline"><span class="badge">{{ 'Público' if documento.publico else 'Interno' }}</span>
<a class="botao botao-secundario" href="{{ url_for('manutencoes.baixar_documento', id_documento=documento.id_documento) }}">Baixar</a></div></li>{% endfor %}</ul>
{% else %}<p class="estado-inline">Nenhum documento anexado.</p>{% endif %}</section>
{% if usuario_atual and usuario_atual.papel in ['SINDICO', 'ADMINISTRADOR'] %}
<section class="painel"><h2>Anexar documento</h2><p>PDF, JPG/JPEG ou PNG, até 10 MiB.</p>
{% if erro_documento %}<div class="alerta alerta-erro" role="alert"><strong>Arquivo não anexado.</strong> {{ erro_documento }}</div>{% endif %}
<form class="formulario" method="post" enctype="multipart/form-data" action="{{ url_for('manutencoes.anexar_documento', id_manutencao=manutencao.id_manutencao) }}">
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><div class="campo"><label for="tipo_documento">Classificação</label>
<select id="tipo_documento" name="tipo_documento" required><option value="">Selecione</option><option value="ORCAMENTO" {% if dados_documento.get('tipo_documento') == 'ORCAMENTO' %}selected{% endif %}>Orçamento</option><option value="NOTA_FISCAL" {% if dados_documento.get('tipo_documento') == 'NOTA_FISCAL' %}selected{% endif %}>Nota fiscal</option></select></div>
<div class="campo"><label for="arquivo">Arquivo</label><input id="arquivo" name="arquivo" type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" required><small>O conteúdo será verificado no servidor. Selecione novamente após um erro.</small></div>
<label class="campo-checkbox"><input name="publico" type="checkbox" value="on" {% if dados_documento.get('publico', True) %}checked{% endif %}><span>Disponibilizar aos moradores</span></label>
<button class="botao" type="submit">Anexar documento</button></form></section>{% endif %}
{% endblock %}
```

### Como a Parte 2 cumpre US18

| AC | Situação e ponto de atendimento |
|---|---|
| AC 18.1 | **Já resolvida:** `ArmazenamentoLocal` detecta bytes e política limita PDF/JPEG/PNG a 10 MiB; schema reforça metadados. **View:** `accept` e texto do limite. |
| AC 18.2 | **Já resolvida:** `TipoDocumento` + parser rejeitam outros valores. **View:** select fechado com duas opções. |
| AC 18.3 | **Já resolvida:** FK/repository vinculam por manutenção; `baixar_documento()` reautoriza. **View:** lista e link usam somente IDs públicos. |
| Inválido sem resíduo | **Já resolvida:** storage limpa temporário e Facade compensa após salvamento. **Passo 7:** erro aparece no próprio detalhe. |
| Público x interno | **Já resolvida:** `detalhar_manutencao()` filtra e download nega interno a morador. **View:** gestor vê badge e controla checkbox. A prova visual do morador pertence ao Passo 8. |

## Parte 3 — US21: criação de votação

### Etapa 3.1 — Enriquecer opções para exibição

Alteração proposta em `dtos.py`:

```python
@dataclass(frozen=True, slots=True)
class OpcaoVotacaoResumo:
    id_opcao: int
    id_manutencao: int
    titulo_manutencao: str
```

No detalhe, ainda dentro da mesma UoW, buscar em lote:

```python
def detalhar_votacao(self, id_votacao: int, ator: Ator) -> VotacaoDetalhe:
    agora = self._agora()
    with self._fabrica_uow() as uow:
        self._obter_usuario_autorizado(uow, ator)
        votacao = uow.votacoes.buscar_por_id(id_votacao)
        manutencoes = uow.manutencoes.buscar_por_ids(
            tuple(item.id_manutencao for item in votacao.opcoes)
        )
    titulos = {item.id_manutencao: item.titulo for item in manutencoes}
    return self._votacao_detalhe(votacao, agora, titulos)
```

Adaptar `_votacao_detalhe()` para receber `Mapping[int, str]` e preencher `titulo_manutencao`. Na criação, reutilizar as manutenções já buscadas para montar o mesmo mapa, evitando nova consulta.

### Etapa 3.2 — Recuperar validação e preservar seleção

Código proposto para GET/POST:

```python
def _contexto_criacao_votacao(
    ator: Ator,
    *,
    selecionadas: set[int] | None = None,
    data_fim: str = "",
    erro: str | None = None,
) -> dict[str, object]:
    controlador = obter_controlador()
    agora = controlador.obter_agora_condominio()
    return {
        "manutencoes": controlador.listar_manutencoes_para_votacao(ator),
        "selecionadas": selecionadas or set(),
        "data_fim": data_fim,
        "data_hora_minima": agora.strftime("%Y-%m-%dT%H:%M"),
        "erro": erro,
    }


@votacoes_bp.get("/sindico/votacoes/nova")
def criar_formulario() -> str:
    ator = obter_ator_atual()
    return render_template("votacoes/criar.html", **_contexto_criacao_votacao(ator))


@votacoes_bp.post("/sindico/votacoes")
def criar():
    ator = obter_ator_atual()
    ids_brutos = request.form.getlist("manutencao_ids[]")
    data_fim = request.form.get("data_fim", "")
    selecionadas: set[int] = set()
    try:
        ids = tuple(inteiro_formulario(item, "Manutenção") for item in ids_brutos)
        selecionadas = set(ids)
        entrada = VotacaoPrioridadeEntrada(
            ids_manutencao=ids,
            data_fim=datetime_formulario(data_fim, "Data final"),
        )
        votacao = obter_controlador().levantar_votacao_prioridade(entrada, ator)
    except ValidacaoErro as erro:
        return render_template(
            "votacoes/criar.html",
            **_contexto_criacao_votacao(
                ator, selecionadas=selecionadas, data_fim=data_fim, erro=str(erro)
            ),
        ), 400
    flash("Votação criada com sucesso.", "sucesso")
    return redirect(url_for("votacoes.detalhar", id_votacao=votacao.id_votacao))
```

### Etapa 3.3 — Implementar formulário de criação completo

Conteúdo proposto para `votacoes/criar.html`:

```html
{% extends "base.html" %}
{% block titulo %}Criar votação{% endblock %}
{% block conteudo %}
<nav class="migalhas" aria-label="Navegação estrutural"><a href="{{ url_for('votacoes.listar') }}">Votações</a><span aria-hidden="true">/</span><span>Nova votação</span></nav>
<header class="cabecalho-pagina"><div><p class="sobrelinha">US21</p><h1>Criar votação de prioridade</h1><p>Selecione ao menos duas manutenções e defina o encerramento.</p></div></header>
{% if erro %}<div class="alerta alerta-erro" role="alert"><strong>Não foi possível criar.</strong> {{ erro }}</div>{% endif %}
<form class="painel formulario" method="post" action="{{ url_for('votacoes.criar') }}">
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
<fieldset><legend>Manutenções candidatas</legend><p class="ajuda">Qualquer manutenção existente pode participar.</p>
{% if manutencoes %}<div class="lista-selecao">{% for item in manutencoes %}<label class="opcao-selecao">
<input type="checkbox" name="manutencao_ids[]" value="{{ item.id_manutencao }}" {% if item.id_manutencao in selecionadas %}checked{% endif %}>
<span><strong>{{ item.titulo }}</strong><small>#{{ item.id_manutencao }} · {{ item.status.value|replace('_', ' ') }} · prazo {{ item.prazo_estimado.strftime('%d/%m/%Y') }}</small></span></label>{% endfor %}</div>
{% else %}<div class="estado-vazio"><h2>Não há manutenções cadastradas</h2><p>Cadastre pelo menos duas manutenções antes de abrir uma votação.</p><a class="botao" href="{{ url_for('manutencoes.cadastrar_formulario') }}">Cadastrar manutenção</a></div>{% endif %}</fieldset>
<div class="campo"><label for="data_fim">Encerramento</label><input id="data_fim" name="data_fim" type="datetime-local" min="{{ data_hora_minima }}" required value="{{ data_fim }}"><small>Horário do condomínio; deve estar no futuro.</small></div>
<div class="acoes-formulario"><a class="botao botao-secundario" href="{{ url_for('votacoes.listar') }}">Cancelar</a><button class="botao" type="submit" {% if manutencoes|length < 2 %}disabled{% endif %}>Criar votação</button></div></form>
{% endblock %}
```

### Etapa 3.4 — Implementar confirmação/detalhe do gestor

Conteúdo proposto para `votacoes/detalhar.html`:

```html
{% extends "base.html" %}
{% block titulo %}Votação #{{ votacao.id_votacao }}{% endblock %}
{% block conteudo %}
<nav class="migalhas" aria-label="Navegação estrutural"><a href="{{ url_for('votacoes.listar') }}">Votações</a><span aria-hidden="true">/</span><span>#{{ votacao.id_votacao }}</span></nav>
<header class="cabecalho-pagina"><div><p class="sobrelinha">Votação #{{ votacao.id_votacao }}</p><h1>Prioridade de manutenção</h1>
<span class="badge badge-{{ votacao.status.value|lower }}">{{ votacao.status.value }}</span></div></header>
<section class="painel"><h2>Período</h2><dl class="dados-detalhe"><div><dt>Início</dt><dd>{{ votacao.data_inicio.strftime('%d/%m/%Y %H:%M') }}</dd></div><div><dt>Encerramento</dt><dd>{{ votacao.data_fim.strftime('%d/%m/%Y %H:%M') }}</dd></div></dl></section>
<section class="painel"><h2>Opções</h2><ol class="lista-opcoes">{% for opcao in votacao.opcoes %}<li><strong>{{ opcao.titulo_manutencao }}</strong><span>Manutenção #{{ opcao.id_manutencao }}</span>
{% if votacao.resultado is not none %}<span>{{ votacao.resultado.get(opcao.id_opcao, 0) }} voto(s)</span>{% endif %}</li>{% endfor %}</ol>
{% if votacao.resultado is none %}<p class="ajuda">O resultado permanece oculto até o encerramento.</p>{% endif %}</section>
{% endblock %}
```

Conteúdo completo proposto para `votacoes/listar.html`, necessário para a jornada sem URL manual:

```html
{% extends "base.html" %}
{% block titulo %}Votações{% endblock %}
{% block conteudo %}
<header class="cabecalho-pagina"><div><p class="sobrelinha">Prioridades</p><h1>Votações</h1><p>Consulte votações abertas, agendadas e encerradas.</p></div>
{% if usuario_atual and usuario_atual.papel in ['SINDICO', 'ADMINISTRADOR'] %}<a class="botao" href="{{ url_for('votacoes.criar_formulario') }}">Nova votação</a>{% endif %}</header>
{% if votacoes %}<div class="grade-cartoes">{% for item in votacoes %}<article class="cartao"><div class="cartao-topo"><span class="badge badge-{{ item.status.value|lower }}">{{ item.status.value }}</span><span>#{{ item.id_votacao }}</span></div>
<h2><a href="{{ url_for('votacoes.detalhar', id_votacao=item.id_votacao) }}">Votação de prioridade</a></h2><dl class="dados-resumo"><div><dt>Início</dt><dd>{{ item.data_inicio.strftime('%d/%m/%Y %H:%M') }}</dd></div><div><dt>Fim</dt><dd>{{ item.data_fim.strftime('%d/%m/%Y %H:%M') }}</dd></div></dl></article>{% endfor %}</div>
{% else %}<section class="estado-vazio"><h2>Nenhuma votação cadastrada</h2><p>As votações de prioridade aparecerão aqui.</p>{% if usuario_atual and usuario_atual.papel in ['SINDICO', 'ADMINISTRADOR'] %}<a class="botao" href="{{ url_for('votacoes.criar_formulario') }}">Criar primeira votação</a>{% endif %}</section>{% endif %}
{% endblock %}
```

### Como a Parte 3 cumpre US21

| AC | Situação e ponto de atendimento |
|---|---|
| AC 21.1 | **Já resolvida:** Facade exige gestor, IDs distintos/existentes e fim futuro; domínio exige duas opções. **View:** checkboxes, instrução, botão desabilitado se há menos de duas candidatas e `min` temporal. |
| AC 21.2 | **Já resolvida no backend:** domínio e `UNIQUE(votacao_id, morador_id)`. A interface de voto pertence ao Passo 8. |
| AC 21.3 | **Já resolvida no backend:** domínio encerra por relógio, rejeita voto e DTO só inclui resultado encerrado. Detalhe do gestor mostra resultado quando disponível; interação do morador pertence ao Passo 8. |
| Opção alheia | **Já resolvida:** agregado verifica pertencimento e FK composta reforça no banco. Não é responsabilidade do formulário de criação. |

## Etapa comum final — Layout, feedback e CSS

Conteúdo completo proposto para `base.html`:

```html
<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{% block titulo %}Gestão de Manutenções{% endblock %}</title><link rel="stylesheet" href="{{ url_for('static', filename='css/app.css') }}"></head>
<body><a class="pular-conteudo" href="#conteudo">Pular para o conteúdo</a><header class="cabecalho"><div class="barra"><a class="marca" href="{{ url_for('principal.inicio') }}">Gestão de Manutenções</a>
{% if usuario_atual %}<nav aria-label="Navegação principal"><a href="{{ url_for('manutencoes.listar') }}">Manutenções</a><a href="{{ url_for('votacoes.listar') }}">Votações</a>{% if usuario_atual.papel == 'MORADOR' %}<a href="{{ url_for('reportes.criar_formulario') }}">Novo reporte</a>{% endif %}</nav>
<div class="identidade"><span>{{ usuario_atual.nome }} · {{ usuario_atual.papel }}</span><form method="post" action="{{ url_for('identidade.sair') }}"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><button class="link-botao" type="submit">Trocar usuário</button></form></div>
{% else %}<a href="{{ url_for('identidade.selecionar_formulario') }}">Selecionar usuário</a>{% endif %}</div></header>
<main id="conteudo" class="conteudo" tabindex="-1">{% with mensagens = get_flashed_messages(with_categories=true) %}{% for categoria, mensagem in mensagens %}<div class="alerta alerta-{{ categoria }}" role="status">{{ mensagem }}</div>{% endfor %}{% endwith %}{% block conteudo %}{% endblock %}</main></body></html>
```

Conteúdo completo proposto para `static/css/app.css`:

```css
:root {
  color-scheme: light;
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.5;
  --cor-primaria: #155e75;
  --cor-primaria-escura: #164e63;
  --cor-fundo: #f8fafc;
  --cor-painel: #ffffff;
  --cor-texto: #1f2937;
  --cor-suave: #64748b;
  --cor-borda: #cbd5e1;
  --cor-erro: #991b1b;
  --cor-erro-fundo: #fef2f2;
  --cor-sucesso: #166534;
  --cor-sucesso-fundo: #f0fdf4;
  --raio: .65rem;
  --sombra: 0 1px 3px rgb(15 23 42 / .12);
}
* { box-sizing: border-box; }
body { margin: 0; color: var(--cor-texto); background: var(--cor-fundo); }
a { color: #0e7490; }
a:hover { color: var(--cor-primaria-escura); }
button, input, select, textarea { font: inherit; }
:focus-visible { outline: 3px solid #f59e0b; outline-offset: 3px; }
.pular-conteudo { position: fixed; z-index: 20; top: .5rem; left: .5rem; padding: .65rem 1rem; background: #fff; transform: translateY(-150%); }
.pular-conteudo:focus { transform: translateY(0); }
.cabecalho { background: var(--cor-primaria-escura); color: #fff; }
.barra { max-width: 72rem; margin: 0 auto; padding: 1rem; display: flex; align-items: center; gap: 1.25rem; flex-wrap: wrap; }
.cabecalho a, .link-botao { color: #fff; }
.marca { font-weight: 800; text-decoration: none; margin-right: auto; }
.cabecalho nav { display: flex; gap: 1rem; flex-wrap: wrap; }
.identidade { display: flex; align-items: center; gap: .75rem; font-size: .9rem; }
.link-botao { padding: 0; border: 0; background: transparent; text-decoration: underline; cursor: pointer; }
.conteudo { max-width: 72rem; margin: 0 auto; padding: 2rem 1rem 4rem; }
.migalhas { display: flex; gap: .5rem; margin-bottom: 1rem; color: var(--cor-suave); font-size: .9rem; }
.cabecalho-pagina { display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; margin-bottom: 1.5rem; }
.cabecalho-pagina h1 { margin: 0 0 .35rem; line-height: 1.2; }
.cabecalho-pagina p { margin: 0; color: var(--cor-suave); }
.sobrelinha { color: var(--cor-primaria) !important; font-size: .8rem; font-weight: 800; letter-spacing: .08em; text-transform: uppercase; }
.painel, .cartao, .estado-vazio { background: var(--cor-painel); border: 1px solid var(--cor-borda); border-radius: var(--raio); box-shadow: var(--sombra); }
.painel { padding: 1.25rem; margin-bottom: 1.25rem; }
.painel h2 { margin-top: 0; }
.formulario { display: grid; gap: 1.1rem; }
.grade-formulario, .dados-detalhe, .dados-resumo { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; }
.campo { display: grid; gap: .35rem; }
.campo label, fieldset legend { font-weight: 700; }
.campo input, .campo select, .campo textarea { width: 100%; padding: .7rem .8rem; color: var(--cor-texto); background: #fff; border: 1px solid #94a3b8; border-radius: .45rem; }
.campo textarea { resize: vertical; }
.campo small, .ajuda { color: var(--cor-suave); }
.campo-checkbox, .opcao-selecao { display: flex; align-items: flex-start; gap: .65rem; }
.acoes-formulario, .acoes-inline, .titulo-secao { display: flex; align-items: center; justify-content: space-between; gap: .75rem; flex-wrap: wrap; }
.botao { display: inline-flex; justify-content: center; align-items: center; min-height: 2.65rem; padding: .65rem 1rem; border: 1px solid var(--cor-primaria); border-radius: .45rem; color: #fff; background: var(--cor-primaria); font-weight: 700; text-decoration: none; cursor: pointer; }
.botao:hover { color: #fff; background: var(--cor-primaria-escura); }
.botao-secundario { color: var(--cor-primaria-escura); background: #fff; }
.botao-secundario:hover { color: #fff; }
.botao:disabled { opacity: .55; cursor: not-allowed; }
.alerta { padding: .85rem 1rem; margin-bottom: 1rem; border: 1px solid; border-radius: .45rem; }
.alerta-erro { color: var(--cor-erro); background: var(--cor-erro-fundo); border-color: #fca5a5; }
.alerta-sucesso { color: var(--cor-sucesso); background: var(--cor-sucesso-fundo); border-color: #86efac; }
.grade-cartoes { display: grid; grid-template-columns: repeat(auto-fit, minmax(17rem, 1fr)); gap: 1rem; }
.cartao { padding: 1.1rem; }
.cartao h2 { margin: .85rem 0; font-size: 1.15rem; }
.cartao-topo { display: flex; justify-content: space-between; align-items: center; color: var(--cor-suave); }
.badge { display: inline-flex; padding: .2rem .55rem; border-radius: 999px; background: #e2e8f0; font-size: .78rem; font-weight: 800; }
.badge-agendada, .badge-agendado { color: #854d0e; background: #fef9c3; }
.badge-em_andamento, .badge-aberta { color: #1e40af; background: #dbeafe; }
.badge-atrasada, .badge-encerrada { color: #991b1b; background: #fee2e2; }
.dados-resumo, .dados-detalhe { margin: 0; }
.dados-resumo div, .dados-detalhe div { display: grid; gap: .15rem; }
.dados-resumo dt, .dados-detalhe dt { color: var(--cor-suave); font-size: .85rem; font-weight: 700; }
.dados-resumo dd, .dados-detalhe dd { margin: 0; }
.linha-completa { grid-column: 1 / -1; }
.lista-documentos, .lista-opcoes { margin: 0; padding: 0; list-style-position: inside; }
.lista-documentos { list-style: none; }
.lista-documentos li, .lista-opcoes li { display: flex; justify-content: space-between; align-items: center; gap: 1rem; padding: .85rem 0; border-top: 1px solid #e2e8f0; }
.lista-documentos li:first-child, .lista-opcoes li:first-child { border-top: 0; }
.lista-documentos li > div:first-child, .lista-opcoes li { min-width: 0; }
.lista-documentos span, .lista-opcoes span { display: block; color: var(--cor-suave); font-size: .9rem; }
fieldset { min-width: 0; padding: 1rem; border: 1px solid var(--cor-borda); border-radius: .45rem; }
.lista-selecao { display: grid; gap: .65rem; margin-top: 1rem; }
.opcao-selecao { padding: .8rem; border: 1px solid var(--cor-borda); border-radius: .45rem; cursor: pointer; }
.opcao-selecao:has(input:checked) { border-color: var(--cor-primaria); background: #ecfeff; }
.opcao-selecao small { display: block; color: var(--cor-suave); }
.estado-vazio { padding: 2rem; text-align: center; }
.estado-inline { color: var(--cor-suave); }
@media (max-width: 48rem) {
  .barra, .cabecalho-pagina, .identidade, .lista-documentos li, .lista-opcoes li { align-items: stretch; flex-direction: column; }
  .cabecalho nav { width: 100%; }
  .grade-formulario, .dados-detalhe, .dados-resumo { grid-template-columns: 1fr; }
  .linha-completa { grid-column: auto; }
  .acoes-formulario .botao { width: 100%; }
}
```

Cores devem ser verificadas com contraste AA durante a implementação; nenhum framework CSS é necessário.

### Matriz das ACs fornecidas fora do núcleo do Passo 7

| História/AC | Estado na implementação atual | Participação do Passo 7 |
|---|---|---|
| US19 AC 19.1 | Repository/Facade já listam somente `AGENDADA`, `EM_ANDAMENTO`, `ATRASADA` com status/prazo. | `listar.html` já apresenta esses campos e serve também ao gestor; acabamento do morador no Passo 8. |
| US19 AC 19.2 | Facade já devolve detalhe e filtra documentos públicos para morador. | `detalhar.html` mostra os dados; teste específico do morador no Passo 8. |
| US19 AC 19.3 | Facade retorna tupla vazia sem erro. | Estado vazio será criado agora e reutilizado no Passo 8. |
| US19 sem atraso automático | Nenhum job/transição automática existe. | Passo 7 não adiciona automação. |
| US20 AC 20.1 | Domínio exige localização, descrição ≥20 e 1–5 fotos. | Nenhuma alteração; View do reporte é Passo 8. |
| US20 AC 20.2 | Storage detecta JPEG/PNG/WebP, 10 MiB; Facade limita quantidade. | Nenhuma alteração; View é Passo 8. |
| US20 AC 20.3 | Domínio gera protocolo e Controller guarda confirmação do mesmo ator. | Nenhuma alteração; apresentação do fluxo é Passo 8. |
| US20 atomicidade | UoW e compensação removem fotos em falha. | Nenhuma alteração. |
| US21 AC 21.2 | Domínio + unique do banco já garantem voto único. | View de voto é Passo 8. |
| US21 AC 21.3 | Resultado é oculto antes do fim e exposto depois. | Detalhe compartilhado já prepara exibição; voto/experiência do morador no Passo 8. |

### 8. Regras e cuidados

- Nunca armazenar ou confiar em papel na sessão; `usuario_atual.papel` deve vir da Facade.
- Ocultar links não substitui `validar_acesso_gestao()` e autorização dos POSTs.
- Capturar somente erros recuperáveis de formulário; não transformar `PermissaoErro`, 404 ou falha interna em erro de campo.
- Não preservar conteúdo de arquivo após erro; navegadores não permitem repopulação segura.
- Não inserir `nome_armazenado`, caminho ou metadado interno no HTML.
- Todo POST inclui token CSRF.
- Datas mínimas HTML usam o mesmo relógio/timezone da Facade, mas servidor continua validando.
- `accept` não é segurança; storage inspeciona bytes.
- Não criar atualização automática de atraso.
- Não criar JavaScript obrigatório para validar duas opções; o servidor deve funcionar sem JS.
- Resultado vigente nunca renderiza contagens, nem em atributos ocultos.
- Busca de títulos das opções deve ser em lote para evitar N+1.
- Textos vindos de usuário permanecem sob autoescape do Jinja; não usar `|safe`.

### 9. Validação da solução

#### US17

- GET de cadastro por gestor retorna campos/labels/CSRF e datas mínimas.
- GET por morador retorna 403.
- POST válido redireciona ao detalhe, mostra flash e exibe status `AGENDADA`.
- data passada, prazo anterior ou campo vazio retorna 400 no mesmo formulário, com mensagem e valores preservados.
- teste confirma que falha não chama commit no fake/UoW.

#### US18

- detalhe do gestor exibe documento público e interno, tipo, tamanho e download.
- formulário possui `multipart/form-data`, duas classificações, checkbox e `accept` correto.
- PDF/JPEG/PNG válido redireciona com flash.
- tipo inválido, arquivo vazio, disfarçado ou >10 MiB retorna erro no detalhe sem nome físico/resíduo.
- teste de morador confirma ausência de interno no HTML e 403 no download direto.

#### US21

- GET lista todas as manutenções existentes, inclusive concluída/cancelada se presente.
- nenhuma/uma/repetida/inexistente retorna 400 com seleção preservada.
- encerramento passado retorna 400 com mensagem.
- criação válida redireciona ao detalhe com títulos das opções e status derivado.
- resultado não aparece antes do encerramento.
- teste de consulta confirma ausência de N+1 para títulos.

#### Transversal

- navegação permite jornada `selecionar gestor → manutenção → anexo → votação` sem digitar URL;
- mensagens flash são visíveis e anunciadas;
- foco é visível, labels estão associados e estado vazio é explícito;
- layout funciona em 320px e desktop sem rolagem horizontal estrutural;
- suíte acumulada continua verde.

Critério de conclusão: um síndico/administrador fictício completa US17, US18 e criação da US21 pela interface; erros recuperáveis permanecem no formulário; todas as garantias críticas continuam no servidor; e as Views compartilhadas deixam US19 e o detalhe da US21 prontos para o acabamento do morador no Passo 8.

### 10. Referências e pendências

Referências utilizadas:

- `.plans/2026-11-30-mvp-gestao-manutencoes-condominio.md`, Passo 7, rotas, regras, estratégia de testes e ACs;
- `.plans/analises/passo-6-controllers-http-rotas.md`;
- implementação atual em `aplicacao/`, `apresentacao/`, `templates/`, `infra/` e testes.

Pendências não bloqueantes:

1. Não há catálogo fechado para `tipo` de manutenção; manter campo textual conforme o contrato atual.
2. Limites máximos de descrição não foram definidos; não inventar `maxlength` para `TEXT`.
3. A identidade visual não foi especificada; preservar CSS próprio simples, responsivo e acessível.
4. O voto do morador, reporte e experiência final de resultado permanecem no Passo 8, embora seus contratos já existam.
