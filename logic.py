"""
logic.py - Logika bisnis Stuffin (tanpa kode UI).

Isi:
  * Pemformatan Rupiah & tanggal berbahasa Indonesia.
  * Validasi input (tambah transaksi, edit transaksi, alasan hapus, dompet, target).
  * Algoritma Safe-to-Spend (batas aman belanja harian).
  * Ringkasan pemasukan vs pengeluaran bulan berjalan.
"""

import calendar
import re
from datetime import date, datetime, timedelta

from database import SETTING_TARGET_DATE, TYPE_EXPENSE, TYPE_INCOME

MAX_AMOUNT = 999_999_999_999
MAX_NOTE_LENGTH = 100
MIN_REASON_LENGTH = 3
MAX_REASON_LENGTH = 120
MIN_WALLET_NAME = 2
MAX_WALLET_NAME = 30

STATUS_GREEN = "green"
STATUS_YELLOW = "yellow"
STATUS_RED = "red"

MONTHS_SHORT = [
    "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
]
MONTHS_FULL = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
DAYS_FULL = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
DAYS_SHORT = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]


# ----------------------------------------------------------------------
# Format
# ----------------------------------------------------------------------
def format_rupiah(amount) -> str:
    """25000 -> 'Rp 25.000'; -5000 -> '-Rp 5.000'."""
    value = int(round(amount or 0))
    sign = "-" if value < 0 else ""
    digits = f"{abs(value):,}".replace(",", ".")
    return f"{sign}Rp {digits}"


def parse_amount(text):
    """Ubah teks input ('25.000', 'Rp 25000') menjadi int. None bila kosong."""
    if text is None:
        return None
    digits = re.sub(r"[^\d]", "", str(text))
    if not digits:
        return None
    return int(digits)


def format_date_id(day: date, with_weekday: bool = False) -> str:
    text = f"{day.day} {MONTHS_SHORT[day.month - 1]} {day.year}"
    if with_weekday:
        return f"{DAYS_FULL[day.weekday()]}, {text}"
    return text


def format_datetime_id(iso_str: str) -> str:
    """'2026-12-14T19:03:22' -> '14 Des 2026, 19:03'."""
    if not iso_str:
        return "-"
    try:
        dt = datetime.fromisoformat(str(iso_str))
        return f"{format_date_id(dt.date())}, {dt.strftime('%H:%M')}"
    except ValueError:
        return str(iso_str)


def month_label(day: date) -> str:
    return f"{MONTHS_FULL[day.month - 1]} {day.year}"


def parse_iso_date(text):
    """'2026-11-30' -> date, atau None bila tidak valid."""
    try:
        return date.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None


def date_group_label(day_iso: str, today: date) -> str:
    day = parse_iso_date(day_iso)
    if day is None:
        return day_iso
    if day == today:
        return "Hari ini"
    if day == today - timedelta(days=1):
        return "Kemarin"
    return f"{DAYS_SHORT[day.weekday()]}, {format_date_id(day)}"


def group_transactions_by_date(transactions: list, today: date) -> list:
    """Kelompokkan transaksi (sudah urut terbaru) menjadi [(label, [tx, ...])]."""
    groups = []
    index = {}
    for tx in transactions:
        key = tx["tx_date"]
        if key not in index:
            index[key] = len(groups)
            groups.append((date_group_label(key, today), []))
        groups[index[key]][1].append(tx)
    return groups


# ----------------------------------------------------------------------
# Tanggal target
# ----------------------------------------------------------------------
def end_of_month(day: date) -> date:
    return date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])


def resolve_target_date(stored_iso, today: date) -> date:
    """
    Tanggal target efektif. Jika belum diset, tidak valid, atau sudah lewat,
    otomatis memakai akhir bulan berjalan.
    """
    target = parse_iso_date(stored_iso)
    if target is None or target < today:
        return end_of_month(today)
    return target


def validate_target_date(target: date, today: date):
    if target is None:
        return False, "Tanggal target belum dipilih."
    if target < today:
        return False, "Tanggal target tidak boleh sebelum hari ini."
    return True, ""


# ----------------------------------------------------------------------
# Safe-to-Spend
# ----------------------------------------------------------------------
def total_balance(wallets: list) -> int:
    return sum(int(w["balance"]) for w in wallets)


def compute_safe_to_spend(
    total_saldo: int, spent_today: int, today: date, target_date: date
) -> dict:
    """
    Rumus:
        Total Saldo Dompet / Sisa Hari Hingga Target
    Jika sisa hari <= 0, dianggap 1 hari.

    Status warna dibandingkan terhadap batas acuan awal hari ini
    ((total_saldo + spent_today) // days_left):
        merah   : hasil <= 0 atau kurang dari 40% rata-rata jatah harian
        kuning  : 40% s.d. kurang dari 70% rata-rata jatah harian
        hijau   : 70% ke atas
    """
    days_left = (target_date - today).days
    if days_left <= 0:
        days_left = 1

    available = int(total_saldo)
    raw_daily = available // days_left
    daily_limit = max(raw_daily, 0)

    baseline = (int(total_saldo) + int(spent_today)) // days_left
    if raw_daily <= 0 or baseline <= 0:
        status = STATUS_RED
    else:
        ratio = raw_daily / baseline
        if ratio >= 0.7:
            status = STATUS_GREEN
        elif ratio >= 0.4:
            status = STATUS_YELLOW
        else:
            status = STATUS_RED

    if status == STATUS_GREEN:
        label, message = "Aman", "Pengeluaranmu masih terkendali. Lanjutkan!"
    elif status == STATUS_YELLOW:
        label, message = "Hati-hati", "Jatah harian mulai menipis. Kurangi jajan dulu."
    elif raw_daily <= 0:
        label, message = "Melebihi batas", "Batas hari ini sudah habis. Tahan belanja dulu."
    else:
        label, message = "Mepet", "Jatah harian sangat tipis sampai tanggal target."

    return {
        "daily_limit": daily_limit,
        "raw_daily": raw_daily,
        "days_left": days_left,
        "available": available,
        "status": status,
        "status_label": label,
        "message": message,
    }


# ----------------------------------------------------------------------
# Ringkasan bulan berjalan & dashboard
# ----------------------------------------------------------------------
def get_month_summary(db, today: date) -> dict:
    start = date(today.year, today.month, 1)
    end = end_of_month(today)
    sums = db.sum_by_type_between(start.isoformat(), end.isoformat())
    income = sums[TYPE_INCOME]
    expense = sums[TYPE_EXPENSE]
    return {
        "label": month_label(today),
        "income": income,
        "expense": expense,
        "net": income - expense,
    }


def build_dashboard(db, today: date) -> dict:
    wallets = db.list_wallets()
    total = total_balance(wallets)
    spent_today = db.sum_expense_on(today.isoformat())
    target = resolve_target_date(db.get_setting(SETTING_TARGET_DATE), today)
    safe = compute_safe_to_spend(total, spent_today, today, target)
    return {
        "wallets": wallets,
        "total_balance": total,
        "spent_today": spent_today,
        "target_date": target,
        "safe": safe,
        "month": get_month_summary(db, today),
        "recent": db.list_transactions(limit=5),
    }


# ----------------------------------------------------------------------
# Validasi input
# ----------------------------------------------------------------------
def validate_transaction(
    wallets: list,
    categories: list,
    wallet_id,
    category_id,
    tx_type: str,
    amount_text,
    note,
):
    """
    Validasi tambah transaksi baru.
    Kembalikan (ok, pesan_error, data_bersih).
    """
    if tx_type not in (TYPE_INCOME, TYPE_EXPENSE):
        return False, "Pilih jenis transaksi.", None

    wallet = next((w for w in wallets if w["id"] == wallet_id), None)
    if wallet is None:
        return False, "Pilih dompet terlebih dahulu.", None

    category = next((c for c in categories if c["id"] == category_id), None)
    if category is None:
        return False, "Pilih kategori terlebih dahulu.", None

    amount = parse_amount(amount_text)
    if amount is None or amount <= 0:
        return False, "Nominal harus berupa angka lebih dari 0.", None
    if amount > MAX_AMOUNT:
        return False, "Nominal terlalu besar.", None

    if tx_type == TYPE_EXPENSE and amount > int(wallet["balance"]):
        return (
            False,
            f"Saldo {wallet['name']} tidak cukup (tersisa "
            f"{format_rupiah(wallet['balance'])}).",
            None,
        )

    clean_note = (note or "").strip()
    if len(clean_note) > MAX_NOTE_LENGTH:
        return False, f"Catatan maksimal {MAX_NOTE_LENGTH} karakter.", None

    return True, "", {
        "wallet_id": wallet_id,
        "category_id": category_id,
        "tx_type": tx_type,
        "amount": amount,
        "note": clean_note,
    }


def validate_edit_transaction(
    wallets: list,
    categories: list,
    old_tx: dict,
    wallet_id,
    category_id,
    tx_type: str,
    amount_text,
    note,
):
    """
    Validasi edit transaksi dengan memperhitungkan pembatalan efek transaksi lama
    pada dompet lama sebelum mengecek kecukupan saldo dompet tujuan.
    """
    if tx_type not in (TYPE_INCOME, TYPE_EXPENSE):
        return False, "Pilih jenis transaksi.", None

    target_wallet = next((w for w in wallets if w["id"] == wallet_id), None)
    if target_wallet is None:
        return False, "Pilih dompet terlebih dahulu.", None

    category = next((c for c in categories if c["id"] == category_id), None)
    if category is None:
        return False, "Pilih kategori terlebih dahulu.", None

    amount = parse_amount(amount_text)
    if amount is None or amount <= 0:
        return False, "Nominal harus berupa angka lebih dari 0.", None
    if amount > MAX_AMOUNT:
        return False, "Nominal terlalu besar.", None

    # Hitung saldo virtual dompet tujuan jika efek transaksi lama dibatalkan
    revert_old = (
        -int(old_tx["amount"])
        if old_tx["type"] == TYPE_INCOME
        else int(old_tx["amount"])
    )
    available_balance = int(target_wallet["balance"])
    if int(old_tx["wallet_id"]) == int(wallet_id):
        available_balance += revert_old

    if tx_type == TYPE_EXPENSE and amount > available_balance:
        return (
            False,
            f"Saldo {target_wallet['name']} tidak cukup setelah penyesuaian "
            f"(tersedia {format_rupiah(max(available_balance, 0))}).",
            None,
        )

    clean_note = (note or "").strip()
    if len(clean_note) > MAX_NOTE_LENGTH:
        return False, f"Catatan maksimal {MAX_NOTE_LENGTH} karakter.", None

    return True, "", {
        "tx_id": old_tx["id"],
        "wallet_id": wallet_id,
        "category_id": category_id,
        "tx_type": tx_type,
        "amount": amount,
        "note": clean_note,
    }


def validate_delete_reason(reason: str):
    """Validasi alasan penghapusan transaksi (wajib diisi)."""
    clean = " ".join((reason or "").split())
    if len(clean) < MIN_REASON_LENGTH:
        return False, f"Alasan penghapusan minimal {MIN_REASON_LENGTH} karakter.", ""
    if len(clean) > MAX_REASON_LENGTH:
        return False, f"Alasan penghapusan maksimal {MAX_REASON_LENGTH} karakter.", ""
    return True, "", clean


def validate_wallet(name, balance_text, existing_wallets: list):
    """Kembalikan (ok, pesan_error, data_bersih)."""
    clean_name = " ".join((name or "").split())
    if len(clean_name) < MIN_WALLET_NAME:
        return False, f"Nama dompet minimal {MIN_WALLET_NAME} karakter.", None
    if len(clean_name) > MAX_WALLET_NAME:
        return False, f"Nama dompet maksimal {MAX_WALLET_NAME} karakter.", None

    taken = {w["name"].casefold() for w in existing_wallets}
    if clean_name.casefold() in taken:
        return False, "Nama dompet sudah dipakai.", None

    if balance_text is None or str(balance_text).strip() == "":
        balance = 0
    else:
        balance = parse_amount(balance_text)
        if balance is None:
            return False, "Saldo awal harus berupa angka.", None
    if balance > MAX_AMOUNT:
        return False, "Saldo awal terlalu besar.", None

    return True, "", {"name": clean_name, "initial_balance": balance}