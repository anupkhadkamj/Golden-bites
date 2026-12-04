"""Validated, spam-protected Django forms for Reservations and Contact Enquiries."""

from __future__ import annotations

import re
import time
from datetime import timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import BillingRecord, ContactEnquiry, Reservation

PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,25}$")


class SpamProtectedFormMixin:
    """Adds honeypot field and minimum-fill-time check to deter automated spam."""

    def add_spam_fields(self) -> None:
        self.fields["website"] = forms.CharField(
            required=False,
            label="",
            widget=forms.TextInput(
                attrs={
                    "tabindex": "-1",
                    "autocomplete": "off",
                    "aria-hidden": "true",
                    "class": "hp-field",
                }
            ),
        )
        self.fields["form_loaded_at"] = forms.CharField(
            required=False,
            widget=forms.HiddenInput(),
            initial=str(int(time.time())),
        )

    def validate_spam_protection(self, cleaned_data: dict) -> None:
        if cleaned_data.get("website", "").strip():
            raise ValidationError("Unable to process submission. Please try again.")

        raw_ts = (cleaned_data.get("form_loaded_at") or "").strip()
        if raw_ts:
            try:
                loaded_at = int(raw_ts)
                elapsed = int(time.time()) - loaded_at
                if elapsed < 1:
                    raise ValidationError(
                        "Please take a moment to review your details before submitting."
                    )
            except ValueError:
                pass


class ReservationForm(SpamProtectedFormMixin, forms.ModelForm):
    """Table reservation booking form with full server-side validation."""

    class Meta:
        model = Reservation
        fields = [
            "full_name",
            "phone",
            "email",
            "reservation_date",
            "reservation_time",
            "guest_count",
            "seating_preference",
            "special_requests",
        ]
        widgets = {
            "full_name": forms.TextInput(
                attrs={
                    "placeholder": "Your full name",
                    "autocomplete": "name",
                    "required": True,
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "type": "tel",
                    "placeholder": "+977 98XXXXXXXX",
                    "autocomplete": "tel",
                    "required": True,
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "placeholder": "you@example.com",
                    "autocomplete": "email",
                    "required": True,
                }
            ),
            "reservation_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "required": True,
                }
            ),
            "reservation_time": forms.TimeInput(
                attrs={
                    "type": "time",
                    "required": True,
                }
            ),
            "guest_count": forms.NumberInput(
                attrs={
                    "min": 1,
                    "max": 40,
                    "value": 2,
                    "required": True,
                }
            ),
            "seating_preference": forms.Select(),
            "special_requests": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Dietary preferences, high chair, celebration note, or seating request (optional)",
                }
            ),
        }
        labels = {
            "full_name": "Full Name",
            "phone": "Phone Number",
            "email": "Email Address",
            "reservation_date": "Preferred Date",
            "reservation_time": "Preferred Time",
            "guest_count": "Number of Guests",
            "seating_preference": "Seating Preference",
            "special_requests": "Special Requests",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        max_date = today + timedelta(days=120)
        self.fields["reservation_date"].widget.attrs["min"] = today.isoformat()
        self.fields["reservation_date"].widget.attrs["max"] = max_date.isoformat()
        self.add_spam_fields()

    def clean_full_name(self) -> str:
        name = (self.cleaned_data.get("full_name") or "").strip()
        if len(name) < 2:
            raise ValidationError("Please enter your full name.")
        return name

    def clean_phone(self) -> str:
        phone = (self.cleaned_data.get("phone") or "").strip()
        digits = [c for c in phone if c.isdigit()]
        if not PHONE_RE.match(phone) or len(digits) < 7:
            raise ValidationError("Please enter a valid contact phone number.")
        return phone

    def clean_reservation_date(self):
        res_date = self.cleaned_data.get("reservation_date")
        if res_date:
            today = timezone.localdate()
            if res_date < today:
                raise ValidationError("Please select today or a future date.")
            if res_date > today + timedelta(days=120):
                raise ValidationError(
                    "Reservations can be requested up to 120 days in advance."
                )
        return res_date

    def clean(self):
        cleaned = super().clean()
        self.validate_spam_protection(cleaned)

        res_date = cleaned.get("reservation_date")
        res_time = cleaned.get("reservation_time")
        if res_date and res_time:
            now = timezone.localtime()
            if res_date == now.date() and res_time < now.time():
                self.add_error(
                    "reservation_time",
                    "Please choose an upcoming time for today's reservation.",
                )
        return cleaned


class ContactEnquiryForm(SpamProtectedFormMixin, forms.ModelForm):
    """General enquiry form with validation and spam protection."""

    class Meta:
        model = ContactEnquiry
        fields = ["full_name", "email", "phone", "subject", "message"]
        widgets = {
            "full_name": forms.TextInput(
                attrs={
                    "placeholder": "Your full name",
                    "autocomplete": "name",
                    "required": True,
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "placeholder": "you@example.com",
                    "autocomplete": "email",
                    "required": True,
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "type": "tel",
                    "placeholder": "Optional phone number",
                    "autocomplete": "tel",
                }
            ),
            "subject": forms.TextInput(
                attrs={
                    "placeholder": "Private dining, event enquiry, feedback, or general question",
                    "required": True,
                }
            ),
            "message": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": "How may we assist you?",
                    "required": True,
                }
            ),
        }
        labels = {
            "full_name": "Full Name",
            "email": "Email Address",
            "phone": "Phone Number (Optional)",
            "subject": "Subject",
            "message": "Message",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_spam_fields()

    def clean_full_name(self) -> str:
        name = (self.cleaned_data.get("full_name") or "").strip()
        if len(name) < 2:
            raise ValidationError("Please enter your full name.")
        return name

    def clean_phone(self) -> str:
        phone = (self.cleaned_data.get("phone") or "").strip()
        if phone:
            digits = [c for c in phone if c.isdigit()]
            if not PHONE_RE.match(phone) or len(digits) < 7:
                raise ValidationError("Please enter a valid phone number or leave blank.")
        return phone

    def clean_message(self) -> str:
        msg = (self.cleaned_data.get("message") or "").strip()
        if len(msg) < 10:
            raise ValidationError("Please include a brief message (at least 10 characters).")
        return msg

    def clean(self):
        cleaned = super().clean()
        self.validate_spam_protection(cleaned)
        return cleaned


class BillingRecordForm(forms.ModelForm):
    """Nepal PAN/VAT billing form with PDF upload and clean validation."""

    class Meta:
        model = BillingRecord
        fields = [
            "bill_type",
            "invoice_number",
            "bill_date",
            "party_name",
            "party_pan",
            "party_phone",
            "party_address",
            "subtotal",
            "discount_amount",
            "vat_percent",
            "vat_amount",
            "grand_total",
            "payment_method",
            "payment_status",
            "source_pdf",
            "extracted_text",
            "notes",
        ]
        widgets = {
            "bill_type": forms.Select(),
            "invoice_number": forms.TextInput(attrs={"placeholder": "e.g. INV-2083-0142"}),
            "bill_date": forms.DateInput(attrs={"type": "date", "required": True}),
            "party_name": forms.TextInput(
                attrs={"placeholder": "Customer or supplier name", "required": True}
            ),
            "party_pan": forms.TextInput(
                attrs={"placeholder": "9-digit Nepal PAN (e.g. 601234567)", "maxlength": 20}
            ),
            "party_phone": forms.TextInput(attrs={"type": "tel", "placeholder": "+977 98XXXXXXXX"}),
            "party_address": forms.TextInput(attrs={"placeholder": "Mahendranagar, Kanchanpur"}),
            "subtotal": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "discount_amount": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "vat_percent": forms.NumberInput(attrs={"step": "0.01", "min": "0", "max": "100"}),
            "vat_amount": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "grand_total": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "payment_method": forms.Select(),
            "payment_status": forms.Select(),
            "extracted_text": forms.HiddenInput(),
            "notes": forms.Textarea(attrs={"rows": 2, "placeholder": "Optional billing remarks or BS date reference"}),
        }
        labels = {
            "bill_type": "Bill Type",
            "invoice_number": "Invoice / Bill Number",
            "bill_date": "Bill Date",
            "party_name": "Customer / Vendor Name",
            "party_pan": "PAN / VAT Card Number",
            "party_phone": "Phone Number",
            "party_address": "Address",
            "subtotal": "Subtotal (रु.)",
            "discount_amount": "Discount (रु.)",
            "vat_percent": "VAT (%)",
            "vat_amount": "VAT Amount (रु.)",
            "grand_total": "Grand Total (रु.)",
            "payment_method": "Payment Method",
            "payment_status": "Payment Status",
            "source_pdf": "Attached PDF Bill (Optional)",
            "notes": "Notes",
        }

    def clean_party_pan(self) -> str:
        pan = (self.cleaned_data.get("party_pan") or "").strip()
        if pan:
            cleaned = re.sub(r"[\s\-]", "", pan)
            if not re.fullmatch(r"[A-Za-z0-9]{6,15}", cleaned):
                raise ValidationError("Enter a valid Nepal PAN / VAT number (typically 9 digits).")
            return cleaned
        return pan
