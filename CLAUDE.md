# Controle de Gastos Pessoais

API REST para registrar e consultar entradas e saídas financeiras pessoais. O desenvolvimento é guiado por specs em `spec/` (uma por aula), implementadas com `/implementar-spec <arquivo>`.

## Stack
- Python 3.11+
- FastAPI + Uvicorn
- Pydantic (schemas e validação)
- SQLite via biblioteca padrão `sqlite3` (sem ORM)
- pytest + httpx (testes)

## Como rodar
```
python -m venv .venv
.venv\Scripts\activate          # Windows (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn app.main:app --reload
```
- Docs interativas: http://127.0.0.1:8000/docs
- Testes: `pytest` (todos rodam em banco SQLite temporário; o `gastos.db` nunca é tocado). Úteis: `pytest -q` (resumo), `pytest -v` (um por teste), `pytest tests/test_filtros.py` (um arquivo), `pytest -k categoria` (por nome).

## Estrutura de pastas
```
app/
  main.py            # app FastAPI, lifespan (init do banco), handlers de erro 422/404, /health
  config.py          # configuração por variável de ambiente (GASTOS_DB_PATH)
  database.py        # conexão SQLite (foreign keys ligadas), criação das tabelas e migração
  models.py          # schemas Pydantic
  repository.py      # acesso a dados
  routes/
    transacoes.py    # rotas de /transacoes (inclui filtro ?categoria=)
    categorias.py    # rotas de /categorias
    relatorios.py    # GET /saldo e GET /resumo?mes=YYYY-MM
    exportacao.py    # GET /export.csv (mesmos filtros de GET /transacoes)
    dashboard.py     # GET / e GET /dashboard (serve static/dashboard.html)
  static/
    dashboard.html   # mini-dashboard (Chart.js por CDN, consome /saldo e /resumo)
Dockerfile, Procfile, .env.example   # deploy (ver "Deploy")
tests/               # suíte pytest (ver "Estrutura da suíte de testes")
spec/                # specs por aula (fonte da verdade das features)
docs/                # material de apoio
.claude/commands/    # comandos customizados (/implementar-spec)
```

## Estrutura da suíte de testes
Comando: `pytest` na raiz do projeto (`pytest.ini` define `testpaths = tests`). Resultado esperado: todos passam (138 testes na aula 6).
```
tests/
  conftest.py            # fixture `db` autouse: DB_PATH -> arquivo temporário (isola toda a suíte)
  test_health.py         # /health e formato do 422
  test_transacoes.py     # POST/GET/PUT/DELETE, persistência, validação e 404 (aulas 1-2)
  test_categorias.py     # categorias, categoria_id em transações, filtro por categoria, migração do banco antigo (aula 3)
  test_saldo_resumo.py   # /saldo e /resumo?mes=, mês vazio, mes inválido (aula 4)
  test_filtros.py        # filtros combinados (categoria, período, faixa de valor), limites, 422, SQL malicioso (aula 5)
  test_fluxo.py          # fluxo ponta a ponta: criar -> listar -> filtrar -> resumo -> editar -> excluir
  test_export.py         # CSV: colunas, filtros, 422, caracteres especiais, proteção contra injeção de fórmula (aula 6)
  test_dashboard.py      # dashboard HTML servido em / e /dashboard (aula 6)
  test_config.py         # GASTOS_DB_PATH e ausência de segredos no código (aula 6)
```
- Testes usam `fastapi.testclient.TestClient(app)` dentro de `with` (dispara o lifespan e cria as tabelas no banco temporário).
- Cada feature nova deve vir com testes no arquivo do seu tema; nunca criar banco próprio nem tocar `gastos.db`.

## Convenções
- Datas em ISO `YYYY-MM-DD`.
- Valores monetários com 2 casas decimais.
- `tipo` sempre `"entrada"` ou `"saida"`.
- Erros de validação: HTTP 422 com corpo `{ "erro": "<mensagem>" }`.
- Banco SQLite em arquivo local (`gastos.db`), criado na inicialização se não existir.
- Recurso inexistente: HTTP 404 com `{ "erro": "Transação não encontrada" }`.
- Mensagens de erro em português, legíveis para humanos (mapeadas em `app/main.py`); regras de validação ficam nos schemas Pydantic (`app/models.py`).
- Respostas em JSON.

## Decisões
- SQLite com `sqlite3` puro (menos dependências, SQL explícito).
- Implementar apenas o que a spec corrente pede; não adiantar features de specs futuras.
- Formato das mensagens de erro (sempre `{ "erro": "<mensagem>" }`, uma por resposta, a do primeiro erro encontrado):
  - `valor` <= 0: "O valor deve ser maior que zero"; mais de 2 casas: "O valor deve ter no máximo 2 casas decimais"
  - `tipo`: "O tipo deve ser 'entrada' ou 'saida'"
  - `data`: "A data deve ser válida e estar no formato YYYY-MM-DD" (cobre formato errado e datas inexistentes, ex.: 2026-02-30)
  - `descricao` vazia ou só espaços: "A descrição não pode ser vazia"
  - campo ausente: "O campo '<campo>' é obrigatório"; corpo não-JSON: "O corpo da requisição não é um JSON válido"
  - id inexistente (PUT/DELETE): 404 "Transação não encontrada"
- Textos têm espaços nas pontas removidos antes de validar (`str_strip_whitespace`).
- PUT substitui todos os campos (todos obrigatórios, mesmo schema do POST).
- Ids usam `AUTOINCREMENT`: ids excluídos não são reaproveitados.
- Não existe `GET /transacoes/{id}`; só será criado se uma spec pedir.
- Categorias (aula 3):
  - `categoria_id` na transação é **opcional** (nulo permitido). Motivo: manter compatibilidade com as transações existentes e com o contrato das aulas 1–2 (POST/PUT sem categoria continuam válidos). Se informado, deve existir; senão HTTP 422 `{ "erro": "A categoria informada não existe" }`.
  - Filtrar por categoria inexistente (`GET /transacoes?categoria=...`) retorna **200 com lista vazia**, não 404. Motivo: o filtro consulta a coleção (resultado "nenhuma" é válido) e o parâmetro aceita nome ou id, o que tornaria o 404 ambíguo.
  - Tabela `categoria` (`id` AUTOINCREMENT, `nome` único sem diferenciar maiúsculas/minúsculas); `transacao.categoria_id` é FK nula. Bancos antigos são migrados na inicialização (`ALTER TABLE ... ADD COLUMN`), sem perder dados; transações antigas ficam com categoria nula.
  - Filtro `?categoria=`: valor só com dígitos = id; caso contrário = nome (a comparação ignora maiúsculas/minúsculas **só ASCII** — `COLLATE NOCASE` do SQLite — e **acentos contam**: `alimentacao` != `alimentação`, `ALIMENTAÇÃO` != `alimentação`). Categoria cujo nome seja só números só é achada pelo id.
  - Mensagens: nome repetido (422) "Já existe uma categoria com esse nome"; nome vazio (422) "O nome da categoria não pode ser vazio"; `categoria_id` não inteiro (422) "O categoria_id deve ser um número inteiro".
  - Fora de escopo até agora: editar/excluir categoria.
  - `GET /categorias` lista em ordem alfabética (sem diferenciar maiúsculas); o nome é gravado como digitado, sem espaços nas pontas. Unicidade ignora maiúsculas **só ASCII** ("Alimentacao" == "alimentacao", mas "ÇÃO" != "ção" são categorias distintas — limitação conhecida).
- Saldo e resumo (aula 4):
  - Cálculos via agregação SQL (`SUM`/`GROUP BY`/`ROUND(..., 2)` em `app/repository.py`), incluindo o saldo e o arredondamento a 2 casas, sem laços em Python; valores saem como número JSON. `saldo = entradas - saidas` e pode ser negativo.
  - `GET /saldo` considera todas as transações. `GET /resumo?mes=YYYY-MM` considera só o mês informado (pela data da transação).
  - `por_categoria` conta **somente saídas** (quebra de gastos); entradas aparecem só em `entradas`/`saldo`. Saídas sem categoria entram como `"Sem categoria"`, então a soma da quebra = `saidas`. Ordem: maior total primeiro, empate por nome.
  - `mes` é obrigatório, formato `YYYY-MM` com mês 01–12. Inválido: 422 "O mês deve estar no formato YYYY-MM (ex.: 2026-08)"; ausente: 422 "O campo 'mes' é obrigatório".
  - Mês sem transações: 200 com `entradas`, `saidas`, `saldo` = 0 e `por_categoria` = `[]`.
  - Contrato de resposta de `GET /saldo`: `{ "entradas": number, "saidas": number, "saldo": number }`.
  - Contrato de resposta de `GET /resumo?mes=YYYY-MM` (200):
    ```json
    {
      "mes": "2026-08",
      "entradas": 3000.0,
      "saidas": 380.0,
      "saldo": 2620.0,
      "por_categoria": [
        { "categoria": "alimentacao", "total": 300.0 },
        { "categoria": "transporte", "total": 50.0 },
        { "categoria": "Sem categoria", "total": 30.0 }
      ]
    }
    ```
    `mes` repete o parâmetro recebido; todos os valores são números com 2 casas (`saldo` pode ser negativo); `por_categoria` lista só saídas e é `[]` quando não há saídas no mês. Mês sem transações: `{ "mes": "2030-01", "entradas": 0.0, "saidas": 0.0, "saldo": 0.0, "por_categoria": [] }`. A ordem das chaves no JSON não faz parte do contrato.
- Filtros e testes (aula 5):
  - `GET /transacoes` aceita, todos opcionais e combinados por E: `categoria`, `data_inicio`, `data_fim`, `valor_min`, `valor_max`. Limites **inclusivos** (`data_inicio <= data <= data_fim`; `valor_min <= valor <= valor_max`). Ordem do resultado inalterada (`data` desc, `id` desc).
  - A query é montada com fragmentos SQL fixos e valores sempre vinculados (`?`); nada do usuário é concatenado ao SQL.
  - Erros (422, `{ "erro": ... }`): "A data_inicio não pode ser posterior à data_fim"; "O valor_min não pode ser maior que o valor_max"; "A data_inicio deve ser válida e estar no formato YYYY-MM-DD" (idem `data_fim`; cobre formato errado e data inexistente); "O valor_min deve ser um número maior ou igual a zero" (idem `valor_max`; cobre não numérico e negativo).
  - Categoria inexistente combinada com outros filtros continua sendo 200 com `[]`.
  - Testes: `tests/conftest.py` tem uma fixture `db` **autouse** que aponta `database.DB_PATH` para um arquivo temporário, isolando toda a suíte. Novos testes não devem criar o próprio banco nem tocar `gastos.db`. `pytest.ini` define `testpaths = tests`.
  - Robustez do filtro `categoria` (revisão da aula 5): "só dígitos" significa dígitos **ASCII** (`²` ou `١` não viram id); id acima de 2^63-1 é tratado como inexistente (200 `[]`); `categoria` vazia ou só espaços -> 422 "A categoria não pode ser vazia" (mesma regra dos demais filtros, cujos valores vazios também dão 422).
  - Parâmetro repetido na URL (ex.: `?data_inicio=a&data_inicio=b`): vale o último, sem erro.
  - `valor_min`/`valor_max` aceitam qualquer precisão decimal (não limitada a 2 casas) e notações numéricas do Decimal (`+5`, `.5`, `1e3`); `nan`/`inf` -> 422. Números finitos gigantes são válidos (ex.: `valor_min=1e999999999999` -> `[]`).
- Exportação CSV e dashboard (aula 6):
  - `GET /export.csv` aceita exatamente os mesmos filtros de `GET /transacoes` (dependência única `filtros_transacoes` em `app/routes/transacoes.py`: mesma validação e mesmas mensagens 422 `{ "erro": ... }`).
  - Formato do CSV: módulo `csv` da biblioteca padrão; separador `,`; fim de linha `\r\n`; colunas `id,data,descricao,valor,tipo,categoria_id` (campos da transação); `valor` com 2 casas (`80.50`); `categoria_id` vazio quando nulo; mesma ordem de `GET /transacoes` (data desc, id desc); sem resultados -> só o cabeçalho (200).
  - Cabeçalhos: `Content-Type: text/csv; charset=utf-8` e `Content-Disposition: attachment; filename="transacoes.csv"`. O corpo começa com BOM UTF-8 (Excel reconhece acentos); ao ler em Python use `utf-8-sig`.
  - Segurança: `descricao` que começa com `=`, `+`, `-`, `@`, tab ou CR sai com `'` na frente (evita injeção de fórmula em planilhas). Consequência: a descrição exportada difere da original nesses casos.
  - Dashboard: `GET /` e `GET /dashboard` (fora do OpenAPI) servem `app/static/dashboard.html`: saldo atual (`/saldo`), seletor de mês (padrão: mês atual) e gráfico de rosca de gastos por categoria (`/resumo?mes=`), só saídas. Dados da API entram na página só via `textContent` (sem `innerHTML`). Chart.js 4.4.7 vem de CDN (jsdelivr), **sem SRI** (limitação: depende do CDN; para ambientes restritos, hospede o arquivo em `app/static/`). Mês sem gastos mostra "Sem gastos neste mês".

## Deploy
- Configuração só por variáveis de ambiente (nenhum segredo no código; hoje o app não tem credenciais):
  - `GASTOS_DB_PATH`: caminho do arquivo SQLite (padrão: `gastos.db` na raiz). Em produção aponte para um **volume/disco persistente** (SQLite em disco efêmero perde os dados a cada deploy).
  - Host e porta: `UVICORN_HOST` / `UVICORN_PORT` (nativas do uvicorn) ou `--host/--port`; `Dockerfile` e `Procfile` usam `$PORT` (padrão 8000 no Docker).
  - `.env.example` documenta as variáveis; `.env` está no `.gitignore`.
- Rodar sem Docker: `GASTOS_DB_PATH=/dados/gastos.db uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- Docker: `docker build -t controle-gastos .` e `docker run -p 8000:8000 -v gastos-dados:/data controle-gastos` (o banco fica em `/data/gastos.db`).
- Plataformas estilo Heroku/Render/Railway: `Procfile` (`web: uvicorn app.main:app --host 0.0.0.0 --port $PORT`) + disco persistente para `GASTOS_DB_PATH`.
- Não há autenticação: não exponha o app com dados reais na internet sem uma camada de proteção (fora do escopo; extensão futura). A publicação em um provedor específico não está feita neste repositório.

### Passo a passo de deploy
1. **Escolha onde rodar** e garanta um disco/volume persistente para o SQLite (VPS, Docker com volume, ou PaaS com disco persistente).
2. **Defina as variáveis de ambiente** no painel da hospedagem (ou num `.env` local copiado de `.env.example`, nunca versionado):
   | Variável | Para quê | Exemplo |
   |---|---|---|
   | `GASTOS_DB_PATH` | arquivo do banco (no volume persistente) | `/data/gastos.db` |
   | `PORT` (PaaS/Docker/Procfile) ou `UVICORN_PORT` | porta do servidor | `8000` |
   | `UVICORN_HOST` | interface de rede (`0.0.0.0` para aceitar conexões externas) | `0.0.0.0` |
3. **Suba o app** (escolha uma):
   - Direto: `GASTOS_DB_PATH=/data/gastos.db uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`
   - Docker: `docker build -t controle-gastos .` e `docker run -d -p 8000:8000 -e PORT=8000 -v gastos-dados:/data controle-gastos`
   - PaaS: aponte para o repositório; o `Procfile` já define o comando de start.
4. **Confira**: `GET /health` -> `{"status":"ok"}`; abra `/` (dashboard) e `/docs`; `GET /export.csv` deve baixar o CSV. O banco e as tabelas são criados na primeira inicialização.
5. **Backup**: copie periodicamente o arquivo de `GASTOS_DB_PATH` (é o único estado do app).
- Limitações conhecidas: sem autenticação (não exponha dados reais sem proteção), uma única instância (SQLite em arquivo), dashboard depende do CDN do Chart.js.
- Status: o `Dockerfile` ainda **não foi testado** (não havia Docker na máquina de desenvolvimento); o modo "direto" foi verificado com `GASTOS_DB_PATH`, `UVICORN_HOST` e `UVICORN_PORT` definidos por ambiente.

