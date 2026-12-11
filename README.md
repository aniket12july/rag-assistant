![CI](https://github.com/aniket12july/rag-assistant/actions/workflows/ci.yml/badge.svg)

Live demo: https://rag-assistant-zwzc.onrender.com/docs (free tier, so the first request can take about a minute to wake)
# RAG Assistant

A small REST service that answers questions from documents you upload. You upload `.txt`, `.md` or `.pdf` files, the service splits them into chunks and stores their embeddings, and `/ask` retrieves the most relevant chunks and has a language model answer from them, with the source passages returned alongside the answer.

It runs with no API key (local embeddings, extractive answers) and switches to OpenAI or Anthropic through environment variables.

## How it works

```
upload -> extract text -> chunk -> embed -> SQLite (text + vectors)
ask    -> embed question -> cosine search (top k) -> LLM answers from passages -> answer + sources
```

- `app/chunking.py`: paragraph-aware chunking with word-boundary overlap for long paragraphs
- `app/embeddings.py`: `HashingEmbedder` (offline, word-overlap matching) and `OpenAIEmbedder` (semantic)
- `app/store.py`: SQLite storage with brute-force cosine search in NumPy
- `app/llm.py`: `ExtractiveGenerator`, `OpenAIGenerator`, `AnthropicGenerator`
- `app/service.py`: ingestion and question answering
- `app/main.py`: FastAPI app, optional `X-API-Key` authentication

Model names are never hardcoded. Set `LLM_MODEL` and `EMBEDDING_MODEL` to current names from your provider.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:create_app --factory --reload
```

To load settings from a `.env` file, add `--env-file .env` to the uvicorn command. The app reads environment variables only and does not load `.env` by itself (Docker Compose does load it).

Open http://localhost:8000/docs for the interactive API, or use curl:

```bash
curl -F "file=@sample_docs/northwind_handbook.md" localhost:8000/documents
curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
  -d '{"question": "How many days of annual leave do employees get?"}'
```

## Use a real language model

Copy `.env.example` to `.env`, set values like the ones below, and start the server with `--env-file .env`:

```
LLM_PROVIDER=anthropic          # or openai
LLM_MODEL=<current model name>
ANTHROPIC_API_KEY=...
EMBEDDING_PROVIDER=openai       # semantic search; local embeddings only match shared words
EMBEDDING_MODEL=<current embedding model name>
OPENAI_API_KEY=...
```

Any OpenAI-compatible provider also works: set `LLM_PROVIDER=openai`, `OPENAI_BASE_URL` and the provider's key. Answer generation has been tested this way with Google Gemini's OpenAI-compatible endpoint.

If you change the embedding provider or model, re-upload your documents. Vectors from different embedders are stored separately and are never compared.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness check (no auth) |
| POST | `/documents` | Upload a file (multipart field `file`). Returns 201, or 200 with `"duplicate": true` if identical content is already indexed |
| GET | `/documents` | List documents |
| DELETE | `/documents/{id}` | Delete a document and its chunks |
| POST | `/ask` | `{"question": "...", "top_k": 4}` returns `answer` and `sources` |

Set `API_KEY` to require an `X-API-Key` header on everything except `/health`.

## Tests, lint and evaluation

```bash
ruff check . && ruff format --check .
pytest -q
python scripts/evaluate.py
```

The evaluation ingests `sample_docs/` into a throwaway database and checks whether the expected phrase appears in the retrieved chunks for each of 14 questions in `eval/questions.json`. Results with the offline hashing embedder:

| Chunk size / overlap | top_k | Hit rate | MRR |
| --- | --- | --- | --- |
| 300 / 50 | 1 | 12/14 (86%) | 0.86 |
| 300 / 50 | 3 | 14/14 (100%) | 0.93 |
| 800 / 100 (default) | 4 | 14/14 (100%) | 1.00 |

Treat these numbers with care. The sample handbook is about 3,000 characters, so the default settings produce only five chunks and top 4 of 5 is an easy test. The questions also reuse words from the text, which favors the hashing embedder. The evaluation is useful for comparing settings and catching regressions, not as a benchmark. Add your own documents and questions to make it meaningful.

## Docker

```bash
docker compose up --build
```

The image uses a slim Python base, runs as a non-root user, stores data in the `/data` volume, and listens on `$PORT` (default 8000). Free deployment on Render is described in `docs/deploy-render.md`, and an AWS outline is in `docs/deploy-aws.md`.

Settings for public demos: `PUBLIC_ASK=true` leaves `/ask` open while uploads and deletes still need `API_KEY`, `ASK_RATE_LIMIT_PER_MINUTE` caps total questions per minute to protect model quota, and `SEED_DIR` indexes a folder of documents at startup (already-indexed files are skipped).

## Limitations

- Brute-force search is fine for thousands of chunks, not millions. For larger corpora, use a vector index or PostgreSQL with pgvector.
- Scanned PDFs without a text layer return no text and are rejected as empty.
- There is no streaming, conversation memory or per-user access control. One API key protects the whole service.
- The OpenAI and Anthropic code paths are covered by interface tests with a fake generator, but have not been run against the live APIs.

## Ideas for next versions

- Hybrid search (keyword plus vector) and a reranking step
- Streaming answers
- A Microsoft Graph connector to index mail or files
- Push the Docker image to ECR from CI and deploy automatically
