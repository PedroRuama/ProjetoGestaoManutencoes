# Análise de Implementação: Passo 4 — Armazenamento privado de uploads

### 1. Objetivo

Implementar um adaptador local para armazenar documentos de manutenção e fotos de chamados fora de `static/`, com nomes físicos imprevisíveis, validação do conteúdo real, limite de tamanho, leitura segura e remoção idempotente para compensação de falhas.

O resultado deve implementar o contrato `ArmazenamentoArquivo` já definido no domínio e preparar o componente que será injetado na Facade no Passo 5. Este passo não cria rotas de upload/download, não persiste metadados no MySQL e não implementa autorização; essas responsabilidades pertencem aos Passos 5 e 6.

**Estado: CONCLUÍDO em 2026-12-01.** A solução foi implementada nos caminhos desta análise e validada junto à suíte acumulada dos Passos 1–4, totalizando 47 testes aprovados.

### 2. Contexto atual

Os Passos 1 a 3 estão concluídos. Os elementos relevantes já existentes são:

- `Manutencoes/condominio/config.py` resolve `UPLOAD_ROOT` para um caminho absoluto e define `MAX_DOCUMENT_SIZE=10 MiB`, `MAX_PHOTO_SIZE=5 MiB`, `MAX_REPORT_PHOTOS=5` e o limite HTTP global;
- `Manutencoes/condominio/dominio/contratos/armazenamento.py` define `PoliticaUpload`, `ArquivoEntrada`, `ArquivoArmazenado` e o Protocol `ArmazenamentoArquivo`;
- `Documento.criar_metadados()` e `FotoChamado.criar_metadados()` recebem os metadados devolvidos pelo storage e os revalidam por uma `PoliticaUpload`;
- `documento_manutencao` e `foto_chamado` persistem somente `nome_armazenado`, nunca caminho absoluto;
- `create_app()` já cria `UPLOAD_ROOT`, mas ainda não compõe uma instância de storage;
- não existe `condominio/infra/armazenamento/` nem teste real de filesystem.

Há uma lacuna no contrato atual: `ArquivoArmazenado` não contém `extensao`, embora as duas entidades e o schema precisem desse valor. Também não é seguro confiar em `ArquivoEntrada.mime_type` ou `ArquivoEntrada.tamanho_bytes`, porque ambos podem vir de metadados controlados pelo cliente. O adaptador deve detectar e contar os bytes efetivamente recebidos.

### 3. Solução proposta

Criar `ArmazenamentoLocal`, independente de Flask, que receba no construtor:

- diretório raiz privado;
- `PoliticaUpload` específica do fluxo;
- gerador de UUID injetável, para testes determinísticos;
- tamanho de bloco para cópia em streaming.

O arquivo será processado assim:

1. normalizar somente o nome de exibição, eliminando componentes de caminho;
2. obter a extensão declarada do nome original;
3. copiar o stream em blocos para um arquivo temporário dentro de `UPLOAD_ROOT`;
4. contar os bytes e abortar assim que ultrapassar o limite;
5. detectar o MIME pela assinatura binária dos primeiros bytes;
6. exigir coerência entre assinatura, extensão e política;
7. publicar o arquivo com nome `<uuid>.<extensão>` usando `os.replace()` no mesmo filesystem;
8. devolver apenas metadados opacos, nunca o caminho absoluto.

Para o escopo confirmado, um detector próprio e pequeno é suficiente e evita nova dependência nativa:

| Conteúdo | Assinatura verificada | MIME |
|---|---|---|
| PDF | `%PDF-` | `application/pdf` |
| JPEG | `FF D8 FF` | `image/jpeg` |
| PNG | `89 50 4E 47 0D 0A 1A 0A` | `image/png` |
| WebP | `RIFF` nos bytes 0–3 e `WEBP` nos bytes 8–11 | `image/webp` |

Essa verificação identifica o formato, mas não substitui antivírus nem valida integralmente a estrutura interna do arquivo. Isso está fora do escopo do MVP.

Devem existir duas políticas compostas pela aplicação:

```python
POLITICA_DOCUMENTO = PoliticaUpload(
    mime_types_permitidos=frozenset(
        {"application/pdf", "image/jpeg", "image/png"}
    ),
    extensoes_permitidas=frozenset({".pdf", ".jpg", ".jpeg", ".png"}),
    tamanho_maximo_bytes=app.config["MAX_DOCUMENT_SIZE"],
)

POLITICA_FOTO = PoliticaUpload(
    mime_types_permitidos=frozenset(
        {"image/jpeg", "image/png", "image/webp"}
    ),
    extensoes_permitidas=frozenset(
        {".jpg", ".jpeg", ".png", ".webp"}
    ),
    tamanho_maximo_bytes=app.config["MAX_PHOTO_SIZE"],
)
```

Recomenda-se manter instâncias separadas, mesmo compartilhando a mesma raiz, porque documento e foto possuem formatos e limites diferentes.

### 4. Funções e componentes envolvidos

#### `ArquivoArmazenado`

- **Localização:** `Manutencoes/condominio/dominio/contratos/armazenamento.py`.
- **Situação:** existente; precisa ser modificado.
- **Responsabilidade:** transportar metadados confiáveis produzidos pelo adaptador.
- **Alteração:** adicionar `extensao: str`.
- **Motivo:** `Documento.criar_metadados()` e `FotoChamado.criar_metadados()` exigem a extensão e o schema a persiste.

Código proposto:

```python
@dataclass(frozen=True, slots=True)
class ArquivoArmazenado:
    nome_original: str
    nome_armazenado: str
    mime_type: str
    extensao: str
    tamanho_bytes: int
```

#### `detectar_formato(conteudo_inicial)`

- **Localização proposta:** `Manutencoes/condominio/infra/armazenamento/detector.py`.
- **Entrada:** até os primeiros 16 bytes do arquivo.
- **Processamento:** compara assinaturas binárias em ordem determinística.
- **Saída:** `FormatoDetectado(mime_type, extensoes_compativeis)`.
- **Erro:** `ValidacaoErro` se a assinatura não pertencer aos formatos do MVP.
- **Regra:** JPEG deve admitir `.jpg` e `.jpeg`; os demais formatos possuem uma extensão canônica.

Código proposto:

```python
from dataclasses import dataclass

from condominio.dominio.excecoes import ValidacaoErro


@dataclass(frozen=True, slots=True)
class FormatoDetectado:
    mime_type: str
    extensoes_compativeis: frozenset[str]


def detectar_formato(cabecalho: bytes) -> FormatoDetectado:
    if cabecalho.startswith(b"%PDF-"):
        return FormatoDetectado("application/pdf", frozenset({".pdf"}))
    if cabecalho.startswith(b"\xff\xd8\xff"):
        return FormatoDetectado(
            "image/jpeg", frozenset({".jpg", ".jpeg"})
        )
    if cabecalho.startswith(b"\x89PNG\r\n\x1a\n"):
        return FormatoDetectado("image/png", frozenset({".png"}))
    if (
        len(cabecalho) >= 12
        and cabecalho[:4] == b"RIFF"
        and cabecalho[8:12] == b"WEBP"
    ):
        return FormatoDetectado("image/webp", frozenset({".webp"}))
    raise ValidacaoErro("O conteúdo do arquivo possui formato não suportado.")
```

#### `ArmazenamentoLocal.__init__()`

- **Localização proposta:** `Manutencoes/condominio/infra/armazenamento/local.py`.
- **Entrada:** raiz, política, gerador UUID e tamanho de bloco.
- **Processamento:** resolve a raiz, cria o diretório com pais e valida bloco positivo.
- **Saída:** instância pronta; não acessa Flask nem banco.
- **Regra:** a raiz é uma dependência do servidor, nunca é recebida de formulário ou URL.

Assinatura proposta:

```python
def __init__(
    self,
    raiz: str | Path,
    politica: PoliticaUpload,
    *,
    gerar_identificador: Callable[[], UUID] = uuid4,
    tamanho_bloco: int = 64 * 1024,
) -> None: ...
```

#### `ArmazenamentoLocal.salvar()`

- **Entrada:** `ArquivoEntrada` com nome e stream binário.
- **Processamento:** limpa nome, copia em streaming, calcula tamanho real, detecta conteúdo, valida extensão/MIME/tamanho, gera UUID, move o temporário.
- **Saída:** `ArquivoArmazenado` com dados medidos/detectados.
- **Integrações:** `PoliticaUpload`, `detectar_formato()`, `tempfile` e filesystem local.
- **Regras:** arquivo vazio ou grande é rejeitado; arquivo temporário é removido em qualquer falha; o MIME declarado pelo cliente nunca substitui o MIME detectado.

Implementação-base proposta:

```python
def salvar(self, arquivo: ArquivoEntrada) -> ArquivoArmazenado:
    nome_original = _normalizar_nome_original(arquivo.nome_original)
    extensao = Path(nome_original).suffix.lower()
    temporario: Path | None = None

    try:
        with NamedTemporaryFile(
            mode="w+b", dir=self._raiz, prefix=".upload-", delete=False
        ) as destino:
            temporario = Path(destino.name)
            total = 0
            cabecalho = b""

            while bloco := arquivo.conteudo.read(self._tamanho_bloco):
                if not isinstance(bloco, bytes):
                    raise ValidacaoErro("O conteúdo deve ser binário.")
                total += len(bloco)
                if total > self._politica.tamanho_maximo_bytes:
                    raise ValidacaoErro("O arquivo excede o tamanho permitido.")
                if len(cabecalho) < 16:
                    cabecalho = (cabecalho + bloco)[:16]
                destino.write(bloco)

            destino.flush()
            os.fsync(destino.fileno())

        formato = detectar_formato(cabecalho)
        if extensao not in formato.extensoes_compativeis:
            raise ValidacaoErro("A extensão não corresponde ao conteúdo.")
        if not self._politica.permite(
            mime_type=formato.mime_type,
            extensao=extensao,
            tamanho_bytes=total,
        ):
            raise ValidacaoErro("O arquivo não respeita a política de upload.")

        nome_armazenado = f"{self._gerar_identificador().hex}{extensao}"
        destino_final = self._resolver_nome_armazenado(nome_armazenado)
        os.replace(temporario, destino_final)
        temporario = None

        return ArquivoArmazenado(
            nome_original=nome_original,
            nome_armazenado=nome_armazenado,
            mime_type=formato.mime_type,
            extensao=extensao,
            tamanho_bytes=total,
        )
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)
```

Antes de usar o UUID, o método deve validar que o gerador retornou `UUID`. Para impedir sobrescrita mesmo com gerador defeituoso/injetado, deve rejeitar se `destino_final.exists()` e tentar um novo UUID dentro de um limite pequeno, por exemplo cinco tentativas.

#### `_normalizar_nome_original()`

- **Entrada:** nome controlado pelo cliente.
- **Processamento:** rejeita string vazia/NUL, converte `\` para `/`, conserva apenas o basename e rejeita `.`/`..`.
- **Saída:** nome opaco adequado aos Models.
- **Regra:** o nome original é apenas metadado de exibição; nunca participa da localização física.

Código proposto:

```python
def _normalizar_nome_original(nome: str) -> str:
    if not isinstance(nome, str) or "\x00" in nome:
        raise ValidacaoErro("Nome de arquivo inválido.")
    normalizado = nome.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not normalizado or normalizado in {".", ".."}:
        raise ValidacaoErro("Nome de arquivo inválido.")
    return normalizado
```

#### `_resolver_nome_armazenado()`

- **Entrada:** identificador persistido no banco.
- **Processamento:** exige regex de UUID hexadecimal mais extensão conhecida e confirma que o caminho resolvido permanece abaixo da raiz.
- **Saída:** `Path` seguro.
- **Regra:** nomes arbitrários, caminhos absolutos, barras e traversal são rejeitados antes do acesso.

Código proposto:

```python
PADRAO_NOME = re.compile(
    r"^[0-9a-f]{32}\.(?:pdf|jpg|jpeg|png|webp)$", re.IGNORECASE
)

def _resolver_nome_armazenado(self, nome: str) -> Path:
    if not isinstance(nome, str) or not PADRAO_NOME.fullmatch(nome):
        raise ValidacaoErro("Identificador de arquivo inválido.")
    caminho = (self._raiz / nome).resolve()
    if caminho.parent != self._raiz:
        raise ValidacaoErro("Identificador de arquivo inválido.")
    return caminho
```

#### `ArmazenamentoLocal.abrir()`

- **Entrada:** `nome_armazenado` obtido do repositório, nunca caminho de request.
- **Processamento:** resolve por whitelist e abre em `rb`.
- **Saída:** stream binário que o consumidor deve fechar.
- **Erro:** `NaoEncontradoErro` quando não existe ou não é arquivo regular; erro de infraestrutura para falha inesperada de I/O.

Código proposto:

```python
def abrir(self, nome_armazenado: str) -> BinaryIO:
    caminho = self._resolver_nome_armazenado(nome_armazenado)
    if not caminho.is_file():
        raise NaoEncontradoErro("Arquivo não encontrado.")
    return caminho.open("rb")
```

#### `ArmazenamentoLocal.remover()`

- **Entrada:** nome opaco persistido.
- **Processamento:** resolve e executa `unlink(missing_ok=True)`.
- **Saída:** `None`.
- **Regra:** é idempotente para permitir compensação segura; identificador inválido continua sendo rejeitado.

#### `criar_armazenamentos()`

- **Localização proposta:** `Manutencoes/condominio/infra/armazenamento/__init__.py`.
- **Entrada:** mapping de configuração da aplicação.
- **Processamento:** cria políticas e duas instâncias de `ArmazenamentoLocal` em subdiretórios `documentos/` e `fotos/`.
- **Saída:** `Armazenamentos(documentos, fotos)`.
- **Integração:** `create_app()` registra o objeto em `app.extensions["armazenamentos"]`; a Facade futura recebe as instâncias por injeção.

Separar em subdiretórios reduz colisões e permite políticas operacionais distintas. Código proposto:

```python
@dataclass(frozen=True, slots=True)
class Armazenamentos:
    documentos: ArmazenamentoArquivo
    fotos: ArmazenamentoArquivo


def criar_armazenamentos(config: Mapping[str, Any]) -> Armazenamentos:
    raiz = Path(config["UPLOAD_ROOT"])
    politica_documento = PoliticaUpload(
        mime_types_permitidos=frozenset(
            {"application/pdf", "image/jpeg", "image/png"}
        ),
        extensoes_permitidas=frozenset(
            {".pdf", ".jpg", ".jpeg", ".png"}
        ),
        tamanho_maximo_bytes=config["MAX_DOCUMENT_SIZE"],
    )
    politica_foto = PoliticaUpload(
        mime_types_permitidos=frozenset(
            {"image/jpeg", "image/png", "image/webp"}
        ),
        extensoes_permitidas=frozenset(
            {".jpg", ".jpeg", ".png", ".webp"}
        ),
        tamanho_maximo_bytes=config["MAX_PHOTO_SIZE"],
    )
    return Armazenamentos(
        documentos=ArmazenamentoLocal(
            raiz / "documentos", politica_documento
        ),
        fotos=ArmazenamentoLocal(raiz / "fotos", politica_foto),
    )
```

### 5. Arquivos envolvidos

| Operação | Caminho | Situação atual | Responsabilidade prevista | Etapa |
|---|---|---|---|---|
| MODIFICAR | `Manutencoes/condominio/dominio/contratos/armazenamento.py` | Contrato existente sem extensão na saída | Adicionar `extensao` a `ArquivoArmazenado`; manter Protocol neutro | 1 |
| MODIFICAR | `Manutencoes/condominio/__init__.py` | Factory existente cria somente a raiz geral | Compor os dois storages e registrá-los em `app.extensions` | 4 |
| MODIFICAR | `Manutencoes/tests/dominio/test_documento.py` | Fake retorna metadados sem extensão | Adequar o double ao contrato ampliado | 1 |
| CRIAR | `Manutencoes/condominio/infra/armazenamento/__init__.py` | Pasta inexistente | Exportar tipos e compor storage de documento/foto | 4 |
| CRIAR | `Manutencoes/condominio/infra/armazenamento/detector.py` | Inexistente | Detectar PDF/JPEG/PNG/WebP por assinatura | 2 |
| CRIAR | `Manutencoes/condominio/infra/armazenamento/local.py` | Inexistente | Implementar salvar, abrir, remover e contenção de caminho | 3 |
| CRIAR | `Manutencoes/tests/infra/armazenamento/__init__.py` | Inexistente | Pacote de testes | 5 |
| CRIAR | `Manutencoes/tests/infra/armazenamento/test_detector.py` | Inexistente | Testar assinaturas e desconhecidos | 5 |
| CRIAR | `Manutencoes/tests/infra/armazenamento/test_local.py` | Inexistente | Testar filesystem temporário e segurança | 5 |
| REUTILIZAR | `Manutencoes/condominio/config.py` | Implementado no Passo 1 | Fornecer raiz e limites sem importá-lo no adaptador | 4 |
| REUTILIZAR | `Manutencoes/condominio/dominio/entidades/documento.py` | Implementado no Passo 2 | Consumir metadados confiáveis no Passo 5 | Integração futura |
| REUTILIZAR | `Manutencoes/condominio/dominio/entidades/chamado.py` | Implementado no Passo 2 | Consumir metadados das fotos no Passo 5 | Integração futura |

Não é necessário modificar `requirements.txt`: a estratégia proposta usa somente a biblioteca padrão e dependências já transitivas da aplicação. Também não há alteração de schema.

### 6. Diagrama de implementação

```mermaid
classDiagram
    direction LR

    class ArmazenamentoArquivo {
        <<Protocol>>
        +salvar(ArquivoEntrada) ArquivoArmazenado
        +abrir(nome_armazenado) BinaryIO
        +remover(nome_armazenado) None
    }

    class ArmazenamentoLocal {
        -Path raiz
        -PoliticaUpload politica
        -Callable gerar_identificador
        +salvar(ArquivoEntrada) ArquivoArmazenado
        +abrir(str) BinaryIO
        +remover(str) None
        -resolver_nome_armazenado(str) Path
    }

    class DetectorFormato {
        +detectar_formato(bytes) FormatoDetectado
    }

    class PoliticaUpload {
        +frozenset mime_types_permitidos
        +frozenset extensoes_permitidas
        +int tamanho_maximo_bytes
        +permite(...) bool
    }

    class ArquivoEntrada {
        +str nome_original
        +str mime_type
        +int tamanho_bytes
        +BinaryIO conteudo
    }

    class ArquivoArmazenado {
        +str nome_original
        +str nome_armazenado
        +str mime_type
        +str extensao
        +int tamanho_bytes
    }

    class Armazenamentos {
        +ArmazenamentoArquivo documentos
        +ArmazenamentoArquivo fotos
    }

    ArmazenamentoLocal ..|> ArmazenamentoArquivo
    ArmazenamentoLocal --> PoliticaUpload
    ArmazenamentoLocal ..> DetectorFormato
    ArmazenamentoLocal ..> ArquivoEntrada
    ArmazenamentoLocal ..> ArquivoArmazenado
    Armazenamentos *-- ArmazenamentoLocal
```

Fluxo futuro com a Facade:

```mermaid
sequenceDiagram
    participant HTTP as Controller HTTP (Passo 6)
    participant F as ControladorCondominio (Passo 5)
    participant S as ArmazenamentoLocal
    participant U as UnidadeTrabalhoMySQL

    HTTP->>F: anexar_documento(arquivo, dados)
    F->>S: salvar(ArquivoEntrada)
    S-->>F: ArquivoArmazenado
    F->>U: persistir metadados
    alt banco confirma
        F->>U: commit()
    else banco falha
        F->>U: rollback()
        F->>S: remover(nome_armazenado)
    end
```

### 7. Passo a passo de implementação

#### Passo 1 — Completar o contrato de saída

Modificar `ArquivoArmazenado` para incluir `extensao` e ajustar o double de memória existente. Não colocar `Path` no contrato: domínio e aplicação devem conhecer somente o identificador opaco.

#### Passo 2 — Implementar detecção de formato

Criar `detector.py` com `FormatoDetectado` e `detectar_formato()`. Cobrir cada assinatura válida, cabeçalho curto e conteúdo desconhecido. A extensão deve ser comparada separadamente, pois a assinatura JPEG aceita dois sufixos.

#### Passo 3 — Implementar o adaptador local

Criar `local.py` com:

1. validação de construtor;
2. normalização do nome original;
3. resolução segura do nome armazenado;
4. `salvar()` em streaming e temporário;
5. `abrir()` somente em leitura;
6. `remover()` idempotente;
7. limpeza do temporário em `finally`.

O adaptador não deve importar `flask`, `current_app`, `FileStorage`, repositories ou entidades.

#### Passo 4 — Compor políticas na application factory

Criar `criar_armazenamentos(config)` e chamá-la depois que `app.config` estiver validado. Registrar o resultado em:

```python
app.extensions["armazenamentos"] = criar_armazenamentos(app.config)
```

Essa composição permite que o perfil de teste sobrescreva `UPLOAD_ROOT` com `TemporaryDirectory`, sem monkeypatch de globais.

#### Passo 5 — Implementar os testes de infraestrutura

Usar `tempfile.TemporaryDirectory` e `io.BytesIO`; não usar `Manutencoes/uploads` real. Injetar UUID fixo para tornar o nome previsível. Verificar conteúdo salvo, metadados detectados, ausência de temporários após falha e que traversal nunca acessa arquivos externos.

#### Passo 6 — Validar integração sem antecipar a Facade

Criar a app em configuração de teste com `UPLOAD_ROOT` temporário e confirmar que os dois adaptadores são registrados. Não criar ainda endpoints, `send_file`, persistência ou compensação banco–filesystem: a sequência transacional será implementada no Passo 5.

### 8. Regras e cuidados

- O diretório deve permanecer fora de `condominio/static`; nenhum arquivo pode ter URL pública direta.
- `MAX_CONTENT_LENGTH` limita a requisição inteira, mas não substitui os limites individuais de documento/foto.
- `Content-Type`, tamanho declarado e nome enviados pelo navegador são não confiáveis.
- O tamanho deve ser limitado durante a leitura, não depois de carregar todo o conteúdo em memória.
- A extensão precisa concordar simultaneamente com assinatura e `PoliticaUpload`.
- O nome físico deve ser UUID e jamais derivado do nome original.
- `abrir()` e `remover()` recebem somente o nome persistido e aplicam whitelist; nunca devem aceitar caminho absoluto.
- Symlinks não devem ser seguidos como arquivos válidos. Antes de abrir, usar `caminho.is_symlink()` ou abrir com proteção equivalente disponível na plataforma.
- A remoção compensatória deve ser idempotente. Falta do arquivo não é erro; identificador malformado é.
- Erros esperados do arquivo usam `ValidacaoErro`/`NaoEncontradoErro`; falhas inesperadas de disco devem preservar a causa e ser traduzidas pela Facade sem expor caminhos.
- O uso de `os.replace()` pressupõe temporário e destino no mesmo filesystem, garantido porque ambos ficam sob a mesma raiz.
- A detecção por assinatura não garante que PDFs/imagens estejam livres de conteúdo malicioso; servir downloads com `Content-Disposition: attachment` será responsabilidade do Controller.
- A compensação completa é futura: salvar arquivo, persistir metadados e, se o banco falhar, remover o arquivo salvo.

### 9. Validação da solução

Testes mínimos do detector:

- reconhece PDF, JPEG, PNG e WebP reais mínimos;
- rejeita GIF, texto, executável e cabeçalho incompleto;
- JPEG oferece `.jpg` e `.jpeg` como extensões compatíveis.

Testes mínimos do storage:

- salva arquivo válido com UUID, extensão correta e bytes idênticos;
- usa MIME e tamanho detectados/medidos, não valores falsificados do cliente;
- aceita exatamente o limite e rejeita limite + 1;
- rejeita arquivo vazio;
- rejeita extensão permitida com conteúdo de outro formato;
- rejeita formato válido que não pertence à política específica;
- sanitiza `C:\\fakepath\\arquivo.pdf`/caminho equivalente apenas para o nome de exibição;
- impede `../`, caminho absoluto e nome armazenado fora do padrão em `abrir()`/`remover()`;
- `abrir()` retorna conteúdo existente e gera `NaoEncontradoErro` para ausente;
- `remover()` funciona duas vezes sem falhar;
- falha de validação não deixa arquivo final nem `.upload-*`;
- colisão do UUID não sobrescreve arquivo existente;
- documento e foto ficam em subdiretórios diferentes;
- factory em teste usa a raiz temporária fornecida.

Comando esperado depois da implementação:

```bash
cd Manutencoes
bin/python -m unittest discover -s tests -v
```

Critério de conclusão: suíte atual permanece verde; todos os cenários acima passam usando diretório temporário; nenhum teste escreve em `uploads/`; nenhum caminho físico aparece nos Models ou no banco; e a aplicação inicia sem abrir arquivos ou banco antecipadamente.

### 10. Referências e pendências

Referência principal: `.plans/2026-11-30-mvp-gestao-manutencoes-condominio.md`, Passo 4, seções 9, 11, 12, 14 e 15.

Decisões já confirmadas:

- documentos: PDF/JPG/JPEG/PNG, máximo de 10 MiB;
- fotos: o código/configuração atuais assumem JPEG/PNG/WebP, máximo de 5 MiB e cinco fotos;
- armazenamento local privado é suficiente para o MVP;
- metadados são persistidos, caminhos absolutos não.

Pendência não bloqueante: os formatos/limites de foto ainda aparecem como questão aberta no plano. A implementação pode seguir os valores já materializados em `config.py` e no schema, mas qualquer decisão diferente exigirá alterar em conjunto configuração, política, detector, schema e testes.

Não foi proposta biblioteca antivírus nem parsing estrutural profundo. Caso isso se torne requisito, deve ser analisado separadamente por envolver dependência/serviço adicional e política operacional de quarentena.
