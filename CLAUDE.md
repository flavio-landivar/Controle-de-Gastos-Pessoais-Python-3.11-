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
- Testes: `pytest`

## Estrutura de pastas
```
app/
  main.py            # app FastAPI, lifespan (init do banco), handlers de erro 422/404, /health
  database.py        # conexão SQLite (foreign keys ligadas), criação das tabelas e migração
  models.py          # schemas Pydantic
  repository.py      # acesso a dados
  routes/
    transacoes.py    # rotas de /transacoes (inclui filtro ?categoria=)
    categorias.py    # rotas de /categorias
    relatorios.py    # GET /saldo e GET /resumo?mes=YYYY-MM
tests/               # testes pytest
spec/                # specs por aula (fonte da verdade das features)
docs/                # material de apoio
.claude/commands/    # comandos customizados (/implementar-spec)
```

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
  - Filtro `?categoria=`: valor só com dígitos = id; caso contrário = nome (sem diferenciar maiúsculas, mas **acentos contam**: `alimentacao` != `alimentação`). Categoria cujo nome seja só números só é achada pelo id.
  - Mensagens: nome repetido (422) "Já existe uma categoria com esse nome"; nome vazio (422) "O nome da categoria não pode ser vazio"; `categoria_id` não inteiro (422) "O categoria_id deve ser um número inteiro".
  - Fora de escopo até agora: editar/excluir categoria.
  - `GET /categorias` lista em ordem alfabética (sem diferenciar maiúsculas); o nome é gravado como digitado, sem espaços nas pontas. Unicidade ignora maiúsculas ("Alimentacao" == "alimentacao").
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

