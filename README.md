# Agentic-RAG-System

An IT support copilot that answers from a private company knowledge base first and falls back to live web search only when the retrieved evidence is too weak to answer. The decision flow is a LangGraph state machine, and every step it takes is shown in the UI and written to an audit log.

Built with FastAPI, LangGraph, OpenAI, Pinecone and Tavily.

## How it works

Each question runs through this graph (`app/rag/workflow.py`):

```mermaid
flowchart TD
    Q([Question]) --> R{Route}
    R -- "greeting / small talk" --> D[Direct answer]
    R -- "IT question" --> K[Retrieve from Pinecone KB]
    K --> GK{Grade KB evidence}
    GK -- "good" --> AK[Answer from private KB]
    GK -- "weak" --> W[Tavily web search]
    W --> GW{Grade web evidence}
    GW -- "good" --> AW[Answer from web, flagged as external]
    GW -- "weak, retries left" --> RW[Rewrite query]
    RW --> K
    GW -- "weak, no retries left" --> I[Insufficient evidence]
```

1. **Route** – an LLM call classifies the message as `kb` (IT/support question) or `direct` (greeting, thanks, casual chat).
2. **Retrieve** – the top `TOP_K` chunks are pulled from the Pinecone index.
3. **Grade** – an LLM grader marks the retrieved evidence `good` or `weak`.
4. **Web fallback** – weak KB evidence triggers a Tavily search, which is graded the same way.
5. **Rewrite and retry** – if the web evidence is also weak, the question is rewritten and the loop runs again, up to `MAX_RETRIES` times.
6. **Grounded answer** – the answer is generated only from the evidence that passed grading and is labelled with its source: `private_kb`, `web_search`, `direct` or `insufficient_evidence`.

If nothing passes grading, the agent says so and points the user to the help desk instead of guessing.

## Features

- Private-knowledge-first answering with a graded web fallback
- Agent trace panel showing each routing, retrieval and grading decision
- Source citations for KB documents and web results
- Document ingestion from the UI or API: PDF, TXT, Markdown and DOCX
- Pinecone serverless index created automatically on first use
- SQLite audit log of every question, the source used and the full trace

## Tech stack

| Layer | Tool |
| --- | --- |
| API and UI server | FastAPI, Uvicorn, Jinja2 |
| Agent orchestration | LangGraph |
| LLM and embeddings | OpenAI (`gpt-4o-mini`, `text-embedding-3-small` by default) |
| Vector store | Pinecone (serverless, cosine) |
| Web search | Tavily |
| Audit log | SQLite |
| Frontend | HTML, CSS, vanilla JavaScript |

## Project structure

```
Agentic-RAG-System/
├── app/
│   ├── main.py              # FastAPI app, static files, home page
│   ├── api/routes.py        # /api/health, /api/chat, /api/ingest
│   ├── core/
│   │   ├── config.py        # Settings loaded from .env
│   │   └── logging.py       # Logging setup
│   ├── rag/
│   │   ├── state.py         # Graph state and structured-output schemas
│   │   ├── vectorstore.py   # Pinecone index, embeddings, retriever
│   │   └── workflow.py      # LangGraph nodes, edges and ask()
│   └── services/
│       ├── audit.py         # SQLite audit log
│       └── ingestion.py     # File loaders and chunking
├── data/sample_kb/          # Sample IT handbook and service desk runbook
├── static/                  # CSS and JavaScript
├── templates/index.html     # Chat UI
├── uploads/                 # Files uploaded through /api/ingest
├── ingest_sample_kb.py      # Indexes data/sample_kb into Pinecone
└── run.py                   # Starts the server
```

## Getting started

### Prerequisites

- Python 3.10 or newer (developed on 3.11)
- API keys for [OpenAI](https://platform.openai.com/), [Pinecone](https://www.pinecone.io/) and [Tavily](https://tavily.com/)

### 1. Clone and install

```bash
git clone https://github.com/Dpk021/Agentic-RAG-System.git
cd Agentic-RAG-System

conda create -n agentRAG python=3.11 -y
conda activate agentRAG

pip install fastapi "uvicorn[standard]" jinja2 python-multipart pydantic-settings \
    langgraph langchain-openai langchain-pinecone pinecone langchain-tavily \
    langchain-community langchain-text-splitters pypdf python-docx
```

### 2. Configure

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=your-openai-key
PINECONE_API_KEY=your-pinecone-key
TAVILY_API_KEY=your-tavily-key
ADMIN_API_KEY=choose-a-secret-for-uploads
```

Optional settings and their defaults:

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_MODEL` | `gpt-4o-mini` | Chat model for routing, grading and answering |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `PINECONE_INDEX_NAME` | `industry-agentic-rag-kb` | Index name, created if missing |
| `PINECONE_NAMESPACE` | `company-it-kb` | Namespace inside the index |
| `TOP_K` | `4` | Chunks retrieved per query |
| `MAX_RETRIES` | `1` | Query rewrites before giving up |
| `ADMIN_API_KEY` | `change-me` | Key required to upload documents |

### 3. Index the sample knowledge base

```bash
python ingest_sample_kb.py
```

This chunks the two documents in `data/sample_kb/`, embeds them and writes them to Pinecone. The index is created on the first run (serverless, AWS `us-east-1`).

### 4. Run

```bash
python run.py
```

Open http://127.0.0.1:8080.

## Usage

Three questions that exercise the different paths:

| Question | Expected path |
| --- | --- |
| How do I connect to the company VPN? | Answered from the private KB |
| What is the latest Microsoft Teams outage guidance? | KB evidence is weak, so web search is used |
| Hi, thanks for the help | Direct answer, no retrieval |

To add your own documents, click **+ Add Company Document**, enter the admin key and choose a file. It is chunked (900 characters, 120 overlap), embedded and indexed straight away.

## API

### `GET /api/health`

```json
{"status": "ok", "service": "IT Support Agentic RAG"}
```

### `POST /api/chat`

```bash
curl -X POST http://127.0.0.1:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What is our password reset policy?"}'
```

The response has these fields:

| Field | Content |
| --- | --- |
| `answer` | The generated answer |
| `source_used` | `private_kb`, `web_search`, `direct` or `insufficient_evidence` |
| `trace` | Ordered list of the steps the agent took |
| `citations` | KB file names or web titles and URLs |
| `rewritten_query` | The final query used, which differs from the question only after a rewrite |

### `POST /api/ingest`

```bash
curl -X POST http://127.0.0.1:8080/api/ingest \
  -H "X-Admin-Key: your-admin-key" \
  -F "file=@handbook.pdf"
```

Accepts `.pdf`, `.txt`, `.md` and `.docx`. Returns the file name and the number of chunks indexed.

## Audit log

Every chat request is recorded in `data/audit.db` (table `query_audit`) with a UTC timestamp, the question, the source used and the trace as JSON.

```bash
sqlite3 data/audit.db "SELECT created_at, source_used, question FROM query_audit ORDER BY id DESC LIMIT 10;"
```

## Known limitations

- Each question is answered on its own; there is no conversation memory.
- Ingesting the same file twice stores its chunks twice.
- Changing `EMBEDDING_MODEL` to a model with a different vector size deletes and recreates the Pinecone index, so all documents must be ingested again.
- Only `/api/ingest` is protected, and only by a shared key. `/api/chat` is open, so do not expose the server publicly as it is.

## License

Apache License 2.0. See [LICENSE](LICENSE).
