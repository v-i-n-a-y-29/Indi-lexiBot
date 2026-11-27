# 🇮🇳 Indi-lexiBot

**An AI-powered Indian Legal Research Assistant built with RAG (Retrieval-Augmented Generation)**

Indi-lexiBot lets you ask plain-English questions about Indian law and receive structured, cited answers — grounded exclusively in the legal documents you provide. It covers three core legal domains: **Consumer Protection**, **Harassment / Dowry Offences**, and **Traffic & Accident Law**.

---

## 🧠 How It Works

Indi-lexiBot implements a complete offline-first RAG pipeline:

```
PDF Documents
     │
     ▼
[1] Document Loader   →  Extracts text, deduplicates, attaches metadata (case name, date, domain)
     │
     ▼
[2] Text Cleaner      →  Normalises whitespace, strips noise from raw PDF text
     │
     ▼
[3] Chunker           →  Splits pages into 800-char overlapping chunks (150-char overlap)
     │
     ▼
[4] Embeddings        →  Encodes chunks with sentence-transformers/all-MiniLM-L6-v2 → FAISS index
     │
     ▼
[5] Retriever         →  MMR search (k=3 from fetch_k=10) for diverse, relevant chunks
     │
     ▼
[6] LLM (Gemini)      →  gemini-2.5-flash generates a structured answer from retrieved context
     │
     ▼
   CLI Answer
```

The bot **never invents** laws, sections, case names, or punishments — it answers only from the retrieved context.

---

## 📁 Project Structure

```
Indi-lexiBot/
├── backend/
│   ├── data/                       # Your PDF legal documents (organised by domain)
│   │   ├── Consumer/
│   │   ├── Harrassment/
│   │   └── Traffic/
│   ├── processed/                  # Pipeline outputs (auto-generated)
│   │   ├── clean_documents.jsonl   # Cleaned, page-level text records
│   │   ├── chunks.jsonl            # Split chunks ready for embedding
│   │   ├── metadata_report.json    # Document loading stats
│   │   └── embedding_report.json   # Embedding pipeline stats
│   ├── vectorstore/
│   │   └── faiss_index/            # Saved FAISS vector index
│   ├── src/
│   │   ├── document_loader.py      # Stage 1 — PDF ingestion & metadata extraction
│   │   ├── cleaner.py              # Stage 2 — Text normalisation
│   │   ├── chunker.py              # Stage 3 — Recursive text splitting
│   │   ├── embeddings.py           # Stage 4 — Embedding & FAISS index building
│   │   ├── retriever.py            # Stage 5 — MMR-based vector retrieval
│   │   ├── llm.py                  # Stage 6 — Gemini LLM + prompt template
│   │   ├── rag_chain.py            # Wires retriever + LLM into a full pipeline
│   │   └── main.py                 # CLI entry point
│   ├── .env.example                # Environment variable template
│   └── requirements.txt
├── frontend/                       # Frontend application
└── README.md
```

---

## ⚙️ Setup

### 1. Clone & create a virtual environment

```bash
git clone https://github.com/your-username/Indi-lexiBot.git
cd Indi-lexiBot/backend
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure your API key

```bash
copy .env.example .env
```

Edit `.env` and paste your [Google AI Studio](https://aistudio.google.com/) API key:

```
GOOGLE_API_KEY=your_google_api_key_here
```

### 4. Add your legal PDFs

Drop PDF files into the appropriate domain folders under `data/`:

```
data/Consumer/     ← Consumer protection judgments & acts
backend/data/Harrassment/  ← Harassment / dowry offence documents
backend/data/Traffic/      ← Traffic & motor accident law
```

> Filenames like `Case_Name_on_DD_MM_YYYY.pdf` are automatically parsed to extract the case name and judgment date as searchable metadata.

---

## 🚀 Running the Pipeline

Run each stage **once** from the ackend/ directory to build the knowledge base. After that, only the CLI step is needed for queries.

```bash
# Stage 1 — Load & clean PDFs
python src/document_loader.py

# Stage 2 — Chunk the cleaned text
python src/chunker.py

# Stage 3 — Embed chunks & build FAISS index
python src/embeddings.py

# Stage 4 — Start the interactive Q&A CLI
python src/main.py
```

> ⚠️ Re-run stages 1–3 only when you add new documents. The FAISS index persists in `vectorstore/faiss_index/`.

### Run the web chat

From the repository root, start the API in one terminal and keep it running.
The API uses the same FAISS index and `backend/.env` Gemini key as the CLI.

```powershell
.\backend\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\backend\venv\Scripts\python.exe -m uvicorn backend.src.api:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the React frontend from the repository root.

```powershell
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run dev
```

Open the URL printed by Vite and select **Start Chatting**. Vite proxies
`/api/chat` to the local Python API. For production hosting, route `/api/*`
to the Python service and serve the frontend's `index.html` for `/chat`.

---

## 💬 Example Session

```
=======================================================
   Indi-lexiBot — Indian Legal Research Assistant
=======================================================
Domains: Consumer Protection | Harassment | Traffic
Type 'exit' or 'quit' to stop.

You: What is the penalty for drink and drive in India?

Searching legal documents...

Assistant:

Short Answer:
Under Section 185 of the Motor Vehicles Act, 1988, driving under the influence of
alcohol or drugs is a cognizable offence.

Relevant Law or Case:
Section 185, Motor Vehicles Act, 1988

Key Points:
- First offence: imprisonment up to 6 months and/or fine up to Rs. 10,000
- Second offence (within 3 years): imprisonment up to 2 years and/or fine up to Rs. 15,000
- Blood alcohol limit is 30 mg per 100 ml of blood

Explanation:
The law treats drink-driving as a serious road safety hazard.
Repeat offenders face significantly enhanced penalties.

Source: Motor Vehicles Act 1988, Section 185, Traffic domain
```

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| PDF Parsing | pdfplumber via LangChain |
| Text Splitting | RecursiveCharacterTextSplitter (LangChain) |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 (HuggingFace) |
| Vector Store | FAISS (CPU) |
| Retrieval Strategy | Maximal Marginal Relevance (MMR) |
| LLM | Google Gemini 2.5 Flash (langchain-google-genai) |
| Language | Python 3.10+ |

---

## Customisation

**Swap the embedding model**

Set the environment variable before running embeddings.py:

    EMBEDDING_MODEL=law-ai/InLegalBERT

The retriever in retriever.py must reference the same model name.

**Add a new legal domain**

1. Create a new folder under data/ (e.g., data/Criminal/)
2. Drop relevant PDFs into it
3. Re-run the pipeline from Stage 1

**Tune chunking**

Edit CHUNK_SIZE and CHUNK_OVERLAP at the top of chunker.py.

**Tune retrieval**

Adjust k and fetch_k in retriever.py to control how many chunks are
fetched and returned per query.

---

## Disclaimer

Indi-lexiBot provides **legal information**, not **legal advice**.
The answers generated are based solely on the documents loaded into the system.
Always consult a qualified legal professional for matters requiring
personal legal guidance.

---

## Indian Kanoon corpus collection

`scripts/collect_indiankanoon.py` can build a separate, deduplicated corpus for
consumer, harassment, and traffic law. It does not modify the existing PDF
pipeline or FAISS index.

Add the shared API token to `.env`:

```text
INDIAN_KANOON_API_TOKEN=your_token_here
```

Start with a small, date-bounded collection:

```bash
python scripts/collect_indiankanoon.py --from-date 01-01-2025 --to-date 31-12-2025
```

The script displays a maximum cost estimate and requests confirmation before
calling the API. By default, it fetches no more than 25 unknown documents in each
domain and one search-results page per domain. Repeated runs skip document IDs
already in `data/indiankanoon/manifest.json`; exact duplicate content returned
under another ID is also stored only once.

Generated files are placed under the ignored `data/indiankanoon/` directory:

- `documents/<id>.json`: normalized document text and provenance
- `manifest.json`: persistent document-ID and content-hash deduplication state
- `training_corpus.jsonl`: one record per unique document

Useful controls:

```bash
python scripts/collect_indiankanoon.py --domains consumer traffic --max-pages 2 --max-documents-per-domain 50
python scripts/collect_indiankanoon.py --help
```

The resulting JSONL is a source corpus, not a complete InLegalBERT fine-tuning
dataset. The eventual fine-tuning task still needs a defined objective and
appropriate labels, pairs, or a masked-language-model training pipeline.

Indian Kanoon requires attribution for API data used in RAG or model training.
Follow the current API terms and show the required “powered by IKanoon” credit.

### Downloading court-copy PDFs

To extend the existing PDF folders instead of producing JSON, use:

```bash
python scripts/download_indiankanoon_pdfs.py
```

The destination is anchored to the repository's root `data/` directory, even
when the command is launched while the terminal is inside `scripts/`.

The downloader counts PDFs already present and aims for 100 globally unique
documents in each existing directory:

- `data/Consumer/`
- `data/Harrassment/`
- `data/Traffic/`

It prevents repeat downloads using the Indian Kanoon document ID and skips
identical PDF bytes using SHA-256, including duplicates of manually added PDFs.
Progress is stored in the ignored `data/indiankanoon_pdf_manifest.json` file.

The original-document API has a separate charge. Before any API request, the
script shows a conservative maximum cost and asks for confirmation. It also
limits search pages and candidate-document attempts so a run remains bounded.
Use a date range or one domain for a smaller first run:

```bash
python scripts/download_indiankanoon_pdfs.py --domains consumer --target-per-domain 50 --from-date 01-01-2025 --to-date 31-12-2025
```
