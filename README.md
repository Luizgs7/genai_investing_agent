# genai_investing_agent

Agente conversacional em português para consulta informativa de dados financeiros e econômicos. O projeto integra um modelo local via Ollama, ferramentas próprias da BrasilAPI/Banco Central e ferramentas externas obtidas por MCP.

O agente não recomenda compra, venda ou manutenção de ativos. Todas as respostas financeiras devem ser tratadas apenas como informação educativa.

## Funcionalidades

- Conversa em português via interface de linha de comando.
- Modelo local com suporte a tool calling e temperatura 0.
- Consulta de indicadores econômicos brasileiros:
  - Selic;
  - CDI;
  - IPCA.
- Consulta PTAX de moedas suportadas em relação ao real.
- Consulta cadastral de empresas brasileiras por CNPJ.
- Consulta de cotações e dados financeiros pelo servidor MCP Yahoo Finance.
- Persistência da conversa por usuário em SQLite.
- Redação automática de padrões de CPF nas mensagens.
- Inclusão automática de disclaimer em respostas com conteúdo financeiro.

## Tecnologias

- Python
- LangChain/LangGraph
- LangChain Ollama
- LangGraph SQLite Checkpointer
- LangChain MCP Adapters
- Ollama
- BrasilAPI
- Banco Central do Brasil, série SGS/PTAX
- Yahoo Finance MCP

## Estrutura do projeto

```text
.
├── agent/
│   ├── graph_builder.py  # Modelo, ferramentas e construção do agente
│   ├── middlewares.py    # Guardrail de CPF e disclaimer educativo
│   └── prompts.py        # Prompt de sistema
├── tools/
│   ├── custom_tools.py   # Ferramentas próprias com BrasilAPI e BCB
│   └── mcp_client.py     # Conexão com o MCP Yahoo Finance
├── main.py               # Interface CLI e checkpointer SQLite
├── requirements.txt      # Dependências Python
└── checkpoints.db        # Banco criado automaticamente durante a execução
```

## Especificações técnicas

### Modelo

O modelo configurado em `agent/graph_builder.py` é o `llama3.1`, executado pelo `ChatOllama` com `temperature=0`.

Para executar corretamente, o modelo precisa estar disponível no Ollama e possuir suporte a tool calling. Também podem ser usados modelos locais compatíveis, alterando `OLLAMA_MODEL`.

### Prompt do sistema

O prompt em `agent/prompts.py` exige que o agente:

- responda sempre em português;
- use ferramentas para dados reais, sem inventar cotações ou indicadores;
- informe limitações quando uma consulta falhar;
- não faça recomendações de compra ou venda;
- não use linguagem prescritiva de investimento;
- mantenha o conteúdo estritamente informativo.

### Ferramentas

Ferramentas próprias:

| Nome | Fonte | Dados |
| --- | --- | --- |
| `consultar_indicador_economico` | BrasilAPI/BCB | Selic, CDI e IPCA |
| `consultar_cambio` | BrasilAPI/PTAX | Cotação mais recente da moeda em BRL |
| `consultar_empresa_cnpj` | BrasilAPI | Dados cadastrais de empresa por CNPJ |

Ferramenta MCP:

| Servidor | Transporte | Finalidade |
| --- | --- | --- |
| YahooFinance | HTTP | Cotações e dados financeiros disponíveis no gateway MCP |

As ferramentas próprias são carregadas por `tools/custom_tools.py`. As ferramentas MCP são carregadas por `tools/mcp_client.py`. Falhas no servidor MCP não interrompem o agente, que continua disponível com as ferramentas próprias.

### Guardrails

- **CPF:** `PIIMiddleware` detecta o padrão `\d{3}\.?\d{3}\.?\d{3}-?\d{2}` e aplica `strategy="redact"`.
- **Disclaimer:** middleware `@after_model` identifica ativos, tickers, cotações, taxas, percentuais e valores em reais no conteúdo da última `AIMessage`.
- O texto abaixo é anexado uma única vez, ao final de respostas financeiramente relevantes:

```text
Informação apenas para fins educativos. Não constitui recomendação de investimento.
```

### Memória persistente

Cada execução cria ou reutiliza o banco `checkpoints.db` com `AsyncSqliteSaver.from_conn_string("checkpoints.db")`.

No início do programa, o nome digitado pelo usuário é normalizado com `.strip().lower()` e usado como `thread_id`. Assim, conversas com o mesmo nome podem continuar suas mensagens anteriores.

O chat usa `await agent.ainvoke(...)`, mantendo compatibilidade assíncrona com:

- `AsyncSqliteSaver`;
- LangGraph;
- `MultiServerMCPClient`;
- ferramentas MCP assíncronas.

## Pré-requisitos

1. Python 3.10 ou superior.
2. Ollama instalado e em execução.
3. Conexão com a internet para as APIs próprias e para o servidor MCP.
4. Pelo menos um modelo Ollama compatível com tool calling.

Instalar o Ollama: <https://ollama.com/>

## Instalação

### 1. Entrar no diretório do projeto

```bash
cd /Users/thiagoalves/Documents/devs/genai_investing_agent
```

Em outro sistema, substitua o caminho pelo diretório local do repositório.

### 2. Criar e ativar um ambiente virtual

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Instalar as dependências

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Preparar o modelo Ollama

Com o Ollama instalado, baixe o modelo definido no projeto:

```bash
ollama pull llama3.1
ollama serve
```

Em muitas instalações, o Ollama já inicia como serviço. O comando `ollama serve` pode ser executado em outro terminal caso o serviço ainda não esteja ativo.

Para verificar o modelo:

```bash
ollama list
```

Para testar outro modelo compatível:

```bash
ollama pull qwen2.5
```

Depois, altere `OLLAMA_MODEL` em `agent/graph_builder.py`.

## Executando

Com o ambiente virtual ativo:

```bash
python main.py
```

O programa solicitará o nome do usuário e iniciará o chat:

```text
Digite seu nome: maria
Chat iniciado. Digite 'sair' para encerrar.
Você:
```

Para encerrar, digite:

```text
sair
```

Também são aceitos `exit` e `quit`.

## Exemplos de uso

```text
Qual é a Selic atual?
```

```text
Quanto está o dólar em relação ao real?
```

```text
Consulte os dados da empresa pelo CNPJ 00.000.000/0001-91.
```

```text
Qual é a cotação atual de PETR4?
```

As respostas de cotação dependem da disponibilidade do servidor MCP Yahoo Finance e das fontes consultadas.

## Persistência e privacidade

O arquivo `checkpoints.db` é criado automaticamente na raiz do projeto e contém o histórico das conversas indexado pelo nome normalizado do usuário.

Recomendações operacionais:

- não compartilhe dados pessoais desnecessários no chat;
- adicione `checkpoints.db`, `checkpoints.db-shm` e `checkpoints.db-wal` ao `.gitignore`;
- faça backup ou exclusão do banco antes de redistribuir o projeto;
- configure usuários e nomes únicos caso o programa seja usado por várias pessoas.

## Alterando o modelo

Edite `agent/graph_builder.py`:

```python
OLLAMA_MODEL = "llama3.1"
```

Exemplos compatíveis:

```python
OLLAMA_MODEL = "qwen2.5"
```

O modelo escolhido deve responder em português e suportar chamadas de ferramentas.

## Solução de problemas

### `ModuleNotFoundError`

Confirme que o ambiente virtual está ativo e execute:

```bash
python -m pip install -r requirements.txt
```

### Ollama não disponível

Verifique se o serviço está ativo:

```bash
ollama list
ollama serve
```

Confirme que o modelo existe:

```bash
ollama pull llama3.1
```

### Ferramentas MCP não carregam

O programa segue com as ferramentas próprias quando o Yahoo Finance MCP estiver indisponível. Verifique:

- conexão com a internet;
- URL em `tools/mcp_client.py`;
- disponibilidade do gateway público;
- mensagem de aviso exibida no terminal.

### Erros de API ou dados indisponíveis

As ferramentas próprias fazem consultas externas e podem retornar um campo `erro`. Nesse caso, o agente deve informar a falha em vez de inventar valores.

### Banco SQLite bloqueado ou corrompido

Caso o programa não consiga abrir o banco, encerre outras instâncias do agente e tente novamente. Para reiniciar completamente o histórico:

```bash
rm checkpoints.db checkpoints.db-shm checkpoints.db-wal
```

Use esse comando com cautela, pois ele remove permanentemente a memória persistente.

## Limitações

- Dados externos podem estar atrasados ou indisponíveis.
- A consulta MCP depende da disponibilidade de um serviço público.
- A memória é local e não possui criptografia específica.
- O modelo local pode errar a seleção ou os argumentos de uma ferramenta.
- O middleware não substitui validação de dados nem aconselhamento profissional.
- O projeto fornece análise informativa e educativa, não recomendação de investimento.
