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

The bot **never invents** laws, sections, case names, or punishments — it only answers from retrieved context.

---

## 📁 Project Structure

```
Indi-lexiBot/
├── data/                       # Your PDF legal documents (organised by domain)
│   ├── Consumer/
│   ├── Harrassment/
│   └── Traffic/
├── processed/                  # Pipeline outputs (auto-generated)
│   ├── clean_documents.jsonl   # Cleaned, page-level text records
│   ├── chunks.jsonl            # Split chunks ready for embedding
│   ├── metadata_report.json    # Document loading stats
│   └── embedding_report.json   # Embedding pipeline stats
├── vectorstore/
│   └── faiss_index/            # Saved FAISS vector index
├── src/
│   ├── document_loader.py      # Stage 1 — PDF ingestion & metadata extraction
│   ├── cleaner.py              # Stage 2 — Text normalisation
│   ├── chunker.py              # Stage 3 — Recursive text splitting
│   ├── embeddings.py           # Stage 4 — Embedding & FAISS index building
│   ├── retriever.py            # Stage 5 — MMR-based vector retrieval
│   ├── llm.py                  # Stage 6 — Gemini LLM + prompt template
│   ├── rag_chain.py            # Wires retriever + LLM into a full pipeline
│   └── main.py                 # CLI entry point
├── .env.example                # Environment variable template
├── requirements.txt
└── README.md
```

---

## ⚙️ Setup

### 1. Clone & create a virtual environment

```bash
git clone https://github.com/your-username/Indi-lexiBot.git
cd Indi-lexiBot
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
data/Harrassment/  ← Harassment / dowry offence documents
data/Traffic/      ← Traffic & motor accident law
```

> Filenames like `Case_Name_on_DD_MM_YYYY.pdf` are automatically parsed to extract case name and judgment date as metadata.

---

## 🚀 Running the Pipeline

Run each stage **once** from the project root to build the knowledge base. After that, only the CLI step is needed for queries.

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
