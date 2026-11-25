# Connecting your own language model

The language model is **configuration, not code**. Set it in `.env` and restart
(`docker compose up -d`). The rest of the system never sees which provider is behind it.

The system needs two kinds of models from the provider:

- a **chat model** - reads documents into structured data, and answers questions using tools
- an **embedding model** - turns contract sections and questions into vectors for search

## Option 1 - Google Gemini (default)

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key            # from https://aistudio.google.com
# optional:
LLM_MODEL=gemini-3.5-flash-lite
LLM_EMBEDDING_MODEL=gemini-embedding-001
```

Note: on Gemini's free tier, Google may use what you send to improve its models.
Do not use it with real documents - see [PRIVACY.md](PRIVACY.md).

## Option 2 - any OpenAI-compatible API

Many providers and local tools speak the same API format as OpenAI. One adapter covers them all;
only the address, model names and key change.

### A local model with Ollama - nothing leaves your machine

This is the recommended setup for checking **real** documents.

**Hardware:** a 7B chat model needs about 5-6 GB of memory on top of Docker - plan for
16 GB RAM or more, ideally with a GPU. On a typical 8 GB laptop it will be very slow; smaller
models run, but are weak at Hebrew and exact extraction.

1. Install [Ollama](https://ollama.com) and pull a chat model and a **multilingual** embedding model
   (the documents are in Hebrew - English-only embedding models search them poorly):
   ```bash
   ollama pull qwen2.5:7b
   ollama pull bge-m3
   ```
2. In `.env`:
   ```env
   LLM_PROVIDER=openai-compatible
   LLM_BASE_URL=http://host.docker.internal:11434/v1   # Ollama on your computer, seen from Docker
   LLM_MODEL=qwen2.5:7b
   LLM_EMBEDDING_MODEL=bge-m3
   EMBEDDING_DIMENSIONS=1024                           # bge-m3 returns 1024 numbers
   DEMO_MODE=false                                     # allow uploads and free questions
   ```
3. Rebuild the search index for the new embedding size (see below):
   ```bash
   docker compose up -d
   docker compose run --rm backend python -m scripts.index_documents --reset
   ```

These local models were **not** evaluated as part of this project. Before trusting any model,
measure it on the same synthetic cases:

```bash
docker compose run --rm backend python -m scripts.run_evals --set basic
docker compose run --rm backend python -m scripts.run_evals --set hard
```

### OpenAI (GPT)

```env
LLM_PROVIDER=openai-compatible
LLM_API_KEY=sk-...
LLM_MODEL=gpt-...                  # a current chat model
LLM_EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=768           # text-embedding-3 models can return 768
```

### OpenRouter (Claude, Llama, Mistral and others through one key)

```env
LLM_PROVIDER=openai-compatible
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-...
LLM_MODEL=anthropic/claude-...     # see openrouter.ai/models
LLM_EMBEDDING_MODEL=...            # an embedding model the same provider offers
```

**Known limitation:** chat and embeddings currently come from the same provider. Some providers
(for example Anthropic) have no embedding model. Supporting a separate embedding provider is a
planned improvement.

## Changing the embedding model

Every embedding model "speaks its own language" of numbers - vectors from two models cannot be
compared. After changing `LLM_EMBEDDING_MODEL` or `EMBEDDING_DIMENSIONS`, rebuild the search index:

```bash
docker compose run --rm backend python -m scripts.index_documents --reset
```

`--reset` drops the `chunks` table and re-creates it with the new vector size, then indexes all
documents again.
