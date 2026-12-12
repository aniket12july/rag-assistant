![CI](https://github.com/aniket12july/rag-assistant/actions/workflows/ci.yml/badge.svg)

**Live application:** https://rag-assistant-zwzc.onrender.com/  
**API documentation:** https://rag-assistant-zwzc.onrender.com/docs  
The free service may take around a minute to wake after inactivity. Uploaded files are not persistent on Render Free; see [deployment notes](docs/deploy-render.md).

# RAG Assistant

**An end-to-end Retrieval-Augmented Generation (RAG) application built with FastAPI, React, hybrid retrieval, and optional cross-encoder reranking.**

Upload PDF, Markdown, or plain-text documents, ask questions about their contents, and inspect the passages used to produce each answer. The project focuses on retrieval quality, grounded responses, operational visibility, and a lightweight local-first setup.

[**Try the live application**](https://rag-assistant-zwzc.onrender.com/) · [**Explore the API**](https://rag-assistant-zwzc.onrender.com/docs) · [**View the source code**](https://github.com/aniket12july/rag-assistant)

> **Deployment note:** The application is hosted on Render's free service, so the first request after inactivity may take around a minute. Uploaded files are not persistent on Render Free; see [deployment notes](docs/deploy-render.md).

The default configuration runs locally without external API credentials using hashing-based embeddings and extractive answers. Optional OpenAI-compatible or Anthropic language-model integrations provide generated answers, OpenAI embeddings provide semantic vectors, and an optional local cross-encoder can rerank retrieved passages.

## At a glance

| Area | Implementation |
| --- | --- |
| Backend | Python, FastAPI, Pydantic |
| Frontend | React, Vite |
| Retrieval | Vector similarity + BM25-style lexical search + Reciprocal Rank Fusion (RRF) |
| Reranking | Optional Sentence Transformers cross-encoder |
| Storage | SQLite with locally stored chunk vectors |
| Model integrations | Local hashing embeddings and extractive answers by default; optional OpenAI-compatible embeddings / LLMs and Anthropic generation |
| Quality checks | 34-question retrieval regression set and a hybrid-vs-reranker comparison script |
| Engineering | Pytest, Ruff, GitHub Actions, Docker |

## What this project demonstrates

- **RAG pipeline design:** document extraction, paragraph-aware chunking, embedding, hybrid retrieval, optional reranking, and grounded answer generation.
- **Retrieval engineering:** combines lexical and semantic ranking with RRF, then optionally applies a cross-encoder to reorder candidate passages.
- **Evaluation-driven development:** includes repeatable scripts to measure retrieval hit rate and MRR, and to compare retrieval with and without reranking on the same question set.
- **Backend reliability basics:** API-key protection, request IDs, rate limiting, health/readiness checks, structured request traces, and per-stage latency measurements.
- **Full-stack delivery:** React interface, FastAPI service, Docker packaging, automated tests, lint/format checks, and CI.

## Key engineering decisions

- **Local-first defaults:** the app can run without hosted model credentials using hashing-based embeddings and extractive answers. Hosted providers are optional.
- **Hybrid retrieval instead of vector-only search:** lexical search can help with exact names and terms, while vector similarity can help with semantic matches. RRF combines rankings without directly comparing scores from different methods.
- **Reranking is optional:** the cross-encoder is loaded lazily and disabled by default because it adds model download, memory, and CPU costs.
- **Evaluation uses a temporary database:** the included scripts index sample documents in a temporary SQLite database, keeping evaluation separate from application data.
- **Limitations are explicit:** the project documents where the current implementation is suitable (a modest document collection and a small regression dataset) and where further work is needed.

## Features

- **React web application:** chat with your documents, upload and manage files, inspect retrieved passages, and monitor pipeline metrics.
- **Document ingestion:** upload `.pdf`, `.md`, and `.txt` files through the API or web application.
- **PDF text extraction:** extract text from ordinary text-based PDFs with `pypdf`. Scanned/image-only PDFs are not OCR-processed.
- **Chunking:** paragraph-aware text chunking with configurable size and overlap.
- **Duplicate detection:** content fingerprints prevent identical documents from being indexed repeatedly for the same embedding model and chunk settings.
- **Hybrid retrieval:** combine vector similarity and BM25-style lexical ranking using Reciprocal Rank Fusion (RRF).
- **Optional cross-encoder reranking:** rerank a larger candidate pool locally with Sentence Transformers. Disabled by default.
- **Grounded answer generation:** use extractive answers by default, or configure OpenAI-compatible or Anthropic models.
- **Source attribution:** return the retrieved passages, filenames, document IDs, chunk positions, and scores.
- **Document management:** list and delete indexed documents.
- **Evaluation:** evaluate retrieval against 34 questions in the included fictional handbook dataset.
- **Operational basics:** API-key protection, optional public question endpoint, rate limiting, health/readiness endpoints, request IDs, per-stage latency metrics, structured request traces, Docker support, and a Render deployment guide.

## Application screenshots

The deployed interface includes document chat, source-grounded answers, document management, and pipeline monitoring.

| Chat workspace | Grounded answers |
| --- | --- |
| ![NexusRAG chat workspace](docs/images/application-overview.webp) | ![Grounded answer with retrieved sources](docs/images/grounded-answers.webp) |

| Knowledge base | Pipeline observability |
| --- | --- |
| ![Document knowledge base](docs/images/knowledge-base.webp) | ![RAG pipeline observability dashboard](docs/images/pipeline-observability.webp) |

## Architecture

```mermaid
flowchart TD
    A[PDF / TXT / MD upload] --> B[Text extraction]
    B --> C[Paragraph-aware chunking]
    C --> D[Embedding generation]
    D --> E[(SQLite: chunks and vectors)]

    Q[User question] --> V[Query embedding]
    Q --> L[BM25-style lexical search]
    V --> R[Vector search]
    E --> R
    E --> L
    R --> F[Reciprocal Rank Fusion]
    L --> F
    F --> G[Candidate passages]
    G --> H{Reranker enabled?}
    H -->|Yes| I[Cross-encoder reranking]
    H -->|No| J[Top passages]
    I --> J
    J --> K[LLM / extractive answer]
    K --> O[Answer + source passages]
```

## Retrieval pipeline

1. The question is embedded using the configured embedding provider.
2. The store ranks chunks using vector similarity and BM25-style lexical matching.
3. Reciprocal Rank Fusion combines the two ranked lists. It combines ranks rather than comparing raw scores from different retrieval methods.
4. If cross-encoder reranking is enabled, the top `RERANKER_CANDIDATES` passages are scored against the question and reordered.
5. The first `top_k` passages are sent to the answer generator.
6. The response includes the answer and its source passages.

The `score` returned by the API is the fused retrieval score when reranking is disabled, and the cross-encoder relevance score when reranking is enabled. These scores are not calibrated probabilities and should not be compared across modes.

## Engineering workflow and quality checks

The GitHub Actions workflow runs on pushes to `main` and pull requests. It installs the Python 3.12 development dependencies, runs Ruff linting and formatting checks, executes the pytest suite, runs the 34-question retrieval evaluation, and builds the Docker image.

Run the same checks locally before pushing changes:

```bash
ruff check .
ruff format --check .
pytest -q
python scripts/evaluate.py
```

## Project structure

```text
frontend/
  src/main.jsx       React application and views
  src/styles.css     application styling
  vite.config.js     development API proxy
app/
  chunking.py       paragraph-aware chunking
  config.py         environment settings and validation
  embeddings.py     local hashing and OpenAI embedding providers
  llm.py            extractive, OpenAI-compatible and Anthropic generators
  main.py           FastAPI routes and request handling
  ratelimit.py      in-memory question rate limiter
  reranking.py      optional lazy-loaded cross-encoder reranker
  schemas.py        API request and response models
  service.py        ingestion, retrieval and answer orchestration
  store.py          SQLite persistence, vector search, lexical search and RRF
scripts/
  evaluate.py             retrieval evaluation
  compare_reranking.py    hybrid-only vs cross-encoder comparison
tests/                    automated tests
sample_docs/              fictional handbook used by the demo and evaluation
eval/questions.json       34 expected-answer retrieval checks
docs/                     deployment guides
```

## Run locally

Python 3.12 is used by CI. The React frontend requires Node.js 20 or newer.

### 1. Install frontend dependencies

```powershell
cd frontend
npm install
cd ..
```

### 2. Create a Python environment and install dependencies

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

macOS/Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

### 3. Start the backend and frontend

Terminal 1 — FastAPI backend:

```bash
uvicorn app.main:create_app --factory --reload --env-file .env
```

Terminal 2 — React development server:

```bash
cd frontend
npm run dev
```

Open http://127.0.0.1:5173 for the application. Vite proxies API requests to FastAPI at port 8000. The interactive API documentation remains at http://127.0.0.1:8000/docs.

### Production build

```bash
cd frontend
npm run build
cd ..
```

FastAPI serves the built React application from `/` when `frontend/dist` exists. The Dockerfile builds the frontend and packages it with the API, so Render's existing Docker deployment serves both from the same URL.

The application reads environment variables. To use a `.env` file, install/use the Uvicorn dotenv support and start with:

```bash
uvicorn app.main:create_app --factory --reload --env-file .env
```

Copy `.env.example` to `.env` to see the available settings. The default setup needs no API key and uses local hashing embeddings with extractive answers. If `API_KEY` is configured, enter that backend key using the key icon in the web application; do not enter your Gemini provider key there.

## Upload and ask questions

Upload a Markdown file:

```bash
curl -F "file=@sample_docs/northwind_handbook.md" http://localhost:8000/documents
```

Upload a PDF:

```bash
curl -F "file=@./handbook.pdf" http://localhost:8000/documents
```

Ask a question:

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"How many days of annual leave do employees receive?","top_k":4}'
```

Example response shape:

```json
{
  "answer": "Employees receive 28 days of annual leave.",
  "sources": [
    {
      "document_id": 1,
      "filename": "northwind_handbook.md",
      "chunk_position": 3,
      "score": 0.03,
      "text": "Full-time employees receive 28 days..."
    }
  ]
}
```

The exact answer and scores depend on the configured models and indexed documents. Each `/ask` response also includes an `X-Request-ID` header for tracing that request.

## Configure a language model and semantic embeddings

Copy `.env.example` to `.env`.

For an OpenAI-compatible answer model:

```env
LLM_PROVIDER=openai
LLM_MODEL=<provider-model-id>
OPENAI_API_KEY=<your-api-key>
```

For Anthropic answer generation:

```env
LLM_PROVIDER=anthropic
LLM_MODEL=<provider-model-id>
ANTHROPIC_API_KEY=<your-api-key>
```

For semantic embeddings:

```env
EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=<embedding-model-id>
OPENAI_API_KEY=<your-api-key>
```

An OpenAI-compatible endpoint can be configured with `OPENAI_BASE_URL`, for example Google's Gemini OpenAI-compatible endpoint. Set the model ID and API key issued by the provider. The project uses the OpenAI SDK for this compatible route.

If you change the embedding provider or model, re-upload documents so their vectors are generated with the new embedder. Vectors from different embedding models are stored separately and are not mixed in one search.

## Enable cross-encoder reranking locally (optional)

Cross-encoder reranking is optional and disabled by default. It adds PyTorch and Sentence Transformers, so it can use substantially more RAM, CPU, disk space, and startup/download time than the default configuration.

Install the extra dependencies:

```powershell
python -m pip install -r requirements-reranker.txt
```

Enable it in the current PowerShell session:

```powershell
$env:RERANKER_PROVIDER = "cross_encoder"
$env:RERANKER_CANDIDATES = "20"
```

Optionally choose a different Sentence Transformers cross-encoder model:

```powershell
$env:RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
```

Start the API:

```powershell
uvicorn app.main:create_app --factory --reload
```

The model is loaded lazily when the first question invokes reranking. The initial use downloads the model if it is not already cached. The default configuration (`RERANKER_PROVIDER=none`) does not import or load the optional model.

`RERANKER_CANDIDATES` controls how many hybrid-search results are passed to the reranker before the final `top_k` passages are selected. It must be at least `TOP_K` and no greater than 100.

### Compare retrieval before and after reranking

With the optional dependencies installed, run:

```powershell
python scripts/compare_reranking.py
```

The script indexes the included sample documents in a temporary database, evaluates the same question set against hybrid retrieval alone and hybrid retrieval followed by cross-encoder reranking, and reports:

- **Hit@1:** whether a relevant passage is ranked first.
- **Hit@k:** whether a relevant passage appears within the configured top-k results.
- **MRR:** mean reciprocal rank of the first relevant passage within top-k.

Do not assume reranking improves every metric. Compare the measured results for your dataset and model.

The evaluation checks whether each question's expected text phrase appears in the retrieved passages. It reports Hit@1, Hit@k, and MRR; it is a lightweight regression check rather than a human-judged relevance benchmark. The reranking comparison uses the same phrase-match approach for both retrieval configurations.

The standard evaluation script remains:

```bash
python scripts/evaluate.py
```

It evaluates the configured hybrid retrieval path without enabling a cross-encoder.

## API endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Liveness check; no authentication |
| `GET` | `/ready` | Checks SQLite readiness; no authentication |
| `GET` | `/observability/stats` | Process-local request and per-stage metrics; uses the same API-key protection as document management |
| `POST` | `/documents` | Upload one file using multipart field `file` |
| `GET` | `/documents` | List indexed documents |
| `DELETE` | `/documents/{document_id}` | Delete a document and its chunks |
| `POST` | `/ask` | Ask a question and receive an answer with sources |
| `GET` | `/docs` | Interactive Swagger API documentation |

Upload responses use HTTP 201 for a newly indexed document and HTTP 200 when duplicate content is detected. Unsupported file types return 415, invalid/empty documents return 422, and files exceeding `MAX_UPLOAD_MB` return 413.

Set `API_KEY` to require an `X-API-Key` header for document management and, by default, `/ask`. `PUBLIC_ASK=true` makes `/ask` public while uploads and deletes remain protected. `ASK_RATE_LIMIT_PER_MINUTE` sets an in-memory per-process question limit; `0` disables it.

## Observability

Every `/ask` request receives an `X-Request-ID` response header. The application records elapsed time for query embedding, hybrid retrieval, optional reranking, and answer generation. It emits one structured JSON trace log per request with stage timings, total measured time, source chunk references (document ID, chunk position, and score), and the failed stage and exception type (if an error occurred).

Inspect aggregate process-local metrics at `GET /observability/stats`. The endpoint is protected by `API_KEY` when configured. Metrics are held in memory for the lifetime of the process; the endpoint includes the latest 100 request traces. They reset when the process restarts and are not shared between multiple workers or instances. Prompts and retrieved document text are not included in traces.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATA_DIR` | `./data` | Directory containing the SQLite database |
| `EMBEDDING_PROVIDER` | `local` | `local` hashing embeddings or `openai` |
| `EMBEDDING_MODEL` | empty | Required for OpenAI embeddings |
| `LLM_PROVIDER` | `extractive` | `extractive`, `openai`, or `anthropic` |
| `LLM_MODEL` | empty | Required for hosted LLM providers |
| `OPENAI_API_KEY` | empty | OpenAI or compatible-provider key |
| `OPENAI_BASE_URL` | empty | Optional OpenAI-compatible API base URL |
| `ANTHROPIC_API_KEY` | empty | Anthropic API key |
| `API_KEY` | empty | Optional API authentication key |
| `PUBLIC_ASK` | `false` | Allow unauthenticated `/ask` requests |
| `ASK_RATE_LIMIT_PER_MINUTE` | `0` | In-memory request limit; zero disables it |
| `TOP_K` | `4` | Number of passages returned to answer generation (1–20) |
| `CHUNK_SIZE` | `800` | Chunk size in words |
| `CHUNK_OVERLAP` | `100` | Chunk overlap in words |
| `MAX_UPLOAD_MB` | `10` | Maximum upload size |
| `SEED_DIR` | empty | Optional directory indexed at application startup |
| `RERANKER_PROVIDER` | `none` | `none` or `cross_encoder` |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Sentence Transformers model name |
| `RERANKER_CANDIDATES` | `20` | Hybrid candidates passed to reranking |

## Tests, linting and evaluation

GitHub Actions runs linting, formatting, tests, retrieval evaluation, and a Docker build. The evaluation uses 34 questions derived from the included fictional handbook. It is a small regression dataset, not an independent benchmark or evidence of production retrieval quality. Add separate documents and human-written questions before drawing broader conclusions.

## Docker

Build and start with Docker Compose:

```bash
docker compose up --build
```

The Docker image uses a slim Python base image, runs as a non-root user, stores data under `/data`, and listens on `$PORT` (default 8000). The default image intentionally does not install the optional cross-encoder dependencies.

## Deployment

- [Render deployment guide](docs/deploy-render.md)
- [AWS deployment notes](docs/deploy-aws.md)

Keep cross-encoder reranking disabled on small/free hosting instances unless you have verified available memory and CPU. The default `RERANKER_PROVIDER=none` keeps the deployed application on the existing lightweight retrieval path.

## Limitations and security notes

- PDF support extracts embedded text only. Scanned PDFs need OCR before they can be indexed; OCR is not implemented.
- The local hashing embedder is lexical and does not understand semantic similarity. Configure a semantic embedding provider for that capability.
- SQLite search uses brute-force vector comparison and is intended for modest collections, not millions of chunks. A vector database or PostgreSQL with pgvector would be a later scaling option.
- The in-memory rate limiter is per process and resets on restart; it is not a distributed quota system.
- One API key protects the service as a whole. There is no per-user document ownership or access control.
- There is no streaming response or conversation memory.
- Retrieved document text is untrusted input. The prompt asks the generator to use it as reference material, but this does not eliminate prompt-injection risk. Test with adversarial documents before handling sensitive data.
- The evaluation set is small and based on the included sample handbook; metrics should not be generalized to unrelated corpora.
- Hosted provider behavior, model availability, pricing, and free-tier limits can change. Check the provider's current documentation before deployment.

## Possible future improvements

- OCR for scanned PDFs.
- Persistent metrics and distributed tracing across restarts and multiple instances.
- Streaming answers and conversation memory.
- Per-user authentication and document permissions.
- A persistent vector index for larger corpora.
- Broader, independently authored evaluation datasets and relevance judgments.
- Additional document connectors and automated deployment workflows.
