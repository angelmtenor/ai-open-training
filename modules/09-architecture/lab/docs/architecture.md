# CRM Copilot — architecture

<!-- Generated from architecture.yaml by `make diagram`. Do not edit by hand. -->

## Context

```mermaid
flowchart LR
  account_manager(["account-manager"])
  system["CRM Copilot"]
  llm_provider["llm-provider<br/>Claude API, or Ollama on your own machine"]:::external
  account_manager --> system
  system --> llm_provider
  classDef external stroke-dasharray: 5 5
```

## Containers

Arrows are calls, labelled with how long the caller waits. Dotted arrows point to the store a service owns.

```mermaid
flowchart TB
  account_manager(["account-manager"])
  subgraph layer_edge["edge — The single door from outside"]
    proxy["proxy<br/>Caddy"]
  end
  subgraph layer_apps["apps — What people and agents use"]
    web["web<br/>FastAPI + HTML"]
    chat["chat<br/>Open WebUI or LibreChat"]
    crm_mcp["crm-mcp<br/>MCP server (Python)"]
    course_mcp["course-mcp<br/>MCP server (Python)"]
  end
  subgraph layer_domain["domain — Business data and rules"]
    crm_api["crm-api<br/>FastAPI"]
  end
  subgraph layer_ai["ai — Models, retrieval and the LLM door"]
    prediction["prediction<br/>FastAPI + LightGBM"]
    rag["rag<br/>FastAPI + fastembed"]
    llm_gateway["llm-gateway<br/>FastAPI"]
  end
  subgraph layer_state["state"]
    crm_db[("crm-db<br/>Postgres")]
    vectors[("vectors<br/>Qdrant")]
    models[("models<br/>Object storage")]
  end
  llm_provider["llm-provider"]:::external
  account_manager --> proxy
  proxy -->|150 s| web
  proxy -->|300 s| chat
  web -->|120 s| crm_api
  web -->|60 s| rag
  chat -->|60 s| llm_gateway
  chat -->|30 s| crm_mcp
  chat -->|30 s| course_mcp
  crm_mcp -->|20 s| crm_api
  crm_mcp -->|20 s| rag
  course_mcp -->|20 s| rag
  crm_api -->|2 s| prediction
  crm_api -->|90 s| llm_gateway
  crm_api -.->|owns| crm_db
  prediction -.->|owns| models
  rag -->|50 s| llm_gateway
  rag -.->|owns| vectors
  llm_gateway -->|45 s| llm_provider
  classDef external stroke-dasharray: 5 5
```

| Service | Layer | Tech | Does | State | Built in |
|---|---|---|---|---|---|
| `proxy` | edge | Caddy | Routes outside traffic to the web app and the chat | stateless | module 12 |
| `web` | apps | FastAPI + HTML | Customer list, churn risk and insight pages | stateless | module 12 |
| `chat` | apps | Open WebUI or LibreChat | Chat with the Copilot; the model uses the MCP tools | stateless | module 12 |
| `crm-mcp` | apps | MCP server (Python) | CRM and knowledge-base tools for any MCP client | stateless | module 07 |
| `course-mcp` | apps | MCP server (Python) | Search and read this course | stateless | module 07 |
| `crm-api` | domain | FastAPI | Customers, tasks, notes and the insight for one account | owns crm-db | module 10 |
| `prediction` | ai | FastAPI + LightGBM | Churn risk with SHAP reasons for one customer | owns models | module 11 |
| `rag` | ai | FastAPI + fastembed | Search and cited answers over a scenario's documents | owns vectors | module 11 |
| `llm-gateway` | ai | FastAPI | The only door to LLMs — provider keys, model routing, token budget, logs | stateless | module 11 |

## Flows

### insight

> Why is Novabase Analytics at risk? Draft an email.

```mermaid
sequenceDiagram
  actor account_manager as account-manager
  participant proxy as proxy
  participant web as web
  participant crm_api as crm-api
  participant crm_db as crm-db
  participant prediction as prediction
  participant llm_gateway as llm-gateway
  participant llm_provider as llm-provider
  account_manager->>proxy: opens the customer page
  proxy->>web: GET /customers/C0754
  web->>crm_api: GET /customers/C0754/insight
  crm_api->>crm_db: read the account and its latest features
  crm_api->>prediction: POST /predict — risk 83% and SHAP reasons
  crm_api->>llm_gateway: POST /v1/messages — summary and email draft
  llm_gateway->>llm_provider: the model call
```

### follow-up

> In the chat — "Create a follow-up task for Novabase Analytics."

```mermaid
sequenceDiagram
  actor account_manager as account-manager
  participant proxy as proxy
  participant chat as chat
  participant llm_gateway as llm-gateway
  participant llm_provider as llm-provider
  participant crm_mcp as crm-mcp
  participant crm_api as crm-api
  participant crm_db as crm-db
  account_manager->>proxy: types in the chat
  proxy->>chat: the message
  chat->>llm_gateway: the model decides to call create_task
  llm_gateway->>llm_provider: the model call
  chat->>crm_mcp: create_task, after the person approves it
  crm_mcp->>crm_api: POST /tasks
  crm_api->>crm_db: insert the task
```

### course-question

> In the chat — "What do I need to finish module 04?"

```mermaid
sequenceDiagram
  actor account_manager as account-manager
  participant proxy as proxy
  participant chat as chat
  participant llm_gateway as llm-gateway
  participant llm_provider as llm-provider
  participant course_mcp as course-mcp
  participant rag as rag
  participant vectors as vectors
  account_manager->>proxy: types in the chat
  proxy->>chat: the message
  chat->>llm_gateway: the model decides to call search_course
  llm_gateway->>llm_provider: the model call
  chat->>course_mcp: search_course
  course_mcp->>rag: POST /search on the course_docs scenario
  rag->>vectors: nearest chunks
```
