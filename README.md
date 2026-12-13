# Studio Slate

A web app for Indian wedding photography studios: bookings with multi-function weddings, crew and team scheduling, billing, client album selection and AI face-matched photo delivery to guests.

- Product requirements: [V1 PRD](https://claude.ai/artifact/LjwZV9vMb463NpKfdcaBeA)
- What's built and what's next: [docs/FEATURE_MAP.md](docs/FEATURE_MAP.md)
- Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [decision records](docs/adr/README.md)

## Status

The app includes booking and team workflows, client records and enquiries, quotations and invoices, payment and expense tracking, photo delivery, and subscription management.

- **Run the studio.** Create a Query, send a quotation link to the family, and mark the booking as booked after confirming the details. Track invoices, payments and expenses in Billing and Reports.
- **Deliver photos.** Start from a booking or use Quick gallery. Upload into function folders, publish from the Gallery tab, and share the client link. Resumable uploads continue from completed parts when the browser can recover the source file.
- **Serve couples and guests.** Couples can make album selections. Guests can find their photos through an event link or the studio QR, then download their matches. Face search stays within the chosen event.
- **Set up the studio.** New studios start with solo mode. Settings includes team tools, gallery defaults, Google Drive, billing, services, packages and plans.

See the [feature map](docs/FEATURE_MAP.md) for code and test references and the [deployment guide](docs/DEPLOYMENT.md) for provider setup.

## Layout

```
backend/    FastAPI API + worker (Python 3.14, SQLAlchemy 2, Alembic, Procrastinate)
frontend/   Next.js 16 web app (React 19, Tailwind 4, shadcn/Base UI, TanStack Query)
docs/       Architecture, design docs, ADRs, feature map
ml/         Local face-model training and benchmarks (data folders are private)
```

## Quick start

See [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) for the one-time setup (local Postgres on port 5433). Then:

```bash
cd backend && uv run uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && npm run dev
```

Open http://localhost:3000. In development, OTP codes and email links appear at http://localhost:3000/api/v1/dev/outbox.

### Studio Assistant with Ollama

Start [Ollama](https://ollama.com/download) on the backend host and download the model:

```bash
ollama pull qwen3.5:4b
```

Set `ASSISTANT_PROVIDER=ollama` in `backend/.env` and restart the API. Open the chat bubble in the studio workspace and choose a reply language or use **Match my question**. Qwen3.5-4B is an [Apache-2.0 open-weight model](https://huggingface.co/Qwen/Qwen3.5-4B). This integration uses the local model tag and requires no API key.

The API uses `http://127.0.0.1:11434` by default. For a containerized backend, set `OLLAMA_BASE_URL` to an Ollama instance reachable on a private network from the API container. The assistant sends the question and permission-filtered studio records to that instance. `OLLAMA_ASSISTANT_MODEL` can override the installed model tag.

### Studio Assistant help and operations

The assistant searches a snapshot of the studio Help articles and reads studio policy excerpts from the billing terms library under the same access rules. After editing Help, run `node scripts/export-assistant-help.mjs` from `frontend` to refresh the backend snapshot. The command supports `--check` for verification.

Document attachments support PDF with selectable text, DOCX, Markdown and UTF-8 text up to 3 MB. The local parser reads up to eight pages and 12,000 characters. Attachment text stays out of saved chat history.

The booking workflow can assign named crew, add instalments and prepare a quotation draft under one approval. Include the exact client or lead, date, amount and any requested steps.

Use `uv run python scripts/assistant_latency.py API_LOG` from `backend` with API JSON logs to report latency by route. Use `uv run python scripts/assistant_usage.py API_LOG` for token totals by studio and chat. Pass `--rates RATES.json` to estimate USD with a JSON file keyed by `provider/model` and containing `input` and `output` prices per million tokens.

### Studio Assistant voice input

Run [whisper.cpp](https://github.com/ggml-org/whisper.cpp/releases) with the [Whisper large-v3-turbo Q5 model](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-large-v3-turbo-q5_0.bin) to transcribe voice questions locally:

```bash
whisper-server --host 127.0.0.1 --port 8088 -m ggml-large-v3-turbo-q5_0.bin -l auto
```

For **Hindi to English** in the spoken-language picker, set
`WHISPER_TRANSLATION_BASE_URL=http://127.0.0.1:8089` and start a second
whisper.cpp server with a translation-capable multilingual model. Use Whisper
Large v3 Q5 on a GPU with room for it, or Whisper Small Q5 on a CPU. Set the
URL to the port you run the translation server on. The translated text appears
in the editable draft.

```sh
whisper-server --host 127.0.0.1 --port 8089 -m ggml-large-v3-q5_0.bin -l hi
```

Deploy Whisper on the API host or set `WHISPER_BASE_URL` to a server on the API's private network. Keep the Whisper server private. Open Studio Slate on HTTPS or localhost, select the microphone, and stop recording to get an editable question. Set **Spoken language** when automatic detection picks the wrong script. Each recording can be up to 30 seconds. The assistant processes the text when you send it.

To use [Shruti Hindi](https://github.com/udgamlabs/shruti) for Hindi and Hinglish, download the 4-bit ONNX files ahead of time from the backend directory:

```bash
uv run hf download udgamlabs/Shruti-ONNX --include "hi/onnx/*" --local-dir .local/shruti
```

Set `SHRUTI_HINDI_MODEL_DIR=.local/shruti/hi/onnx` in `backend/.env`, restart the API, and choose **हिन्दी / Hinglish** under **Spoken language**. For Docker, put the downloaded files in `deploy/models/shruti/hi/onnx` and set `SHRUTI_HINDI_MODEL_DIR=/models/shruti/hi/onnx` in the API environment. Auto-detect and other languages use Whisper, which also handles Hindi if Shruti fails.

## Tests

```bash
cd backend && uv run pytest
```

```bash
cd frontend && npm test && npm run test:e2e
```

Details: [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md). Deployment: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Security: [docs/SECURITY.md](docs/SECURITY.md).
