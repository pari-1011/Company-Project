import re
from typing import Optional

KEYWORDS = [
    ("Food", r"restaurant|diner|cafe|coffee|starbucks|mcdonald|kfc|burger|pizza|ubereats|swiggy|zomato"),
    ("Groceries", r"grocery|supermarket|walmart|target|costco|aldi|big bazaar|dmart"),
    ("Shopping", r"amazon|flipkart|myntra|ajio|shop|retail|mall|boutique"),
    ("Transport", r"uber|ola|lyft|metro|train|bus|fuel|petrol|diesel|gas station|shell|bp"),
    ("Bills", r"electric|water|utility|gas bill|internet|broadband|wifi|cable|phone|mobile|recharge"),
    ("Rent", r"rent|landlord|lease"),
    ("Salary", r"salary|payroll|wage|stipend|payout|credit salary"),
    ("Fees", r"fee|charges|charge|annual fee|maintenance|service charge"),
    ("Entertainment", r"netflix|spotify|disney|hotstar|prime video|cinema|theatre"),
    ("Healthcare", r"pharmacy|chemist|hospital|clinic|doctor|medical"),
    ("Transfers", r"neft|rtgs|imps|upi|transfer|to:\\s|from:\\s|refund|reversal"),
    ("ATM", r"atm|cash withdrawal"),
    ("Investment", r"mutual fund|sip|broker|stock|demat|nse|bse|etrade|robinhood"),
    ("Insurance", r"insurance|premium|policy"),
]


def classify(description: str, amount: Optional[float], tx_type: Optional[str]) -> str:
    desc = (description or "").lower()
    for cat, pattern in KEYWORDS:
        if re.search(pattern, desc, re.IGNORECASE):
            return cat
    if tx_type == 'Credit' and re.search(r"salary|payroll", desc):
        return 'Salary'
    if tx_type == 'Credit' and (amount or 0) > 1000 and re.search(r"transfer|neft|imps|upi", desc):
        return 'Transfers'
    if tx_type == 'Debit' and re.search(r"upi|imps|to\\s", desc):
        return 'Transfers'
    return 'Uncategorized'
