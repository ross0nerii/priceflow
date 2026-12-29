# PriceFlow — supplier quote automation

**[Open the live browser application](https://ross0nerii.github.io/priceflow/)** · [Automated CI](https://github.com/ross0nerii/priceflow/actions)

New supplier files can be analyzed directly on the public website without uploading them to a server. A dedicated Web Worker runs the same Python core using Pyodide, with pinned PDF/XLSX packages downloaded at first use. Click Process live sample to recompute the included documents, or choose your own files and export the independently generated workbook. No credentials or external AI service are needed for comparison. Internet is required to load the first-use runtime; the local FastAPI application is also provided.

A local-first procurement automation portfolio project. It takes messy supplier price lists and produces an auditable comparison with an exception queue and an Excel report. It is an AI-assisted **prototype with synthetic test data**, not a commissioned client deployment or a purchasing recommendation.

## What it does

- Import UTF-8 CSV, XLSX (up to 10 sheets), and text-based, delimited or spaced PDF tables (not scanned images).
- Normalize SKU punctuation/case and currency/unit fields; validate prices, MOQ and required fields.
- Compare unit prices using decimal arithmetic, only within the same SKU, currency and unit.
- Route conflicting product names, duplicate vendor quotations, differing MOQ and cross-currency/unit variants to human review. Keep row-level provenance.
- Export comparison, source offers and review exceptions to XLSX.
- Expose an HTTP API and a manual-trigger n8n example workflow.
- Optionally draft an executive summary using an OpenAI-compatible API. **Only six aggregate integer counts** are sent, never raw price lists, supplier names or customer information. The deterministic calculation runs independently of AI.

## Run in browser

Open the live website and click Process live sample. For your own files, choose CSV, XLSX or text-based PDF tables, select a default currency, and click Analyze selected files. Use the review queue to resolve exceptions, select a product row to inspect the audit, and export the current report. File limit: 12 files, 5 MiB each, 20 MiB combined. The browser engine loads from Pyodide CDN/PyPI, not a document-processing service; files stay in browser memory. External AI is available only in the separately configured local API.

## Run locally

Requires Python 3.12. The demo fixtures are generated locally to make the data reproducible.

```bash
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python examples/make_demo.py
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [http://localhost:8000](http://localhost:8000), click **Run demo dataset**, inspect the Review queue and export Excel. Interactive API docs: [http://localhost:8000/docs](http://localhost:8000/docs).

### Docker & n8n

```bash
docker compose up --build
```

Open n8n at http://localhost:5678, import `n8n/priceflow-demo.json` and execute the manual trigger. The workflow sends two synthetic CSVs as base64 to the API, then outputs structured comparison and exceptions. The sample uses the Compose service address `http://priceflow:8000`; with a separate installation change the HTTP node URL to the reachable API host.

The workflow definition is provided as an example integration; this project's local test environment did not include Docker or n8n, so the actual n8n runtime has not been executed. The same JSON API contract is integration-tested with FastAPI's test client.

### Optional AI

Set these variables in the local environment or an uncommitted .env for Docker:
```bash
export PRICEFLOW_AI_API_KEY="your-key"
export PRICEFLOW_AI_MODEL="your-chat-model"
export PRICEFLOW_AI_BASE_URL="your-compatible-provider/v1"
```
Enable only if you intend to use an external provider and accept its terms/cost. The button is optional; the core is offline. No key is included. Live provider integration is not tested without a user-supplied key.

## Data contract

| Field | Required | Notes |
|---|---|---|
| SKU | Yes | Exact normalized key; hyphens/spaces ignored; verify product names |
| Product | Yes | English or Russian header aliases |
| Price | Yes | Positive numeric unit price; ambiguous/invalid amounts rejected |
| Currency | Optional | Default USD; supported USD/EUR/RUB/KZT/GBP |
| Supplier | Optional | Defaults to upload filename (not real-world identity) |
| MOQ | Optional | Default 1; positive integer |
| Unit | Optional | Default ea; equivalent piece aliases normalized |

CSV delimiter detection supports comma, semicolon or tab; PDF tables must be text and use vertical bars or multiple-space separators. First 20 rows checked for headers. Scans, arbitrary table layouts, freight, tax, discounts, FX conversion, inventory and quality grading are outside scope. Inconsistent supplier or SKU match should be reviewed, not guessed.

## Architecture

```mermaid
flowchart LR
  A[CSV / XLSX / PDF] --> B[Parse with provenance]
  B --> C[Validate and normalize]
  C --> D{Compare by SKU currency unit}
  D --> E[Best-price report]
  D --> F[Human review queue]
  E --> G[Excel export]
  F --> G
  E --> H[Optional aggregate-only AI summary]
  I[n8n manual trigger] --> J[FastAPI JSON endpoint]
  J --> B
```

API endpoints: GET /health, GET /api/demo, POST /api/upload (multipart: files, currency), POST /api/compare (JSON: documents with filename, supplier, currency, content_base64), POST /api/export (report), POST /api/insight (report).

## Verified demo results

Three fictional suppliers; 13 raw offers, 12 valid; 4 comparable product groups (3 have multiple vendors), one invalid price and one MOQ conflict. The lowest quote for the M8 bolt is Atlas, USD 0.15 vs USD 0.18 at Northstar; 16.67% price spread, not realized business savings. The M10 and brass washer lowest quotes are Summit. No cost-savings or commercial usage claims are made.

```bash
python examples/make_demo.py
python -m unittest discover -s tests -v
```

Tests cover all three file formats, multipart and JSON API, XLSX export, currency separation, MOQ and name conflicts, duplicate vendor offers, invalid prices, local number parsing, Excel formula injection prevention, unsupported files and basic UI/API entry points.

## Safety and deployment

This is a local demonstration, not a public multi-tenant SaaS. No login, no database, no long-term storage, no automatic buying. Do not expose it directly to the internet or upload confidential data to untrusted systems. Production additions: authenticated tenants, request rate and total-body limits at reverse proxy, malware scanning/OCR sandbox, durable quote versioning, data retention and provider contracts, explicit human approval for purchasing.

## Portfolio walkthrough

1. Show three different source formats and click Run demo dataset.
2. Explain why deterministic grouping and decimal arithmetic matter more than an LLM guessing prices.
3. Inspect the mismatch queue (MOQ) and invalid value; compare price spread.
4. Export the report and show Audit tab with source file and row.
5. Explain the n8n integration and optional aggregate-only AI insight. Describe actual testing and known limitations honestly.

Built as an AI-assisted automation portfolio project to demonstrate document processing, APIs, data quality, human-in-the-loop workflows and testable business logic.
