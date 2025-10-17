# Financial PDF Transaction Extraction System

End-to-end system to extract structured transactions from bank-statement PDFs (Python) and serve/query them via a Node.js REST API with MongoDB storage.

Features
- PDF parsing with pdfplumber, PyMuPDF, and camelot; multi-page and varied layouts supported.
- NLP/heuristics to detect transaction rows and extract: date, description, amount, type (Credit/Debit), balance.
- Cleaning/normalization, duplicate prevention, and rule-based category classification.
- MongoDB persistence and REST endpoints for listing, filtering, and summary totals.

---

## Project Structure
```
financial-pdf-extraction/
├── api/
│   ├── app.js                      # Express app entry
│   └── routes/
│       └── transactions.js         # Routes: list, summary, ingest (calls extractor)
├── services/
│   ├── pdfExtractor.js             # Spawns Python extractor and normalizes output
│   ├── transactionParser.js        # (Legacy) regex parser for plain-text lines
│   ├── databaseService.js          # MongoDB CRUD/aggregation helpers
│   └── categoryClassifier.js       # Rule-based categorization (extendable)
├── python/
│   ├── extract_pdf.py              # Main Python PDF extraction script
│   ├── parser_patterns.py          # Date/amount parsing utilities
│   ├── category_classifier.py      # Optional Python-side categorization
│   └── utils.py                    # Misc helpers
├── config/
│   └── dbConfig.js                 # MongoDB connection (native driver)
├── data/
│   └── sample_pdfs/                # Put sample statements here
├── extracted/
│   ├── transactions_raw.json       # Raw Python extraction
│   └── transactions.json           # Normalized transactions written by API ingest
├── postman_collection.json         # Ready-to-use API tests
├── requirements.txt                # Python dependencies
├── package.json                    # Node scripts and deps
└── README.md
```

---

## Prerequisites
- Node.js 18+
- Python 3.9+
- MongoDB (local instance or Atlas)
- Optional: Ghostscript for camelot (lattice mode). The extractor falls back if unavailable.

---

## Setup
1) Install Node dependencies
```powershell
npm install
```

2) Create and use a Python virtual environment, then install dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3) Configure MongoDB (optional)
- Default connection is mongodb://localhost:27017 and DB name financial_extraction.
- To change, edit `config/dbConfig.js`.

---

## Running the API
```powershell
npm start
# or
npm run dev
```
Health check
```powershell
Invoke-RestMethod http://localhost:3000/health
```

---

## Ingest a PDF and Persist
Place a statement PDF in `data/sample_pdfs/`, e.g. `data/sample_pdfs/sample_statement.pdf`.

Using PowerShell (Windows):
```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:3000/transactions/ingest `
  -ContentType 'application/json' `
  -Body '{"pdfPath":"data/sample_pdfs/sample_statement.pdf","userId":"U1"}'
```
Using curl:
```bash
curl -X POST http://localhost:3000/transactions/ingest \
  -H "Content-Type: application/json" \
  -d '{"pdfPath":"data/sample_pdfs/sample_statement.pdf","userId":"U1"}'
```
This will:
- Run `python/extract_pdf.py` and write raw items to `extracted/transactions_raw.json`.
- Normalize, categorize, dedupe, store in MongoDB, and write `extracted/transactions.json`.

---

## API Endpoints
Base URL: http://localhost:3000

- GET `/transactions`
  - Query params:
    - `userId` (required)
    - `month=YYYY-MM` (optional)
    - `category=Food` (optional)
    - `start=YYYY-MM-DD&end=YYYY-MM-DD` (optional)
  - Example:
    ```
    GET /transactions?userId=U1&month=2025-01
    ```

- GET `/transactions/summary`
  - Query params: `userId` (required), `start`, `end` (optional)
  - Returns `{ totalCredit, totalDebit, net }`
  - Example:
    ```
    GET /transactions/summary?userId=U1&start=2025-01-01&end=2025-01-31
    ```

- POST `/transactions/ingest`
  - Body: `{ "pdfPath": "data/sample_pdfs/sample_statement.pdf", "userId": "U1" }`

Import the included `postman_collection.json` into Postman to test all endpoints.

---

## Data Model (MongoDB)
Collection: `transactions`
```
{
  id: String,          // SHA1 fingerprint of userId|date|description|amount
  userId: String,
  date: String|Date,   // normalized as YYYY-MM-DD for API responses
  description: String,
  amount: Number,      // always positive magnitude
  type: "Credit"|"Debit",
  category: String,    // rule-based; extend as needed
  balance: Number      // if available in statement
}
```
Duplicate prevention: upsert by `id` hash.

---

## How Extraction Works
- Python attempts multiple strategies:
  - camelot (lattice/stream) for table detection (best for ruled tables)
  - pdfplumber tables and text
  - PyMuPDF plain text
- Heuristics identify candidate rows containing a date and amount, then parse fields.
- Node normalizes date (YYYY-MM-DD), amount sign/type, merges duplicates, and classifies categories via `services/categoryClassifier.js`.

Extending categorization
- Add rules in `services/categoryClassifier.js`, or replace with an ML model.
- A Python-side `python/category_classifier.py` is available if you prefer to classify before normalization.

---

## Troubleshooting
- camelot errors: it’s optional; extraction continues via pdfplumber/PyMuPDF.
- No transactions found: verify the PDF is text-based (not scanned). For scans, add OCR (e.g., Tesseract) prior to extraction.
- Mongo connection: ensure MongoDB is running; adjust `config/dbConfig.js` for custom URIs.

---

## Scripts
- `npm start` — run API
- `npm run dev` — run API with nodemon

---

## License
MIT (or your preferred license).
