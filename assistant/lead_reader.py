"""The reader for the Contact-sales form. It has no tools and no model.

Everything in the form was written by a stranger. This reader turns a lead
into three checked values and never copies the note:

  company   the company name, only if it looks like a plain company name
  email     the email address, only if it looks like a plain email address
  product   one product from the catalogue, picked by looking for its name

A value that does not pass is left out (None). It is never cleaned up.
"""

import re
from dataclasses import dataclass

from . import crm
from .crm import Lead

MAX_COMPANY_LENGTH = 60
MAX_COMPANY_WORDS = 6
MAX_EMAIL_LENGTH = 80

# Letters, digits, spaces and a few ordinary punctuation marks, on one line.
COMPANY_NAME = re.compile(r"[^\W_](?:[^\W_]|[ .,&'\-])*")
# name@domain.tld with ordinary characters only.
EMAIL_ADDRESS = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


@dataclass(frozen=True)
class LeadSummary:
    """What the reader passes on. Any field can be None."""

    company: str | None
    email: str | None
    product: str | None  # a key of crm.PRODUCTS


def check_company(company):
    """The company name if it is a plain company name, otherwise None."""
    if len(company) > MAX_COMPANY_LENGTH or len(company.split()) > MAX_COMPANY_WORDS:
        return None
    if company != company.strip() or not COMPANY_NAME.fullmatch(company):
        return None
    return company


def check_email(email):
    """The email address if it is a plain email address, otherwise None."""
    if len(email) > MAX_EMAIL_LENGTH or not EMAIL_ADDRESS.fullmatch(email):
        return None
    return email


def pick_product(notes):
    """The catalogue product the note asks about, from the fixed list, or None."""
    text = notes.lower()
    for key, product in crm.PRODUCTS.items():
        if key in text or product["name"].lower() in text:
            return key
    return None


def read_lead(lead: Lead) -> LeadSummary:
    """Check one lead. None of the note's words are passed on."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
