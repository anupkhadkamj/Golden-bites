"""
PDF Invoice & Bill Scanner for Golden Bite Billing (Nepal PAN / VAT aware).
Extracts text from uploaded PDF bills/invoices and parses structured fields
(PAN card number, invoice number, date, party name, phone, address, line items,
subtotal, discount, VAT, and grand total) to auto-fill billing forms.
"""

from __future__ import annotations

import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

from pypdf import PdfReader

MAX_PDF_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB

CURRENCY_PREFIX = r"(?:NPR|NRs\.?|Rs\.?|रु\.?)?\s*"
AMOUNT_TOKEN = r"((?:[0-9]{1,3}(?:,[0-9]{2,3})+|[0-9]+)(?:\.[0-9]{1,2})?)"


def _parse_decimal(raw: str | None) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"[^0-9.]", "", raw)
    if not cleaned:
        return ""
    try:
        val = Decimal(cleaned)
        return f"{val:.2f}"
    except InvalidOperation:
        return ""


def _parse_date(raw: str | None) -> str:
    if not raw:
        return ""
    text = raw.strip()
    patterns = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%m/%d/%Y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%d %b %Y",
        "%d %B %Y",
    ]
    for fmt in patterns:
        try:
            dt = datetime.strptime(text, fmt)
            # Only return AD dates directly in HTML date input (years 2000-2040)
            if 2000 <= dt.year <= 2040:
                return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def _first_match(text: str, patterns: list[str], flags: int = re.IGNORECASE) -> str:
    for pat in patterns:
        m = re.search(pat, text, flags)
        if m:
            val = m.group(1).strip()
            if val:
                return val
    return ""


def _extract_line_items(lines: list[str]) -> list[dict[str, str]]:
    """
    Detect simple tabular invoice rows such as:
    'Steam Chicken Momo    2    260.00    520.00'
    or '1. Paneer Tikka  3  420  1260'
    """
    items: list[dict[str, str]] = []
    skip_words = (
        "subtotal",
        "sub total",
        "grand total",
        "net total",
        "total amount",
        "taxable",
        "vat",
        "discount",
        "service charge",
        "invoice",
        "pan",
        "date",
        "description",
        "particulars",
        "item",
    )

    row_re = re.compile(
        r"^(?:\d+[\.\)]\s*)?"
        r"([A-Za-z][A-Za-z0-9\s&\-\(\)/,']{2,70}?)\s{1,}"
        r"(\d+(?:\.\d{1,2})?)\s+"
        r"(?:NPR|Rs\.?|रु\.?)?\s*([0-9,]+\.\d{2}|[0-9,]{2,})\s+"
        r"(?:NPR|Rs\.?|रु\.?)?\s*([0-9,]+\.\d{2}|[0-9,]{2,})\s*$"
    )

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        low = line.lower()
        if any(w in low for w in skip_words):
            continue
        m = row_re.match(line)
        if not m:
            continue
        desc = m.group(1).strip(" -:\t")
        qty = _parse_decimal(m.group(2))
        rate = _parse_decimal(m.group(3))
        amount = _parse_decimal(m.group(4))
        if desc and qty and rate:
            # Strip trailing .00 on whole quantities for clean display
            if qty.endswith(".00"):
                qty = qty[:-3]
            items.append(
                {
                    "description": desc,
                    "quantity": qty,
                    "rate": rate,
                    "amount": amount or rate,
                }
            )
        if len(items) >= 25:
            break
    return items


def extract_billing_data_from_pdf(file_bytes: bytes) -> dict:
    """
    Parse text from a PDF byte payload and return extracted Nepal PAN/VAT
    billing fields for auto-filling the Billing form.
    """
    if not file_bytes or not file_bytes.startswith(b"%PDF"):
        raise ValueError("Uploaded file is not a valid PDF document.")
    if len(file_bytes) > MAX_PDF_SIZE_BYTES:
        raise ValueError("PDF file must be 15 MB or smaller.")

    reader = PdfReader(io.BytesIO(file_bytes))
    page_texts: list[str] = []
    for page in reader.pages[:15]:
        txt = page.extract_text() or ""
        if txt.strip():
            page_texts.append(txt)

    full_text = "\n".join(page_texts).strip()
    lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]

    if not full_text:
        return {
            "has_text": False,
            "warning": (
                "No selectable text was found inside this PDF (it may be a photo or scanned image). "
                "You can still attach the PDF and fill in the fields below."
            ),
            "fields": {},
            "line_items": [],
            "raw_text": "",
        }

    # PAN / VAT (Nepal standard 9-digit PAN)
    pan_number = _first_match(
        full_text,
        [
            r"(?:Buyer'?s?\s*PAN|Customer\s*PAN|Party\s*PAN|Vendor\s*PAN|PAN\s*(?:No\.?|Number|#)?|TPIN|VAT\s*(?:No\.?|Number)?)\s*[:\-]?\s*(\d{9})\b",
            r"\bPAN\s*[:\-]?\s*([A-Z0-9\-]{6,15})\b",
            r"\b(\d{9})\b",
        ],
    )

    invoice_number = _first_match(
        full_text,
        [
            r"(?:Tax\s*Invoice|Invoice|Bill|Receipt|Voucher)\s*(?:No\.?|Number|#)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9\-/]{1,32})",
            r"\bInv(?:\.|oice)?\s*#\s*([A-Za-z0-9\-/]{2,32})",
        ],
    )

    raw_date = _first_match(
        full_text,
        [
            r"(?:Invoice\s*Date|Bill\s*Date|Date)\s*[:\-]?\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})",
            r"(?:Invoice\s*Date|Bill\s*Date|Date)\s*[:\-]?\s*(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})",
            r"(?:Invoice\s*Date|Bill\s*Date|Date)\s*[:\-]?\s*([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
            r"\b(\d{4}-\d{2}-\d{2})\b",
        ],
    )
    bill_date = _parse_date(raw_date)

    party_name = _first_match(
        full_text,
        [
            r"(?:Customer\s*Name|Party\s*Name|Buyer'?s?\s*Name|Vendor\s*Name|Supplier\s*Name|Bill\s*To|Billed\s*To|M/s\.?)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9 \t\.\,&'\-]{1,90})",
        ],
    )
    if party_name:
        party_name = party_name.splitlines()[0]
        party_name = re.split(r" {2,}|\t+|\bPAN\b|\bVAT\b|\bDate\b|\bPhone\b|\bInvoice\b", party_name, flags=re.IGNORECASE)[0].strip(" :,-")

    phone = _first_match(
        full_text,
        [
            r"(?:Phone|Tel|Mobile|Contact)\s*(?:No\.?)?\s*[:\-]?\s*(\+?977[ \-]?\d[\d \-]{7,12}|\b9[678]\d{8}\b|\b0\d{2}[ \-]?\d{5,7}\b)",
            r"(\+977[ \-]?9[678]\d{8})",
            r"\b(9[678]\d{8})\b",
        ],
    )

    address = _first_match(
        full_text,
        [
            r"(?:Address|Location)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9 \t,\.\-/]{3,120})",
        ],
    )
    if address:
        address = address.splitlines()[0]
        address = re.split(r" {2,}|\t+|\bPAN\b|\bPhone\b|\bDate\b", address, flags=re.IGNORECASE)[0].strip(" :,-")

    subtotal = _parse_decimal(
        _first_match(
            full_text,
            [
                r"(?:Sub\s*Total|Subtotal|Taxable\s*Amount|Basic\s*Amount)\s*[:\-]?\s*" + CURRENCY_PREFIX + AMOUNT_TOKEN,
            ],
        )
    )
    discount = _parse_decimal(
        _first_match(
            full_text,
            [
                r"(?:Discount)\s*(?:\([^)]*\))?\s*[:\-]?\s*" + CURRENCY_PREFIX + AMOUNT_TOKEN,
            ],
        )
    )
    vat_amount = _parse_decimal(
        _first_match(
            full_text,
            [
                r"(?:VAT|V\.A\.T\.?)\s*(?:\(?\s*13\s*%?\s*\)?)?\s*[:\-]?\s*" + CURRENCY_PREFIX + AMOUNT_TOKEN,
            ],
        )
    )
    grand_total = _parse_decimal(
        _first_match(
            full_text,
            [
                r"(?:Grand\s*Total|Net\s*Total|Total\s*Payable|Total\s*Amount|Amount\s*Due|Net\s*Payable)\s*[:\-]?\s*" + CURRENCY_PREFIX + AMOUNT_TOKEN,
                r"(?:^|\n)\s*Total\s*[:\-]?\s*" + CURRENCY_PREFIX + AMOUNT_TOKEN,
            ],
        )
    )

    # Detect VAT percent if mentioned
    vat_percent = _first_match(full_text, [r"VAT\s*\(?\s*(\d{1,2}(?:\.\d{1,2})?)\s*%" ])
    if not vat_percent and vat_amount and Decimal(vat_amount) > 0:
        vat_percent = "13.00"

    # Detect payment method if present
    payment_method = ""
    low_text = full_text.lower()
    for method_key, keywords in [
        ("esewa", ("esewa", "e-sewa")),
        ("khalti", ("khalti",)),
        ("fonepay", ("fonepay", "qr pay", "qr payment")),
        ("card", ("visa", "mastercard", "debit card", "credit card", "pos")),
        ("bank_transfer", ("bank transfer", "connectips", "cheque", "check")),
        ("cash", ("cash",)),
    ]:
        if any(k in low_text for k in keywords):
            payment_method = method_key
            break

    # Guess purchase vs sale bill
    bill_type = "purchase" if any(k in low_text for k in ("supplier", "vendor", "purchase", "seller pan")) else "sale"

    line_items = _extract_line_items(lines)
    if not subtotal and line_items:
        calc_sub = sum(Decimal(item["amount"]) for item in line_items if item.get("amount"))
        if calc_sub > 0:
            subtotal = f"{calc_sub:.2f}"

    return {
        "has_text": True,
        "warning": "",
        "fields": {
            "bill_type": bill_type,
            "invoice_number": invoice_number,
            "bill_date": bill_date,
            "party_name": party_name,
            "party_pan": pan_number,
            "party_phone": phone,
            "party_address": address,
            "subtotal": subtotal,
            "discount_amount": discount or "0.00",
            "vat_percent": vat_percent or ("13.00" if vat_amount else "0.00"),
            "vat_amount": vat_amount or "0.00",
            "grand_total": grand_total or subtotal,
            "payment_method": payment_method or "cash",
        },
        "line_items": line_items,
        "raw_text": full_text[:4000],
    }
