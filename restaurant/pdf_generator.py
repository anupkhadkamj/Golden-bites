"""
Pure-Python A4 PDF Invoice & Bill Generator for Golden Bite (Nepal PAN / VAT).
Produces standards-compliant PDF 1.4 documents with zero external binary dependencies.
"""

from __future__ import annotations

import io
from decimal import Decimal
from typing import Any


def _pdf_escape(text: str) -> str:
    """Escape text for PDF literal strings using safe Latin-1 / ASCII characters."""
    safe = (
        str(text or "")
        .replace("रु.", "NPR ")
        .replace("—", "-")
        .replace("–", "-")
        .replace("·", "|")
        .replace("“", '"')
        .replace("”", '"')
        .replace("’", "'")
    )
    safe = safe.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _fmt_npr(val: Any) -> str:
    try:
        num = Decimal(str(val or "0"))
    except Exception:
        num = Decimal("0.00")
    return f"NPR {num:,.2f}"


def _wrap_text(text: str, max_chars: int) -> list[str]:
    words = (text or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for w in words[1:]:
        if len(current) + 1 + len(w) <= max_chars:
            current += " " + w
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return lines


def generate_billing_pdf_bytes(
    *,
    restaurant_name: str,
    restaurant_address: str,
    restaurant_phone: str = "",
    restaurant_pan: str = "",
    restaurant_vat: str = "",
    footer_note: str = "",
    bill_code: str = "",
    bill_type_label: str = "Customer Sale Bill",
    invoice_number: str = "",
    bill_date: str = "",
    party_name: str = "",
    party_pan: str = "",
    party_phone: str = "",
    party_address: str = "",
    payment_method_label: str = "Cash",
    payment_status_label: str = "Paid",
    line_items: list[dict[str, Any]] | None = None,
    subtotal: Any = 0,
    discount_amount: Any = 0,
    vat_percent: Any = 0,
    vat_amount: Any = 0,
    grand_total: Any = 0,
    notes: str = "",
) -> bytes:
    """Render a crisp, structured A4 Nepal PAN/VAT Bill PDF and return raw bytes."""
    ops: list[str] = []
    page_w, page_h = 595, 842  # A4 portrait in points
    left = 46
    right = page_w - 46

    def text(x: float, y: float, content: str, *, font: str = "F1", size: int = 10, gray: float = 0.12):
        ops.append(f"{gray:.2f} g BT /{font} {size} Tf {x:.1f} {y:.1f} Td ({_pdf_escape(content)}) Tj ET")

    def text_right(x_right: float, y: float, content: str, *, font: str = "F1", size: int = 10, gray: float = 0.12):
        # Approximate Helvetica glyph width (~0.52 * size per char) for clean right alignment
        approx_w = len(str(content or "")) * size * 0.51
        text(max(left, x_right - approx_w), y, content, font=font, size=size, gray=gray)

    def hline(y: float, *, width: float = 0.7, gray: float = 0.75):
        ops.append(f"{gray:.2f} G {width:.2f} w {left} {y:.1f} m {right} {y:.1f} l S")

    def rect_fill(x: float, y: float, w: float, h: float, gray: float = 0.95):
        ops.append(f"{gray:.2f} g {x:.1f} {y:.1f} {w:.1f} {h:.1f} re f")

    y = page_h - 54

    # Header band
    text(left, y, restaurant_name or "Golden Bite Family Restaurant, Cafe & Cocktails", font="F2", size=15, gray=0.08)
    y -= 16
    if restaurant_address:
        text(left, y, restaurant_address, size=9, gray=0.35)
        y -= 13
    contact_bits = []
    if restaurant_phone:
        contact_bits.append(f"Phone: {restaurant_phone}")
    if restaurant_pan:
        contact_bits.append(f"PAN: {restaurant_pan}")
    if restaurant_vat:
        contact_bits.append(f"VAT: {restaurant_vat}")
    if contact_bits:
        text(left, y, "   |   ".join(contact_bits), size=9, gray=0.25)
        y -= 14

    text_right(right, page_h - 54, "TAX / PAN BILL", font="F2", size=12, gray=0.12)
    text_right(right, page_h - 70, bill_type_label, size=9, gray=0.35)

    y -= 4
    hline(y, width=1.1, gray=0.20)
    y -= 20

    # Metadata & Party details two-column block
    left_y = y
    text(left, left_y, "BILLED TO / PARTY DETAILS", font="F2", size=8, gray=0.45)
    left_y -= 15
    text(left, left_y, party_name or "Walk-in Guest", font="F2", size=11, gray=0.10)
    left_y -= 14
    if party_pan:
        text(left, left_y, f"PAN / VAT No: {party_pan}", size=9, gray=0.22)
        left_y -= 13
    if party_phone:
        text(left, left_y, f"Phone: {party_phone}", size=9, gray=0.28)
        left_y -= 13
    if party_address:
        for addr_line in _wrap_text(f"Address: {party_address}", 46)[:2]:
            text(left, left_y, addr_line, size=9, gray=0.28)
            left_y -= 13

    right_col_x = 360
    right_y = y
    text(right_col_x, right_y, "INVOICE DETAILS", font="F2", size=8, gray=0.45)
    right_y -= 15
    meta_rows = [
        ("Invoice No:", invoice_number or bill_code or "DRAFT"),
        ("Date:", bill_date or "-"),
        ("Payment:", f"{payment_method_label} ({payment_status_label})"),
    ]
    if bill_code and invoice_number:
        meta_rows.insert(1, ("Bill Ref:", bill_code))
    for label, val in meta_rows:
        text(right_col_x, right_y, label, font="F2", size=9, gray=0.35)
        text(right_col_x + 68, right_y, val, size=9, gray=0.12)
        right_y -= 14

    y = min(left_y, right_y) - 14
    hline(y, width=0.6, gray=0.78)
    y -= 22

    # Particulars table header
    rect_fill(left, y - 6, right - left, 22, gray=0.94)
    text(left + 6, y + 1, "S.N.", font="F2", size=9, gray=0.20)
    text(left + 38, y + 1, "Particulars / Dish", font="F2", size=9, gray=0.20)
    text_right(375, y + 1, "Qty", font="F2", size=9, gray=0.20)
    text_right(455, y + 1, "Rate (NPR)", font="F2", size=9, gray=0.20)
    text_right(right - 6, y + 1, "Amount (NPR)", font="F2", size=9, gray=0.20)
    y -= 20

    items = [item for item in (line_items or []) if str(item.get("description", "")).strip()]
    if not items:
        text(left + 38, y, "General Restaurant Dining / Billing Charges", size=9, gray=0.25)
        text_right(375, y, "1", size=9, gray=0.25)
        text_right(455, y, _fmt_npr(subtotal).replace("NPR ", ""), size=9, gray=0.25)
        text_right(right - 6, y, _fmt_npr(subtotal).replace("NPR ", ""), size=9, gray=0.15)
        y -= 18
        hline(y + 6, width=0.4, gray=0.88)
    else:
        for idx, item in enumerate(items[:24], start=1):
            if y < 190:
                break
            desc = str(item.get("description", "")).strip()[:54]
            qty = str(item.get("quantity", "1")).strip()
            if qty.endswith(".00"):
                qty = qty[:-3]
            rate = _fmt_npr(item.get("rate", 0)).replace("NPR ", "")
            amt = _fmt_npr(item.get("amount", 0)).replace("NPR ", "")

            text(left + 6, y, str(idx), size=9, gray=0.30)
            text(left + 38, y, desc, size=9, gray=0.12)
            text_right(375, y, qty, size=9, gray=0.25)
            text_right(455, y, rate, size=9, gray=0.25)
            text_right(right - 6, y, amt, size=9, gray=0.12)
            y -= 18
            hline(y + 6, width=0.4, gray=0.88)

    y -= 14

    # Totals summary box on right
    totals_x = 340
    totals_rows = [
        ("Subtotal", _fmt_npr(subtotal), False),
        ("Discount", f"- {_fmt_npr(discount_amount)}", False),
        (f"VAT ({vat_percent or 0}%)", _fmt_npr(vat_amount), False),
        ("Grand Total", _fmt_npr(grand_total), True),
    ]
    for label, val, is_bold in totals_rows:
        if is_bold:
            hline(y + 12, width=0.9, gray=0.25)
            y -= 4
            rect_fill(totals_x - 8, y - 6, right - totals_x + 8, 22, gray=0.94)
            text(totals_x, y + 1, label, font="F2", size=10, gray=0.08)
            text_right(right - 6, y + 1, val, font="F2", size=11, gray=0.08)
            y -= 24
        else:
            text(totals_x, y, label, size=9, gray=0.30)
            text_right(right - 6, y, val, size=9, gray=0.18)
            y -= 16

    if notes:
        y -= 8
        text(left, y, "Notes:", font="F2", size=9, gray=0.35)
        y -= 13
        for note_line in _wrap_text(notes, 85)[:3]:
            text(left, y, note_line, size=9, gray=0.28)
            y -= 13

    # Signature & footer
    footer_y = 78
    hline(footer_y + 34, width=0.5, gray=0.75)
    text(left, footer_y + 18, "Authorized Signature", size=8, gray=0.45)
    text_right(right, footer_y + 18, "Receiver Signature", size=8, gray=0.45)
    if footer_note:
        text(left, 44, footer_note[:95], size=8, gray=0.45)

    stream_bytes = "\n".join(ops).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n",
        f"6 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("latin-1")
        + stream_bytes
        + b"\nendstream endobj\n",
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets: list[int] = []
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return buf.getvalue()
