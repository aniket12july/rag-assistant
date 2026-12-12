# Free deployment on Render

Render's free web service can build this project from its Dockerfile. I have not run these steps on a live account, so follow Render's own docs (https://render.com/docs/free) if a screen differs.

Know the limits before you start. A free service spins down after about 15 minutes without traffic and takes about a minute to wake up. Its local disk is wiped at every spin-down, so documents uploaded through the API disappear. That is why the demo indexes `sample_docs/` again on every start (`SEED_DIR`). Free-tier limits change, so check the current terms.

## Steps

1. Push the project to a GitHub repository. Make sure `.env` is not in it (`.gitignore` already excludes it).
2. In Render, choose New, then Web Service, and connect the repository.
3. Settings:
   - Language: Docker
   - Instance type: Free
   - Health check path: `/ready` (checks the API and SQLite store)
4. Add these environment variables. Mark the keys as secret.

   | Name | Value |
   | --- | --- |
   | `LLM_PROVIDER` | `openai` |
   | `LLM_MODEL` | the Gemini model ID you use locally |
   | `OPENAI_API_KEY` | your (new) Gemini key |
   | `OPENAI_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
   | `EMBEDDING_PROVIDER` | `local` |
   | `API_KEY` | a long random string you make up (protects uploads and deletes) |
   | `PUBLIC_ASK` | `true` (lets visitors call `/ask` without the key) |
   | `ASK_RATE_LIMIT_PER_MINUTE` | `20` (protects your free model quota) |
   | `SEED_DIR` | `sample_docs` |

5. Deploy. The Dockerfile builds the React frontend and serves it from `https://<your-service>.onrender.com/`. The API documentation remains at `https://<your-service>.onrender.com/docs`. The first request after idle time takes about a minute.

## Notes

- Anyone with the URL can spend your model quota through `/ask`. The rate limit caps this, but keep it low and use a key you can revoke.
- Free model tiers may log prompts, so only index non-sensitive documents.
- Keep `RERANKER_PROVIDER=none` on Render Free. Cross-encoder inference adds PyTorch, model storage, RAM and CPU requirements; test it locally or on a separately provisioned service first.\r\n- Persistent storage needs a paid disk or a managed database. For an always-on free machine you manage yourself, Oracle Cloud's Always Free VMs are an option, but you must set up Docker, HTTPS and updates.
