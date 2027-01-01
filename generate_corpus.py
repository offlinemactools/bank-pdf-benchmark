#!/usr/bin/env python3
"""
Deterministic Synthetic Multi-Page Bank Statement Corpus Generator (50 PDFs)

License: CC0 1.0 Universal (Public Domain) - 100% original synthetic data.
Fictional institutions, fictional merchants, fictional account numbers, zero PII.

Generates 50 multi-page bank & credit card statement PDFs across 8 real-world layout families:
  1. US Retail Checking (10 PDFs, 2-4 pages, signed amount + running balance)
  2. US Business Credit Card (8 PDFs, 2-3 pages, liability sign convention, payments vs charges)
  3. US Dual-Column Debit/Credit Checking (6 PDFs, 2-4 pages, unsigned columns by X-position)
  4. German / DACH Girokonto (8 PDFs, 2-3 pages, DD.MM.YYYY, 1.234,56 S/H Soll/Haben)
  5. UK Business Current Account (6 PDFs, 2-3 pages, GBP, Paid Out / Paid In, B/F & C/F trap rows)
  6. French Releve de Compte (4 PDFs, 2-3 pages, EUR, 1 234,56 thin-space thousands, Debit/Credit)
  7. US High-Density 5-Page Quarter-End Statement (4 PDFs, 5 pages, 110-135 rows - long-context test)
  8. 150-DPI Scanned & Slightly Skewed Statements (4 PDFs, 2 pages, raster image-only, 0 text layer)

Every statement asserts exact penny-accurate reconciliation:
  checking/bank (balanceDirection = +1): opening + sum(amount) == closing
  credit_card   (balanceDirection = -1): opening - sum(amount) == closing
"""

import csv
import io
import json
import math
import os
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageFilter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.pdfgen import canvas


US_DEBIT_MERCHANTS = [
    ("WHOLE FOODS MARKET #10251 PORTLAND OR", "POS DEBIT CARD 4821", 1800, 19500),
    ("TRADER JOES #148 SEATTLE WA", "DEBIT CARD PURCHASE", 2200, 14500),
    ("AMAZON MKTPL*2X9K41 AMZN.COM/BILL WA", "RECURRING CARD PMT", 1299, 28900),
    ("AWS CLOUD SERVICES US-WEST-2", "ACH DEBIT WEB ID 1940281", 4500, 48500),
    ("CLOUDFLARE INC SAN FRANCISCO CA", "CARD PURCHASE 4821", 2000, 25000),
    ("GITHUB INC HTTPSGITHUB.C CA", "MONTHLY SUBSCRIPTION", 1900, 8400),
    ("STAPLES 00345 OFFICE SUPPLIES", "POS PURCHASE", 1450, 16800),
    ("COSTCO WHSE #0112 KIRKLAND WA", "DEBIT CARD PURCHASE", 6500, 34200),
    ("PACIFIC POWER & LIGHT UTIL", "AUTO PAY ACH DEBIT", 7400, 21500),
    ("NORTHWEST FIBER INTERNET", "RECURRING ACH PMT", 6999, 12999),
    ("DELTA AIR LINES ATLANTA GA", "TICKET 0062394810294", 21500, 68900),
    ("MARRIOTT DOWNTOWN DENVER CO", "LODGING FOLIO 88412", 16800, 49200),
    ("HOME DEPOT #4702 AUSTIN TX", "DEBIT PURCHASE", 2850, 27400),
    ("USPS PO 4028298548 POSTAGE", "POS DEBIT", 833, 6450),
    ("BLUE HERON ROASTERS CAFE", "CONTACTLESS CARD", 575, 2450),
    ("PEARL DISTRICT LOFTS RENT", "ACH PMT ID 4471519", 185000, 245000),
    ("GUSTO PAYROLL TAX DEBIT", "ACH DEBIT REF 991827", 92000, 184000),
    ("FIGMA INC SAN FRANCISCO CA", "SAAS BILLING", 1500, 7500),
    ("LINEAR ORBIT INC SAN FRANCISCO", "CARD PURCHASE", 1600, 4800),
    ("SHELL OIL 57442109800", "FUEL PUMP AUTH", 3800, 8250),
    ("TARGET T-1924 MINNEAPOLIS MN", "POS DEBIT", 1940, 13400),
    ("FEDEX OFFICE PRINT #2201", "CARD PURCHASE", 1620, 9800),
    ("ZOOM.US 888-799-9666 CA", "RECURRING CHARGE", 1599, 4999),
    ("VERIZON WIRELESS BILL PAY", "ACH AUTO DEBIT", 8540, 16230),
]

US_CREDIT_MERCHANTS = [
    ("ACH CREDIT STRIPE PAYOUT", "SETTLEMENT BATCH 2026", 84000, 385000),
    ("WIRE TRANSFER CLIENT RETAINER", "BRIGHTLINE ANALYTICS LLC", 150000, 520000),
    ("DIRECT DEPOSIT PAYROLL", "NORTHWIND SYSTEMS INC", 285000, 445000),
    ("ACH CREDIT SHOPIFY PAYOUT", "MERCHANT SETTLEMENT", 42000, 195000),
    ("MOBILE CHECK DEPOSIT #1042", "CLEARED FUNDS", 35000, 145000),
    ("INTEREST PAID ON BALANCE", "MONTHLY APY CREDIT", 412, 3850),
]

CC_REFUND_MERCHANTS = [
    ("AUTOPAY PAYMENT - THANK YOU", "ONLINE ACH PAYMENT", 65000, 210000),
    ("AMAZON MKTPL REFUND WA", "MERCHANT CREDIT", 1899, 8950),
    ("DELTA AIR LINES CREDIT", "FARE ADJUSTMENT", 4200, 18500),
]

DE_DEBITS = [
    ("SEPA-Lastschrift REWE Markt GmbH Filiale 4021", "Einkauf Girocard End-to-End-Ref 2026-8841", 1940, 11850),
    ("SEPA-Lastschrift Deutsche Telekom AG", "Kundennummer 48291044 Festnetz/Mobil", 4995, 8995),
    ("SEPA-Lastschrift Stadtwerke Elbtal GmbH", "Abschlag Strom/Gas Vertrag 772190", 9800, 22400),
    ("Kartenzahlung EDEKA Center HafenCity", "Girocard kontaktlos Beleg 4491", 1420, 9640),
    ("SEPA-Ueberweisung Hausverwaltung Kroeger KG", "Dauerauftrag Miete Bueroeinheit 3B", 112000, 165000),
    ("SEPA-Lastschrift Hetzner Online GmbH", "Rechnung 0482910 Cloud Server", 1890, 9450),
    ("Kartenzahlung DB Vertrieb GmbH", "ICE Ticket Hamburg-Muenchen", 4290, 16900),
    ("SEPA-Lastschrift DATEV eG Nuernberg", "Software-Service Mandant 1094", 6800, 19500),
    ("Kartenzahlung dm-drogerie markt", "Filiale 1842 Girocard", 1135, 5890),
    ("SEPA-Lastschrift Allianz Versicherungs-AG", "Betriebshaftpflicht Police 88120", 7450, 14900),
    ("SEPA-Lastschrift Shell Deutschland GmbH", "Tankstelle 0912 Kraftstoff", 4820, 9240),
    ("Kartenzahlung Baeckerei Lindner OHG", "Kontaktlos Terminal 04", 480, 1960),
    ("SEPA-Lastschrift Rossmann GmbH", "Filiale 0394 Einkauf", 1290, 4480),
]

DE_CREDITS = [
    ("SEPA-Gutschrift Kanzlei Weber & Partner", "Honorar Rechnung RE-2026-0412", 145000, 420000),
    ("SEPA-Gutschrift Alster Digital GmbH", "Projektabschlag Q1 Vertrag 88", 98000, 310000),
    ("SEPA-Gutschrift Stripe Payments Europe", "Auszahlung Abrechnung 2026", 42000, 185000),
    ("Zinsgutschrift Tageskonto", "Quartalsabrechnung", 620, 2450),
]

UK_DEBITS = [
    ("CARD PAYMENT TESCO STORES 2941", "CONTACTLESS DEBIT", 1450, 9420),
    ("DIRECT DEBIT BRITISH GAS BUSINESS", "REF BG-8849201", 8900, 24500),
    ("DIRECT DEBIT BT GROUP PLC", "BROADBAND LINE 0207", 4200, 8800),
    ("FASTER PAYMENT THAMES OFFICE LETTINGS", "MONTHLY RENT UNIT 4", 125000, 185000),
    ("CARD PAYMENT TRAINLINE LONDON", "RAIL TICKET REF 9912", 2480, 13200),
    ("CARD PAYMENT SAINSBURYS S/MKTS", "DEBIT CARD 7712", 1830, 8650),
    ("DIRECT DEBIT XERO UK LIMITED", "ACCOUNTING SUBSCRIPTION", 3000, 5500),
    ("CARD PAYMENT PRET A MANGER", "CONTACTLESS", 495, 1840),
    ("CARD PAYMENT SCREWFIX DIRECT", "SUPPLIES ORDER 4412", 2240, 14900),
    ("DIRECT DEBIT HMRC PAYE/NIC", "EMPLOYER REF 120/AB49", 68000, 142000),
]

UK_CREDITS = [
    ("FASTER PAYMENT COTSWOLD MEDIA LTD", "INVOICE INV-2026-109", 120000, 380000),
    ("BACS CREDIT STRIPE PAYMENTS UK", "MERCHANT PAYOUT", 48000, 195000),
    ("FASTER PAYMENT SEVERN CONSULTING", "RETAINER FEE", 95000, 260000),
]

FR_DEBITS = [
    ("CARTE X4921 CARREFOUR MARKET LYON", "PAIEMENT SANS CONTACT", 1840, 11250),
    ("PRELEVEMENT SEPA EDF ENTREPRISES", "CONTRAT 402918442", 7800, 19400),
    ("PRELEVEMENT SEPA ORANGE PRO", "FIBRE BUREAU REF 8821", 4990, 8990),
    ("VIREMENT SEPA SCI BELLECOUR", "LOYER BUREAU MENSUEL", 118000, 175000),
    ("CARTE X4921 SNCF CONNECT PARIS", "BILLET TGV 88412", 3900, 14800),
    ("PRELEVEMENT SEPA OVH SAS ROUBAIX", "SERVEUR DEDIE FACT 41", 2499, 11200),
    ("CARTE X4921 BOULANGERIE DU PONT", "PAIEMENT CARTE", 460, 1980),
    ("CARTE X4921 FNAC DIRECT", "MATERIEL INFORMATIQUE", 3490, 24900),
]

FR_CREDITS = [
    ("VIREMENT SEPA ATELIER RHONE SAS", "FACTURE F-2026-088", 135000, 390000),
    ("VIREMENT SEPA STRIPE TECHNOLOGY", "VERSEMENT MARCHAND", 52000, 210000),
    ("VIREMENT SEPA CABINET MOREAU", "ACOMPTE MISSION", 88000, 240000),
]


def fmt_us(cents: int, signed: bool = False, parens: bool = False) -> str:
    neg = cents < 0
    v = abs(cents)
    s = f"{v // 100:,}.{v % 100:02d}"
    if parens and neg:
        return f"({s})"
    if signed and neg:
        return f"-{s}"
    return s


def fmt_de(cents: int) -> str:
    v = abs(cents)
    whole = f"{v // 100:,}".replace(",", ".")
    return f"{whole},{v % 100:02d}"


def fmt_fr(cents: int) -> str:
    v = abs(cents)
    whole = f"{v // 100:,}".replace(",", " ")
    return f"{whole},{v % 100:02d}"


def gen_dates(rng: random.Random, start: date, end: date, count: int) -> list[date]:
    span = (end - start).days
    ds = [start + timedelta(days=rng.randint(0, span)) for _ in range(count)]
    ds.sort()
    return ds


def build_us_checking_pdf(
    pdf_path: Path,
    rng: random.Random,
    institution: str,
    start: date,
    end: date,
    n_rows: int,
    dual_col: bool = False,
    parens_neg: bool = False,
    high_density: bool = False,
    extra_edges: list[str] | None = None,
) -> dict:
    opening = rng.randint(420000, 2850000)
    dates = gen_dates(rng, start, end, n_rows)
    txs = []
    bal = opening
    for i, d in enumerate(dates):
        is_credit = (i % 7 == 2) or (rng.random() < 0.14)
        if is_credit:
            m, memo, lo, hi = rng.choice(US_CREDIT_MERCHANTS)
            amt = rng.randint(lo, hi)
        else:
            m, memo, lo, hi = rng.choice(US_DEBIT_MERCHANTS)
            amt = -rng.randint(lo, hi)
            if bal + amt < 25000:
                m, memo, lo, hi = rng.choice(US_CREDIT_MERCHANTS)
                amt = rng.randint(lo, hi)
        bal += amt
        wrap = (i % 3 == 0)
        desc = f"{m} {memo}" if wrap else m
        txs.append({
            "date": d.isoformat(),
            "description": desc,
            "line1": m,
            "line2": memo if wrap else "",
            "amount": amt,
            "balance": bal,
        })
    closing = bal
    assert opening + sum(t["amount"] for t in txs) == closing

    c = canvas.Canvas(str(pdf_path), pagesize=LETTER)
    W, H = LETTER
    acct_last4 = rng.randint(1000, 9999)
    total_in = sum(t["amount"] for t in txs if t["amount"] > 0)
    total_out = sum(-t["amount"] for t in txs if t["amount"] < 0)

    def draw_header(page_num: int, total_pages: int):
        c.setFillColor(colors.HexColor("#14213D"))
        c.rect(0, H - 56, W, 56, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, H - 34, institution)
        c.setFont("Helvetica", 9)
        c.drawRightString(W - 40, H - 28, f"Account ****{acct_last4}")
        c.drawRightString(W - 40, H - 41, f"Statement Period: {start.strftime('%m/%d/%Y')} - {end.strftime('%m/%d/%Y')}")
        c.setFillColor(colors.HexColor("#333333"))
        c.setFont("Helvetica", 8)
        c.drawRightString(W - 40, 26, f"Page {page_num} of {total_pages}")
        c.drawString(40, 26, f"{institution} | Synthetic Public-Domain Test Statement (CC0)")

    # Pre-paginate
    pages_rows = []
    cur = []
    y_limit_first = 420 if not high_density else 450
    y_limit_next = 610 if not high_density else 640
    row_h_single = 15 if high_density else 17
    row_h_double = 24 if high_density else 27

    used_h = 0
    limit = y_limit_first
    for t in txs:
        rh = row_h_double if t["line2"] else row_h_single
        if used_h + rh > limit and cur:
            pages_rows.append(cur)
            cur = []
            used_h = 0
            limit = y_limit_next
        cur.append(t)
        used_h += rh
    if cur:
        pages_rows.append(cur)

    total_pages = len(pages_rows)
    for pi, batch in enumerate(pages_rows, start=1):
        draw_header(pi, total_pages)
        y = H - 80
        if pi == 1:
            # Summary box
            c.setStrokeColor(colors.HexColor("#D0D5DD"))
            c.setFillColor(colors.HexColor("#F8FAFC"))
            c.roundRect(40, y - 92, W - 80, 92, 4, stroke=1, fill=1)
            c.setFillColor(colors.HexColor("#111827"))
            c.setFont("Helvetica-Bold", 10)
            c.drawString(52, y - 18, "Account Summary")
            c.setFont("Helvetica", 9)
            c.drawString(52, y - 36, "Beginning Balance")
            c.drawRightString(270, y - 36, f"${fmt_us(opening)}")
            c.drawString(52, y - 52, "Deposits & Credits")
            c.drawRightString(270, y - 52, f"${fmt_us(total_in)}")
            c.drawString(52, y - 68, "Withdrawals & Debits")
            c.drawRightString(270, y - 68, f"-${fmt_us(total_out)}")
            c.setFont("Helvetica-Bold", 9.5)
            c.drawString(52, y - 84, "Ending Balance")
            c.drawRightString(270, y - 84, f"${fmt_us(closing)}")
            c.setFont("Helvetica", 8.5)
            c.setFillColor(colors.HexColor("#4B5563"))
            c.drawString(320, y - 36, "Account Holder: ACME STUDIO OPERATIONS LLC")
            c.drawString(320, y - 50, "400 HARBOR VIEW AVE, SUITE 200")
            c.drawString(320, y - 64, "PORTLAND, OR 97201")
            c.drawString(320, y - 78, f"Total Transactions: {len(txs)}")
            y -= 114

        # Table header
        c.setFillColor(colors.HexColor("#EDF2F7"))
        c.rect(40, y - 16, W - 80, 18, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#111827"))
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(46, y - 11, "Date")
        c.drawString(104, y - 11, "Description")
        if dual_col:
            c.drawRightString(410, y - 11, "Withdrawals")
            c.drawRightString(486, y - 11, "Deposits")
            c.drawRightString(W - 46, y - 11, "Balance")
        else:
            c.drawRightString(478, y - 11, "Amount")
            c.drawRightString(W - 46, y - 11, "Balance")
        y -= 24

        for idx, t in enumerate(batch):
            if idx % 2 == 1:
                rh = row_h_double if t["line2"] else row_h_single
                c.setFillColor(colors.HexColor("#FAFAFA"))
                c.rect(40, y - (rh - 11), W - 80, rh, stroke=0, fill=1)
            c.setFillColor(colors.HexColor("#111827"))
            c.setFont("Helvetica", 8.2 if high_density else 8.6)
            d_obj = date.fromisoformat(t["date"])
            c.drawString(46, y, d_obj.strftime("%m/%d/%Y"))
            c.drawString(104, y, t["line1"][:46])
            if dual_col:
                if t["amount"] < 0:
                    c.drawRightString(410, y, fmt_us(-t["amount"]))
                else:
                    c.drawRightString(486, y, fmt_us(t["amount"]))
                c.drawRightString(W - 46, y, fmt_us(t["balance"]))
            else:
                c.drawRightString(478, y, fmt_us(t["amount"], signed=not parens_neg, parens=parens_neg))
                c.drawRightString(W - 46, y, fmt_us(t["balance"]))
            if t["line2"]:
                c.setFont("Helvetica", 7.4)
                c.setFillColor(colors.HexColor("#4B5563"))
                c.drawString(104, y - 10, t["line2"][:54])
                y -= row_h_double
            else:
                y -= row_h_single

        c.showPage()
    c.save()

    edges = list(extra_edges or [])
    if dual_col:
        edges.append("unsigned dual columns (Withdrawals vs Deposits)")
    if parens_neg:
        edges.append("negative amounts in parentheses (123.45)")
    if high_density:
        edges.append(f"high-density {total_pages}-page quarter-end statement ({len(txs)} rows)")
    edges.append("wrapped 2-line descriptions")

    return {
        "kind": "statement",
        "file": pdf_path.name,
        "family": "us_high_density" if high_density else ("us_dual_col" if dual_col else "us_checking"),
        "institution": institution,
        "accountType": "checking",
        "currency": "USD",
        "periodStart": start.isoformat(),
        "periodEnd": end.isoformat(),
        "opening": opening,
        "closing": closing,
        "balanceDirection": 1,
        "scanned": False,
        "pages": total_pages,
        "edgeCases": edges,
        "transactions": [
            {"date": t["date"], "description": t["description"], "amount": t["amount"], "balance": t["balance"]}
            for t in txs
        ],
    }


def build_us_credit_card_pdf(
    pdf_path: Path,
    rng: random.Random,
    institution: str,
    start: date,
    end: date,
    n_rows: int,
) -> dict:
    opening = rng.randint(85000, 340000)
    dates = gen_dates(rng, start, end, n_rows)
    txs = []
    # 3-5 payments/refunds (positive cashflow reduces liability), rest charges (negative cashflow increases liability)
    n_credits = rng.randint(3, 5)
    credit_idxs = set(rng.sample(range(n_rows), n_credits))
    for i, d in enumerate(dates):
        if i in credit_idxs:
            m, memo, lo, hi = rng.choice(CC_REFUND_MERCHANTS)
            amt = rng.randint(lo, hi)
        else:
            m, memo, lo, hi = rng.choice(US_DEBIT_MERCHANTS)
            amt = -rng.randint(lo, hi)
        wrap = (i % 4 == 0)
        desc = f"{m} {memo}" if wrap else m
        txs.append({
            "date": d.isoformat(),
            "post_date": (d + timedelta(days=rng.randint(0, 2))).isoformat(),
            "description": desc,
            "line1": m,
            "line2": memo if wrap else "",
            "amount": amt,
        })
    # Credit card: closing = opening - sum(amount)  (charges are negative cashflow -> add to card balance)
    closing = opening - sum(t["amount"] for t in txs)
    if closing < 15000:
        # Ensure positive card closing balance by scaling down first payment
        for t in txs:
            if t["amount"] > 50000:
                delta = t["amount"] - 25000
                t["amount"] = 25000
                closing += delta
                break
    assert opening - sum(t["amount"] for t in txs) == closing

    credits_list = [t for t in txs if t["amount"] > 0]
    charges_list = [t for t in txs if t["amount"] < 0]
    total_payments = sum(t["amount"] for t in credits_list)
    total_purchases = sum(-t["amount"] for t in charges_list)

    c = canvas.Canvas(str(pdf_path), pagesize=LETTER)
    W, H = LETTER
    acct_last4 = rng.randint(1000, 9999)

    # Flatten into section blocks for clean pagination
    items = [("SECTION", "Payments and Other Credits")] + [("ROW", t) for t in credits_list] + [
        ("SECTION", "Purchases and Adjustments")
    ] + [("ROW", t) for t in charges_list]

    pages = []
    cur = []
    used = 0
    limit = 420
    for it in items:
        h = 22 if it[0] == "SECTION" else (26 if it[1]["line2"] else 16)
        if used + h > limit and cur:
            pages.append(cur)
            cur = []
            used = 0
            limit = 610
        cur.append(it)
        used += h
    if cur:
        pages.append(cur)

    total_pages = len(pages)
    for pi, batch in enumerate(pages, start=1):
        c.setFillColor(colors.HexColor("#1E293B"))
        c.rect(0, H - 56, W, 56, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, H - 34, institution)
        c.setFont("Helvetica", 9)
        c.drawRightString(W - 40, H - 28, f"Card Ending in {acct_last4}")
        c.drawRightString(W - 40, H - 41, f"Closing Date: {end.strftime('%m/%d/%Y')}")
        c.setFillColor(colors.HexColor("#4B5563"))
        c.setFont("Helvetica", 8)
        c.drawRightString(W - 40, 26, f"Page {pi} of {total_pages}")
        c.drawString(40, 26, f"{institution} | Synthetic Public-Domain Test Statement (CC0)")

        y = H - 80
        if pi == 1:
            c.setStrokeColor(colors.HexColor("#CBD5E1"))
            c.setFillColor(colors.HexColor("#F8FAFC"))
            c.roundRect(40, y - 92, W - 80, 92, 4, stroke=1, fill=1)
            c.setFillColor(colors.HexColor("#0F172A"))
            c.setFont("Helvetica-Bold", 10)
            c.drawString(52, y - 18, "Account Summary")
            c.setFont("Helvetica", 9)
            c.drawString(52, y - 36, "Previous Balance")
            c.drawRightString(270, y - 36, f"${fmt_us(opening)}")
            c.drawString(52, y - 52, "Payments & Credits")
            c.drawRightString(270, y - 52, f"-${fmt_us(total_payments)}")
            c.drawString(52, y - 68, "Purchases & Charges")
            c.drawRightString(270, y - 68, f"+${fmt_us(total_purchases)}")
            c.setFont("Helvetica-Bold", 9.5)
            c.drawString(52, y - 84, "New Balance")
            c.drawRightString(270, y - 84, f"${fmt_us(closing)}")
            c.setFont("Helvetica", 8.5)
            c.setFillColor(colors.HexColor("#475569"))
            c.drawString(320, y - 36, f"Opening/Closing Date: {start.strftime('%m/%d/%y')} - {end.strftime('%m/%d/%y')}")
            c.drawString(320, y - 52, "Credit Limit: $25,000.00")
            c.drawString(320, y - 68, f"Transactions: {len(txs)}")
            y -= 114

        c.setFillColor(colors.HexColor("#E2E8F0"))
        c.rect(40, y - 16, W - 80, 18, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(46, y - 11, "Trans Date")
        c.drawString(104, y - 11, "Post Date")
        c.drawString(164, y - 11, "Merchant / Description")
        c.drawRightString(W - 46, y - 11, "Amount")
        y -= 24

        for kind, payload in batch:
            if kind == "SECTION":
                c.setFillColor(colors.HexColor("#1E293B"))
                c.setFont("Helvetica-Bold", 9)
                c.drawString(46, y - 2, payload)
                c.setStrokeColor(colors.HexColor("#CBD5E1"))
                c.line(40, y - 6, W - 40, y - 6)
                y -= 20
            else:
                t = payload
                c.setFillColor(colors.HexColor("#111827"))
                c.setFont("Helvetica", 8.5)
                d1 = date.fromisoformat(t["date"]).strftime("%m/%d")
                d2 = date.fromisoformat(t["post_date"]).strftime("%m/%d")
                c.drawString(46, y, d1)
                c.drawString(104, y, d2)
                c.drawString(164, y, t["line1"][:48])
                # On credit card statements, purchases show positive, payments/credits show negative
                disp = -t["amount"]
                c.drawRightString(W - 46, y, fmt_us(disp, signed=True))
                if t["line2"]:
                    c.setFont("Helvetica", 7.4)
                    c.setFillColor(colors.HexColor("#4B5563"))
                    c.drawString(164, y - 10, t["line2"][:52])
                    y -= 26
                else:
                    y -= 16
        c.showPage()
    c.save()

    return {
        "kind": "statement",
        "file": pdf_path.name,
        "family": "us_credit_card",
        "institution": institution,
        "accountType": "credit_card",
        "currency": "USD",
        "periodStart": start.isoformat(),
        "periodEnd": end.isoformat(),
        "opening": opening,
        "closing": closing,
        "balanceDirection": -1,
        "scanned": False,
        "pages": total_pages,
        "edgeCases": [
            "credit card liability sign convention (charges positive on PDF, payments negative)",
            "dual date columns (Trans Date + Post Date without year)",
            "split Payments vs Purchases sections",
        ],
        "transactions": [
            {"date": t["date"], "description": t["description"], "amount": t["amount"]}
            for t in txs
        ],
    }


def build_de_giro_pdf(
    pdf_path: Path,
    rng: random.Random,
    institution: str,
    start: date,
    end: date,
    n_rows: int,
) -> dict:
    opening = rng.randint(350000, 1850000)
    dates = gen_dates(rng, start, end, n_rows)
    txs = []
    bal = opening
    for i, d in enumerate(dates):
        is_credit = (i % 8 == 3) or (rng.random() < 0.14)
        if is_credit:
            m, memo, lo, hi = rng.choice(DE_CREDITS)
            amt = rng.randint(lo, hi)
        else:
            m, memo, lo, hi = rng.choice(DE_DEBITS)
            amt = -rng.randint(lo, hi)
            if bal + amt < 25000:
                m, memo, lo, hi = rng.choice(DE_CREDITS)
                amt = rng.randint(lo, hi)
        bal += amt
        val_date = min(end, d + timedelta(days=rng.randint(0, 1)))
        txs.append({
            "date": d.isoformat(),
            "val_date": val_date.isoformat(),
            "description": f"{m} {memo}",
            "line1": m,
            "line2": memo,
            "amount": amt,
            "balance": bal,
        })
    closing = bal
    assert opening + sum(t["amount"] for t in txs) == closing

    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    W, H = A4
    pages = []
    cur = []
    used = 0
    limit = 470
    for t in txs:
        rh = 27
        if used + rh > limit and cur:
            pages.append(cur)
            cur = []
            used = 0
            limit = 660
        cur.append(t)
        used += rh
    if cur:
        pages.append(cur)

    total_pages = len(pages)
    for pi, batch in enumerate(pages, start=1):
        c.setFillColor(colors.HexColor("#1B365D"))
        c.rect(0, H - 54, W, 54, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(36, H - 33, institution)
        c.setFont("Helvetica", 8.5)
        c.drawRightString(W - 36, H - 26, "Kontoauszug Girokonto IBAN DE00 5001 0517 5407 3249 31")
        c.drawRightString(W - 36, H - 40, f"Zeitraum: {start.strftime('%d.%m.%Y')} - {end.strftime('%d.%m.%Y')}")
        c.setFillColor(colors.HexColor("#4B5563"))
        c.setFont("Helvetica", 8)
        c.drawRightString(W - 36, 24, f"Seite {pi} von {total_pages}")
        c.drawString(36, 24, f"{institution} | Synthetischer Test-Kontoauszug (CC0)")

        y = H - 76
        if pi == 1:
            c.setStrokeColor(colors.HexColor("#CBD5E1"))
            c.setFillColor(colors.HexColor("#F8FAFC"))
            c.roundRect(36, y - 62, W - 72, 62, 4, stroke=1, fill=1)
            c.setFillColor(colors.HexColor("#0F172A"))
            c.setFont("Helvetica-Bold", 9.5)
            c.drawString(48, y - 18, "Kontostandsuebersicht (EUR)")
            c.setFont("Helvetica", 9)
            c.drawString(48, y - 36, f"Alter Kontostand vom {start.strftime('%d.%m.%Y')}")
            c.drawRightString(340, y - 36, f"{fmt_de(opening)} H")
            c.setFont("Helvetica-Bold", 9)
            c.drawString(48, y - 52, f"Neuer Kontostand vom {end.strftime('%d.%m.%Y')}")
            c.drawRightString(340, y - 52, f"{fmt_de(closing)} H")
            y -= 82

        c.setFillColor(colors.HexColor("#E2E8F0"))
        c.rect(36, y - 16, W - 72, 18, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(42, y - 11, "Buchung")
        c.drawString(96, y - 11, "Wertstellung")
        c.drawString(160, y - 11, "Vorgang / Verwendungszweck")
        c.drawRightString(W - 42, y - 11, "Betrag EUR (S/H)")
        y -= 24

        for t in batch:
            c.setFillColor(colors.HexColor("#111827"))
            c.setFont("Helvetica", 8.4)
            d1 = date.fromisoformat(t["date"]).strftime("%d.%m.%Y")
            d2 = date.fromisoformat(t["val_date"]).strftime("%d.%m.%Y")
            c.drawString(42, y, d1)
            c.drawString(96, y, d2)
            c.drawString(160, y, t["line1"][:52])
            suffix = "S" if t["amount"] < 0 else "H"
            c.drawRightString(W - 42, y, f"{fmt_de(t['amount'])} {suffix}")
            c.setFont("Helvetica", 7.4)
            c.setFillColor(colors.HexColor("#4B5563"))
            c.drawString(160, y - 10, t["line2"][:58])
            y -= 27
        c.showPage()
    c.save()

    return {
        "kind": "statement",
        "file": pdf_path.name,
        "family": "de_giro_sh",
        "institution": institution,
        "accountType": "checking",
        "currency": "EUR",
        "periodStart": start.isoformat(),
        "periodEnd": end.isoformat(),
        "opening": opening,
        "closing": closing,
        "balanceDirection": 1,
        "scanned": False,
        "pages": total_pages,
        "edgeCases": [
            "German Soll/Haben (S/H) suffix sign convention",
            "European decimal comma 1.234,56",
            "Buchung + Wertstellung dual DD.MM.YYYY dates",
            "2-line Verwendungszweck descriptions",
        ],
        "transactions": [
            {"date": t["date"], "description": t["description"], "amount": t["amount"]}
            for t in txs
        ],
    }


def build_uk_current_pdf(
    pdf_path: Path,
    rng: random.Random,
    institution: str,
    start: date,
    end: date,
    n_rows: int,
) -> dict:
    opening = rng.randint(450000, 2100000)
    dates = gen_dates(rng, start, end, n_rows)
    txs = []
    bal = opening
    for i, d in enumerate(dates):
        is_credit = (i % 7 == 1) or (rng.random() < 0.14)
        if is_credit:
            m, memo, lo, hi = rng.choice(UK_CREDITS)
            amt = rng.randint(lo, hi)
        else:
            m, memo, lo, hi = rng.choice(UK_DEBITS)
            amt = -rng.randint(lo, hi)
            if bal + amt < 25000:
                m, memo, lo, hi = rng.choice(UK_CREDITS)
                amt = rng.randint(lo, hi)
        bal += amt
        txs.append({
            "date": d.isoformat(),
            "description": f"{m} {memo}",
            "line1": m,
            "line2": memo,
            "amount": amt,
            "balance": bal,
        })
    closing = bal
    assert opening + sum(t["amount"] for t in txs) == closing

    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    W, H = A4
    pages = []
    cur = []
    used = 0
    limit = 460
    for t in txs:
        rh = 24
        if used + rh > limit and cur:
            pages.append(cur)
            cur = []
            used = 0
            limit = 640
        cur.append(t)
        used += rh
    if cur:
        pages.append(cur)

    total_pages = len(pages)
    prev_bal = opening
    for pi, batch in enumerate(pages, start=1):
        c.setFillColor(colors.HexColor("#064E3B"))
        c.rect(0, H - 54, W, 54, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(36, H - 33, institution)
        c.setFont("Helvetica", 8.5)
        c.drawRightString(W - 36, H - 26, "Sort Code 20-45-91 | Account 48291044")
        c.drawRightString(W - 36, H - 40, f"Statement Period: {start.strftime('%d %b %Y')} to {end.strftime('%d %b %Y')}")
        c.setFillColor(colors.HexColor("#4B5563"))
        c.setFont("Helvetica", 8)
        c.drawRightString(W - 36, 24, f"Page {pi} of {total_pages}")
        c.drawString(36, 24, f"{institution} | Synthetic Public-Domain Test Statement (CC0)")

        y = H - 76
        if pi == 1:
            c.setStrokeColor(colors.HexColor("#D1D5DB"))
            c.setFillColor(colors.HexColor("#F9FAFB"))
            c.roundRect(36, y - 58, W - 72, 58, 4, stroke=1, fill=1)
            c.setFillColor(colors.HexColor("#111827"))
            c.setFont("Helvetica-Bold", 9.5)
            c.drawString(48, y - 18, "Business Current Account Summary (GBP)")
            c.setFont("Helvetica", 9)
            c.drawString(48, y - 35, f"Opening Balance: £{fmt_us(opening)}")
            c.drawString(260, y - 35, f"Closing Balance: £{fmt_us(closing)}")
            y -= 76

        c.setFillColor(colors.HexColor("#E5E7EB"))
        c.rect(36, y - 16, W - 72, 18, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#111827"))
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(42, y - 11, "Date")
        c.drawString(110, y - 11, "Payment Details")
        c.drawRightString(410, y - 11, "Paid Out")
        c.drawRightString(480, y - 11, "Paid In")
        c.drawRightString(W - 42, y - 11, "Balance")
        y -= 24

        # Brought forward trap row
        c.setFont("Helvetica-Oblique", 8.2)
        c.setFillColor(colors.HexColor("#374151"))
        c.drawString(110, y, "BALANCE BROUGHT FORWARD")
        c.drawRightString(W - 42, y, fmt_us(prev_bal))
        y -= 16

        for t in batch:
            c.setFillColor(colors.HexColor("#111827"))
            c.setFont("Helvetica", 8.3)
            c.drawString(42, y, date.fromisoformat(t["date"]).strftime("%d %b %Y"))
            c.drawString(110, y, t["line1"][:42])
            if t["amount"] < 0:
                c.drawRightString(410, y, fmt_us(-t["amount"]))
            else:
                c.drawRightString(480, y, fmt_us(t["amount"]))
            c.drawRightString(W - 42, y, fmt_us(t["balance"]))
            c.setFont("Helvetica", 7.3)
            c.setFillColor(colors.HexColor("#4B5563"))
            c.drawString(110, y - 9, t["line2"][:48])
            prev_bal = t["balance"]
            y -= 24

        c.setFont("Helvetica-Oblique", 8.2)
        c.setFillColor(colors.HexColor("#374151"))
        c.drawString(110, y, "BALANCE CARRIED FORWARD")
        c.drawRightString(W - 42, y, fmt_us(prev_bal))
        c.showPage()
    c.save()

    return {
        "kind": "statement",
        "file": pdf_path.name,
        "family": "uk_current_gbp",
        "institution": institution,
        "accountType": "checking",
        "currency": "GBP",
        "periodStart": start.isoformat(),
        "periodEnd": end.isoformat(),
        "opening": opening,
        "closing": closing,
        "balanceDirection": 1,
        "scanned": False,
        "pages": total_pages,
        "edgeCases": [
            "UK DD MMM YYYY dates & GBP currency",
            "unsigned Paid Out / Paid In columns",
            "BALANCE BROUGHT FORWARD / CARRIED FORWARD non-transaction trap rows",
        ],
        "transactions": [
            {"date": t["date"], "description": t["description"], "amount": t["amount"], "balance": t["balance"]}
            for t in txs
        ],
    }


def build_fr_releve_pdf(
    pdf_path: Path,
    rng: random.Random,
    institution: str,
    start: date,
    end: date,
    n_rows: int,
) -> dict:
    opening = rng.randint(320000, 1750000)
    dates = gen_dates(rng, start, end, n_rows)
    txs = []
    bal = opening
    for i, d in enumerate(dates):
        is_credit = (i % 7 == 2) or (rng.random() < 0.15)
        if is_credit:
            m, memo, lo, hi = rng.choice(FR_CREDITS)
            amt = rng.randint(lo, hi)
        else:
            m, memo, lo, hi = rng.choice(FR_DEBITS)
            amt = -rng.randint(lo, hi)
            if bal + amt < 25000:
                m, memo, lo, hi = rng.choice(FR_CREDITS)
                amt = rng.randint(lo, hi)
        bal += amt
        txs.append({
            "date": d.isoformat(),
            "description": f"{m} {memo}",
            "line1": m,
            "line2": memo,
            "amount": amt,
            "balance": bal,
        })
    closing = bal
    assert opening + sum(t["amount"] for t in txs) == closing

    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    W, H = A4
    pages = []
    cur = []
    used = 0
    limit = 470
    for t in txs:
        rh = 25
        if used + rh > limit and cur:
            pages.append(cur)
            cur = []
            used = 0
            limit = 650
        cur.append(t)
        used += rh
    if cur:
        pages.append(cur)

    total_pages = len(pages)
    for pi, batch in enumerate(pages, start=1):
        c.setFillColor(colors.HexColor("#1E3A5F"))
        c.rect(0, H - 54, W, 54, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(36, H - 33, institution)
        c.setFont("Helvetica", 8.5)
        c.drawRightString(W - 36, H - 26, "Releve de Compte Courant FR76 3000 4008 9100 0104 8291 044")
        c.drawRightString(W - 36, H - 40, f"Periode du {start.strftime('%d/%m/%Y')} au {end.strftime('%d/%m/%Y')}")
        c.setFillColor(colors.HexColor("#4B5563"))
        c.setFont("Helvetica", 8)
        c.drawRightString(W - 36, 24, f"Page {pi} / {total_pages}")
        c.drawString(36, 24, f"{institution} | Releve synthetique de test (CC0)")

        y = H - 76
        if pi == 1:
            c.setStrokeColor(colors.HexColor("#CBD5E1"))
            c.setFillColor(colors.HexColor("#F8FAFC"))
            c.roundRect(36, y - 58, W - 72, 58, 4, stroke=1, fill=1)
            c.setFillColor(colors.HexColor("#0F172A"))
            c.setFont("Helvetica-Bold", 9.5)
            c.drawString(48, y - 18, "Synthese du compte (EUR)")
            c.setFont("Helvetica", 9)
            c.drawString(48, y - 35, f"Solde precedent au {start.strftime('%d/%m/%Y')}: {fmt_fr(opening)} EUR")
            c.drawString(48, y - 49, f"Nouveau solde au {end.strftime('%d/%m/%Y')}: {fmt_fr(closing)} EUR")
            y -= 76

        c.setFillColor(colors.HexColor("#E2E8F0"))
        c.rect(36, y - 16, W - 72, 18, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(42, y - 11, "Date")
        c.drawString(104, y - 11, "Libelle de l'operation")
        c.drawRightString(455, y - 11, "Debit")
        c.drawRightString(W - 42, y - 11, "Credit")
        y -= 24

        for t in batch:
            c.setFillColor(colors.HexColor("#111827"))
            c.setFont("Helvetica", 8.4)
            c.drawString(42, y, date.fromisoformat(t["date"]).strftime("%d/%m/%Y"))
            c.drawString(104, y, t["line1"][:46])
            if t["amount"] < 0:
                c.drawRightString(455, y, fmt_fr(-t["amount"]))
            else:
                c.drawRightString(W - 42, y, fmt_fr(t["amount"]))
            c.setFont("Helvetica", 7.4)
            c.setFillColor(colors.HexColor("#4B5563"))
            c.drawString(104, y - 10, t["line2"][:52])
            y -= 25
        c.showPage()
    c.save()

    return {
        "kind": "statement",
        "file": pdf_path.name,
        "family": "fr_releve_eur",
        "institution": institution,
        "accountType": "checking",
        "currency": "EUR",
        "periodStart": start.isoformat(),
        "periodEnd": end.isoformat(),
        "opening": opening,
        "closing": closing,
        "balanceDirection": 1,
        "scanned": False,
        "pages": total_pages,
        "edgeCases": [
            "French space thousands separator + decimal comma (1 234,56)",
            "unsigned Debit / Credit columns",
            "DD/MM/YYYY European dates",
        ],
        "transactions": [
            {"date": t["date"], "description": t["description"], "amount": t["amount"]}
            for t in txs
        ],
    }


def rasterize_as_scan(src_pdf: Path, dst_pdf: Path, rng: random.Random) -> None:
    """Render vector PDF to 150-DPI slightly skewed JPEG-compressed image-only PDF (0 text layer)."""
    doc = fitz.open(src_pdf)
    out = fitz.open()
    for page in doc:
        pix = page.get_pixmap(dpi=150, alpha=False)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        angle = rng.choice([-0.55, -0.35, 0.35, 0.55])
        img = img.rotate(angle, resample=Image.BICUBIC, expand=False, fillcolor=(248, 247, 244))
        img = img.filter(ImageFilter.GaussianBlur(radius=0.3))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=78)
        jpg_bytes = buf.getvalue()
        p_out = out.new_page(width=page.rect.width, height=page.rect.height)
        p_out.insert_image(page.rect, stream=jpg_bytes)
    out.save(dst_pdf, deflate=True)
    out.close()
    doc.close()


def main():
    root = Path(__file__).resolve().parent
    pdf_dir = root / "corpus" / "pdfs"
    truth_dir = root / "corpus" / "pdfs" / "truth"
    csv_dir = root / "corpus" / "truth_csv"
    for d in [pdf_dir, truth_dir, csv_dir]:
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    rng = random.Random(20270101)
    specs = []
    idx = 1

    # 1. US Retail Checking (10 PDFs, mix signed & parens-neg)
    for i in range(10):
        m_start = date(2025, 1 + (i % 12), 1)
        m_end = (m_start + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        inst = "Alder Creek Bank" if i % 2 == 0 else "Meridian Coastal Bank"
        fname = f"B{idx:02d}-us-checking-{i+1:02d}.pdf"
        truth = build_us_checking_pdf(
            pdf_dir / fname, rng, inst, m_start, m_end,
            n_rows=rng.randint(52, 84), dual_col=False, parens_neg=(i >= 7)
        )
        specs.append(truth); idx += 1

    # 2. US Business Credit Card (8 PDFs)
    for i in range(8):
        m_start = date(2025, 3 + (i % 9), 5)
        m_end = m_start + timedelta(days=29)
        inst = "Granite Ridge Visa" if i % 2 == 0 else "Bayview Corporate Card"
        fname = f"B{idx:02d}-us-credit-card-{i+1:02d}.pdf"
        truth = build_us_credit_card_pdf(pdf_dir / fname, rng, inst, m_start, m_end, n_rows=rng.randint(44, 72))
        specs.append(truth); idx += 1

    # 3. US Dual-Column Debit/Credit Checking (6 PDFs)
    for i in range(6):
        m_start = date(2025, 2 + i, 1)
        m_end = (m_start + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        inst = "Redwood Valley Credit Union" if i % 2 == 0 else "Clearwater Trust"
        fname = f"B{idx:02d}-us-dualcol-{i+1:02d}.pdf"
        truth = build_us_checking_pdf(pdf_dir / fname, rng, inst, m_start, m_end, n_rows=rng.randint(50, 78), dual_col=True)
        specs.append(truth); idx += 1

    # 4. German / DACH Girokonto S/H (8 PDFs)
    for i in range(8):
        m_start = date(2025, 4 + (i % 8), 1)
        m_end = (m_start + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        inst = "Elbstrand Bank AG" if i % 2 == 0 else "Rheinblick Volksbank eG"
        fname = f"B{idx:02d}-de-giro-sh-{i+1:02d}.pdf"
        truth = build_de_giro_pdf(pdf_dir / fname, rng, inst, m_start, m_end, n_rows=rng.randint(38, 60))
        specs.append(truth); idx += 1

    # 5. UK Business Current Account GBP (6 PDFs)
    for i in range(6):
        m_start = date(2025, 5 + i, 1)
        m_end = (m_start + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        inst = "Cotswold Commercial Bank" if i % 2 == 0 else "Severn Street Bank"
        fname = f"B{idx:02d}-uk-current-gbp-{i+1:02d}.pdf"
        truth = build_uk_current_pdf(pdf_dir / fname, rng, inst, m_start, m_end, n_rows=rng.randint(42, 64))
        specs.append(truth); idx += 1

    # 6. French Releve de Compte EUR (4 PDFs)
    for i in range(4):
        m_start = date(2025, 8 + i, 1)
        m_end = (m_start + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        inst = "Banque des Cedres" if i % 2 == 0 else "Credit Maritime Atlantique"
        fname = f"B{idx:02d}-fr-releve-eur-{i+1:02d}.pdf"
        truth = build_fr_releve_pdf(pdf_dir / fname, rng, inst, m_start, m_end, n_rows=rng.randint(36, 52))
        specs.append(truth); idx += 1

    # 7. High-Density 5-Page Quarter-End Statements (4 PDFs, 115-135 rows each)
    for i in range(4):
        m_start = date(2025, 1 + i * 3, 1)
        m_end = m_start + timedelta(days=88)
        fname = f"B{idx:02d}-us-quarterly-5pg-{i+1:02d}.pdf"
        truth = build_us_checking_pdf(
            pdf_dir / fname, rng, "Cascadia Commercial Treasury",
            m_start, m_end, n_rows=rng.randint(118, 134), dual_col=(i % 2 == 1), high_density=True
        )
        specs.append(truth); idx += 1

    # 8. 150-DPI Scanned & Slightly Skewed Statements (4 PDFs: 2 US + 2 DE)
    for i in range(4):
        m_start = date(2026, 1 + i, 1)
        m_end = (m_start + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        tmp_vec = pdf_dir / f"_tmp_vec_{i}.pdf"
        if i < 2:
            fname = f"B{idx:02d}-scan-us-{i+1:02d}.pdf"
            truth = build_us_checking_pdf(tmp_vec, rng, "Alder Creek Bank", m_start, m_end, n_rows=rng.randint(32, 42))
        else:
            fname = f"B{idx:02d}-scan-de-{i-1:02d}.pdf"
            truth = build_de_giro_pdf(tmp_vec, rng, "Elbstrand Bank AG", m_start, m_end, n_rows=rng.randint(28, 36))
        rasterize_as_scan(tmp_vec, pdf_dir / fname, rng)
        tmp_vec.unlink()
        truth["file"] = fname
        truth["family"] = "scanned_150dpi"
        truth["scanned"] = True
        truth["edgeCases"].append("150-DPI raster scan, +/-0.5deg skew, JPEG noise, 0 text layer")
        specs.append(truth); idx += 1

    assert len(specs) == 50, f"Expected 50 PDFs, got {len(specs)}"

    # Write truth JSON & CSV + manifest
    total_tx = 0
    total_pages = 0
    family_counts = {}
    for s in specs:
        total_tx += len(s["transactions"])
        total_pages += s["pages"]
        family_counts[s["family"]] = family_counts.get(s["family"], 0) + 1
        with open(truth_dir / f"{s['file']}.json", "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
        with open(csv_dir / f"{Path(s['file']).stem}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date", "description", "amount_cents", "amount_decimal", "balance_cents"])
            for t in s["transactions"]:
                w.writerow([t["date"], t["description"], t["amount"], f"{t['amount']/100:.2f}", t.get("balance", "")])

    manifest = {
        "benchmark": "Open Bank Statement PDF Accuracy Benchmark (2027)",
        "license": "CC0-1.0 (100% synthetic original test data, zero PII)",
        "seed": 20270101,
        "total_pdfs": len(specs),
        "total_pages": total_pages,
        "total_transactions": total_tx,
        "families": family_counts,
        "files": [
            {
                "file": s["file"],
                "family": s["family"],
                "currency": s["currency"],
                "pages": s["pages"],
                "scanned": s["scanned"],
                "transactions": len(s["transactions"]),
                "opening": s["opening"],
                "closing": s["closing"],
                "balanceDirection": s["balanceDirection"],
            }
            for s in specs
        ],
    }
    with open(root / "corpus" / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"GENERATED {len(specs)} PDFs | {total_pages} pages | {total_tx} ground-truth transactions")
    for fam, cnt in sorted(family_counts.items()):
        print(f"  {fam:20s}: {cnt} PDFs")


if __name__ == "__main__":
    main()
