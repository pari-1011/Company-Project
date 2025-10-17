import re
from typing import Optional
from dateutil import parser as dateparser

CURRENCY_RE = re.compile(r"[₹$€£]|")


def clean_text(s: str) -> str:
    if s is None:
        return ""
    # Remove non-breaking spaces and normalize whitespace
    s = str(s).replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def is_date_like(s: str) -> bool:
    if not s:
        return False
    s = clean_text(s)
    # Quick regex checks for common formats
    patterns = [
        r"^[0-9]{4}[-/.][0-9]{1,2}[-/.][0-9]{1,2}$",         # YYYY-MM-DD
        r"^[0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{2,4}$",          # DD/MM/YYYY or DD-MM-YY
        r"^[0-9]{1,2}\s+[A-Za-z]{3,}\s+[0-9]{4}$",          # 01 Jan 2024
        r"^[A-Za-z]{3,}\s+[0-9]{1,2},\s*[0-9]{4}$",         # Jan 01, 2024
    ]
    if any(re.match(p, s) for p in patterns):
        return True
    # Fallback to dateutil parsing (lenient)
    try:
        dateparser.parse(s, dayfirst=True, fuzzy=False)
        return True
    except Exception:
        return False


def parse_amount(token: str) -> Optional[float]:
    if token is None:
        return None
    t = clean_text(token)
    if not t:
        return None
    # Handle CR/DR suffix or prefix
    sign = 1.0
    if re.search(r"\((.*)\)", t):
        sign = -1.0
    if re.search(r"\bDR\b|\bdebit\b", t, re.IGNORECASE):
        sign = -1.0
    if re.search(r"\bCR\b|\bcredit\b", t, re.IGNORECASE):
        sign = +1.0
    # Remove labels and currency symbols
    t = re.sub(r"\b(?:CR|DR|credit|debit)\b", "", t, flags=re.IGNORECASE)
    t = re.sub(r"[₹$€£,]", "", t)
    t = t.replace("(", "").replace(")", "")
    # Allow leading +/-, decimals
    m = re.search(r"[-+]?\d*\.?\d+", t)
    if not m:
        return None
    try:
        val = float(m.group(0)) * sign
        return val
    except Exception:
        return None
