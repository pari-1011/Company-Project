import argparse
import json
import os
import sys
from typing import List, Dict, Any

try:
    import camelot  # type: ignore
except Exception:
    camelot = None  # type: ignore

import pdfplumber  # type: ignore
import fitz  # PyMuPDF
import re
from dateutil import parser as dateparser

from parser_patterns import is_date_like, parse_amount, clean_text


def rows_from_camelot(pdf_path: str):
    rows = []
    if camelot is None:
        return rows
    try:
        tables = camelot.read_pdf(pdf_path, pages="all", flavor="lattice")
        if len(tables) == 0:
            tables = camelot.read_pdf(pdf_path, pages="all", flavor="stream")
        for t in tables:
            df = t.df
            # Try to detect header row by keywords
            header_idx = 0
            max_scan = min(5, len(df))
            header_keywords = ['date', 'txn', 'transaction date', 'value date', 'description', 'narration', 'details', 'particulars', 'debit', 'credit', 'amount', 'balance']
            for i in range(max_scan):
                tokens = [clean_text(x).lower() for x in df.iloc[i].tolist()]
                if any('date' in tok for tok in tokens) and (any('debit' in tok for tok in tokens) or any('credit' in tok for tok in tokens) or any('amount' in tok for tok in tokens)):
                    header_idx = i
                    break
            header = [clean_text(x) for x in df.iloc[header_idx].tolist()]
            body = df.iloc[header_idx+1:] if len(df) > header_idx+1 else df.iloc[0:0]
            for _, row in body.iterrows():
                cols = [clean_text(x) for x in row.tolist()]
                rows.append({"columns": cols, "header": header, "source": "camelot"})
    except Exception:
        pass
    return rows


def rows_from_pdfplumber(pdf_path: str):
    rows = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                try:
                    for table in page.extract_tables() or []:
                        if not table:
                            continue
                        # detect header row in first few rows
                        header_idx = 0
                        scan_rows = min(5, len(table))
                        for i in range(scan_rows):
                            toks = [clean_text(c).lower() for c in (table[i] or [])]
                            if any('date' in tok for tok in toks) and (any('debit' in tok for tok in toks) or any('credit' in tok for tok in toks) or any('amount' in tok for tok in toks)):
                                header_idx = i
                                break
                        header = [clean_text(c) for c in (table[header_idx] or [])]
                        body = table[header_idx+1:] if len(table) > header_idx+1 else []
                        for r in body:
                            cols = [clean_text(c) for c in (r or [])]
                            rows.append({"columns": cols, "header": header, "source": "pdfplumber-table"})
                except Exception:
                    pass
                try:
                    text = page.extract_text(y_tolerance=2, x_tolerance=2) or ""
                    for line in text.splitlines():
                        s = clean_text(line)
                        if s:
                            rows.append({"line": s, "source": "pdfplumber-text"})
                except Exception:
                    pass
    except Exception:
        # Encrypted or unreadable PDFs
        return []
    return rows


def rows_from_pymupdf(pdf_path: str):
    rows = []
    try:
        doc = fitz.open(pdf_path)
        for page in doc:
            text = page.get_text("text") or ""
            for line in text.splitlines():
                s = clean_text(line)
                if s:
                    rows.append({"line": s, "source": "pymupdf-text"})
    except Exception:
        pass
    return rows


def coalesce_rows(rows):
    candidates = []
    for r in rows:
        if "columns" in r and r["columns"]:
            cols = [c for c in r["columns"] if c is not None]
            if len(cols) >= 2:
                candidates.append({"cols": cols, "source": r.get("source"), "header": r.get("header")})
        elif "line" in r:
            parts = re.split(r"\s{2,}|\t+", r["line"]) or [r["line"]]
            candidates.append({"cols": [p.strip() for p in parts if p.strip()], "source": r.get("source")})
    return candidates


def looks_like_txn(cols):
    if not cols:
        return False
    joined = " ".join(cols).lower()
    if any(k in joined for k in ["opening balance", "closing balance", "account number", "statement", "page "]):
        return False
    has_date = any(is_date_like(c) for c in cols[:3])
    has_amount = any(parse_amount(c) is not None for c in cols)
    return has_date and has_amount


def parse_candidate(cols):
    date_val = None
    description = None
    debit = None
    credit = None
    amount = None
    balance = None
    tx_type = None

    for i, c in enumerate(cols[:3]):
        if is_date_like(c):
            date_val = c
            rest = cols[i+1:]
            numeric_tail = []
            text_middle = []
            for token in rest[::-1]:
                if parse_amount(token) is not None or re.search(r"\b(?:cr|dr|credit|debit)\b", token, re.I):
                    numeric_tail.append(token)
                else:
                    text_middle.append(token)
            text_middle = list(reversed(text_middle))
            numeric_tail = list(reversed(numeric_tail))
            description = " ".join(text_middle).strip() or ""
            nums = [parse_amount(t) for t in numeric_tail]
            labels = [t.lower() for t in numeric_tail]
            if len(nums) >= 2:
                maybe_balance = nums[-1]
                a1, a2 = nums[0], nums[1] if len(nums) > 1 else None
                if any("cr" in l or "credit" in l for l in labels):
                    for j, l in enumerate(labels):
                        if "credit" in l or re.search(r"\bcr\b", l):
                            credit = nums[j]
                    for j, l in enumerate(labels):
                        if "debit" in l or re.search(r"\bdr\b", l):
                            debit = nums[j]
                if credit is None and debit is None:
                    amount = a2 if len(nums) == 2 else a1
                    balance = maybe_balance if len(nums) >= 2 else None
                else:
                    balance = maybe_balance if len(nums) >= 3 else None
            elif len(nums) == 1:
                amount = nums[0]
            for token in numeric_tail:
                if re.search(r"\bcredit\b|\bcr\b", token, re.I):
                    tx_type = "Credit"
                if re.search(r"\bdebit\b|\bdr\b", token, re.I):
                    tx_type = "Debit"
            break

    if description is None:
        description = " ".join(cols)

    if amount is None:
        if credit is not None and debit is None:
            amount = credit
            tx_type = tx_type or "Credit"
        elif debit is not None and credit is None:
            amount = -abs(debit)
            tx_type = tx_type or "Debit"
        elif credit is not None and debit is not None:
            if credit != 0:
                amount = credit
                tx_type = tx_type or "Credit"
            else:
                amount = -abs(debit)
                tx_type = tx_type or "Debit"

    return {
        "date": date_val,
        "description": description,
        "debit": debit,
        "credit": credit,
        "amount": amount,
        "type": tx_type,
        "balance": balance,
    }


def parse_with_header(header, cols):
    # Map standard headers to fields
    hdr = [clean_text(h).lower() for h in (header or [])]
    idx = { 'date': None, 'desc': None, 'debit': None, 'credit': None, 'amount': None, 'balance': None, 'type': None }
    for i, h in enumerate(hdr):
        if any(k in h for k in ['date', 'txn date', 'transaction date', 'value date']): idx['date'] = i
        if any(k in h for k in ['description', 'narration', 'details', 'particulars']): idx['desc'] = i
        if any(k in h for k in ['debit', 'withdrawal', 'debits']): idx['debit'] = i
        if any(k in h for k in ['credit', 'deposit', 'credits']): idx['credit'] = i
        if 'amount' in h and idx['amount'] is None: idx['amount'] = i
        if 'balance' in h: idx['balance'] = i
        if any(k in h for k in ['type', 'dr/cr', 'drcr']): idx['type'] = i
    def col(i):
        return cols[i] if i is not None and i < len(cols) else None
    def col_raw(i):
        return cols[i] if i is not None and i < len(cols) else None
    item = {
        'date': col(idx['date']) or None,
        'description': clean_text(col(idx['desc']) or ' '.join(cols)) if any(idx.values()) else ' '.join(cols),
        'debit': parse_amount(col(idx['debit'])) if idx['debit'] is not None else None,
        'credit': parse_amount(col(idx['credit'])) if idx['credit'] is not None else None,
        'amount': parse_amount(col(idx['amount'])) if idx['amount'] is not None else None,
        'balance': parse_amount(col(idx['balance'])) if idx['balance'] is not None else None,
        'type': (col(idx['type']) or '').strip() if idx['type'] is not None else None,
        'debit_raw': col_raw(idx['debit']),
        'credit_raw': col_raw(idx['credit']),
        'amount_raw': col_raw(idx['amount']),
        'balance_raw': col_raw(idx['balance']),
    }
    # If both debit/credit present, prefer them; else fall back to amount
    if item['amount'] is None and (item['debit'] is not None or item['credit'] is not None):
        if item['credit'] is not None and item['debit'] is None:
            item['amount'] = item['credit']
            item['type'] = item['type'] or 'Credit'
        elif item['debit'] is not None and item['credit'] is None:
            item['amount'] = -abs(item['debit'])
            item['type'] = item['type'] or 'Debit'
    return item


def extract_transactions(pdf_path: str):
    rows = []
    rows += rows_from_camelot(pdf_path)
    rows += rows_from_pdfplumber(pdf_path)
    rows += rows_from_pymupdf(pdf_path)

    candidates = coalesce_rows(rows)
    out = []
    seen = set()
    for c in candidates:
        cols = c.get("cols", [])
        header = c.get('header')
        item = None
        if header and any(h for h in header):
            item = parse_with_header(header, cols)
            # minimal validity check
            if not item.get('date') or (item.get('amount') is None and not (item.get('debit') or item.get('credit'))):
                item = None
        if item is None:
            if not looks_like_txn(cols):
                continue
            item = parse_candidate(cols)
        if not item.get("date") or (item.get("amount") is None and not (item.get('debit') or item.get('credit'))):
            continue
        # derive amount if only debit/credit
        if item.get('amount') is None:
            if item.get('credit') is not None:
                item['amount'] = item['credit']
                item['type'] = item.get('type') or 'Credit'
            elif item.get('debit') is not None:
                item['amount'] = -abs(item['debit'])
                item['type'] = item.get('type') or 'Debit'
        key = (str(item.get("date")), str(item.get("description")), str(item.get("amount")))
        if key in seen:
            continue
        seen.add(key)
        out.append({
            'date': item.get('date'),
            'description': item.get('description'),
            'debit': item.get('debit'),
            'credit': item.get('credit'),
            'amount': item.get('amount'),
            'type': item.get('type'),
            'balance': item.get('balance'),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pdf', required=True, help='Path to PDF bank statement')
    ap.add_argument('--out', required=True, help='Path to output JSON file')
    args = ap.parse_args()

    pdf_path = args.pdf
    out_path = args.out

    if not os.path.exists(pdf_path):
        print(f"PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(2)

    items = extract_transactions(pdf_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(items, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(items)} items to {out_path}")


if __name__ == '__main__':
    main()
