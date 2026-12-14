"""
database.py - Lapisan penyimpanan SQLite untuk aplikasi Stuffin.

Tanggung jawab:
  * Menentukan lokasi file database yang persisten (Android & Desktop).
  * Membuat schema, migrasi kolom audit log otomatis, serta mengisi data awal (seed).
  * Operasi CRUD dompet dan transaksi (atomik, saldo dompet selalu konsisten).

Semua nominal uang disimpan sebagai INTEGER (Rupiah utuh) agar bebas dari
kesalahan pembulatan bilangan desimal.
"""

import calendar
import os
import sqlite3
import threading
from datetime import date, datetime

DB_FILENAME = "stuffin.db"

TYPE_INCOME = "income"
TYPE_EXPENSE = "expense"

DEFAULT_WALLET_NAME = "Dompet Tunai"

DEFAULT_CATEGORIES = [
    (TYPE_INCOME, "Uang Saku"),
    (TYPE_INCOME, "Bonus/Kerja"),
    (TYPE_EXPENSE, "Makan & Minum"),
    (TYPE_EXPENSE, "Transportasi"),
    (TYPE_EXPENSE, "Kebutuhan Kuliah"),
    (TYPE_EXPENSE, "Hiburan"),
]

SETTING_TARGET_DATE = "target_date"
SETTING_SEEDED = "seeded"


def get_data_dir() -> str:
    """
    Folder penyimpanan permanen.

    * Android (Flet): environment variable FLET_APP_STORAGE_DATA menunjuk ke
      folder data aplikasi yang tidak terhapus saat aplikasi ditutup.
    * Desktop: fallback ke folder ./data di sebelah file ini.
    """
    storage_dir = os.environ.get("FLET_APP_STORAGE_DATA")
    if storage_dir:
        base_dir = storage_dir
    else:
        base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(base_dir, exist_ok=True)
    return base_dir


def get_db_path() -> str:
    return os.path.join(get_data_dir(), DB_FILENAME)


def _end_of_month(day: date) -> date:
    last_day = calendar.monthrange(day.year, day.month)[1]
    return date(day.year, day.month, last_day)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Database:
    """Pembungkus koneksi SQLite yang aman dipakai dari thread Flet."""

    def __init__(self, path: str = None):
        self.path = path or get_db_path()
        # RLock: satu koneksi dipakai bersama oleh banyak thread event Flet.
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    # ------------------------------------------------------------------
    # Helper internal
    # ------------------------------------------------------------------
    def _fetch_all(self, sql: str, params: tuple = ()) -> list:
        with self._lock:
            cursor = self.conn.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def _fetch_one(self, sql: str, params: tuple = ()):
        with self._lock:
            row = self.conn.execute(sql, params).fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    # Inisialisasi schema, migrasi otomatis & seed
    # ------------------------------------------------------------------
    def initialize(self) -> None:
        with self._lock:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS wallets (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    name       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
                    balance    INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT    NOT NULL
                );

                CREATE TABLE IF NOT EXISTS categories (
                    id   INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
                    UNIQUE (name, type)
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    wallet_id     INTEGER NOT NULL REFERENCES wallets(id),
                    category_id   INTEGER NOT NULL REFERENCES categories(id),
                    type          TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
                    amount        INTEGER NOT NULL CHECK (amount > 0),
                    note          TEXT    NOT NULL DEFAULT '',
                    tx_date       TEXT    NOT NULL,
                    created_at    TEXT    NOT NULL,
                    updated_at    TEXT,
                    is_deleted    INTEGER NOT NULL DEFAULT 0,
                    delete_reason TEXT,
                    deleted_at    TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions (tx_date);
                CREATE INDEX IF NOT EXISTS idx_tx_wallet ON transactions (wallet_id);

                CREATE TABLE IF NOT EXISTS settings (
                    key   TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            self._migrate_transactions_table()
            self.conn.commit()
        self._seed_if_empty()

    def _migrate_transactions_table(self) -> None:
        """Tambahkan kolom edit & soft-delete bila database berasal dari versi lama."""
        cols = {
            row["name"]
            for row in self.conn.execute("PRAGMA table_info(transactions)").fetchall()
        }
        migrations = [
            ("updated_at", "TEXT"),
            ("is_deleted", "INTEGER NOT NULL DEFAULT 0"),
            ("delete_reason", "TEXT"),
            ("deleted_at", "TEXT"),
        ]
        for col_name, col_def in migrations:
            if col_name not in cols:
                self.conn.execute(
                    f"ALTER TABLE transactions ADD COLUMN {col_name} {col_def}"
                )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_tx_deleted ON transactions (is_deleted)"
        )

    def _seed_if_empty(self) -> None:
        """Isi data awal satu kali saja, saat database benar-benar baru."""
        if self.get_setting(SETTING_SEEDED) == "1":
            return

        with self._lock, self.conn:
            wallet_count = self.conn.execute(
                "SELECT COUNT(*) FROM wallets"
            ).fetchone()[0]
            if wallet_count == 0:
                self.conn.execute(
                    "INSERT INTO wallets (name, balance, created_at) VALUES (?, ?, ?)",
                    (DEFAULT_WALLET_NAME, 0, _now_iso()),
                )

            for tx_type, name in DEFAULT_CATEGORIES:
                self.conn.execute(
                    "INSERT OR IGNORE INTO categories (name, type) VALUES (?, ?)",
                    (name, tx_type),
                )

            target = _end_of_month(date.today()).isoformat()
            self.conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (SETTING_TARGET_DATE, target),
            )
            self.conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (SETTING_SEEDED, "1"),
            )

    # ------------------------------------------------------------------
    # Pengaturan
    # ------------------------------------------------------------------
    def get_setting(self, key: str, default=None):
        row = self._fetch_one("SELECT value FROM settings WHERE key = ?", (key,))
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._lock, self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (key, str(value)),
            )

    # ------------------------------------------------------------------
    # Dompet
    # ------------------------------------------------------------------
    def list_wallets(self) -> list:
        return self._fetch_all(
            "SELECT id, name, balance, created_at FROM wallets ORDER BY id ASC"
        )

    def get_wallet(self, wallet_id: int):
        return self._fetch_one(
            "SELECT id, name, balance, created_at FROM wallets WHERE id = ?",
            (wallet_id,),
        )

    def add_wallet(self, name: str, initial_balance: int = 0) -> int:
        """Tambah dompet baru. Melempar ValueError bila nama sudah dipakai."""
        try:
            with self._lock, self.conn:
                cursor = self.conn.execute(
                    "INSERT INTO wallets (name, balance, created_at) VALUES (?, ?, ?)",
                    (name, int(initial_balance), _now_iso()),
                )
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError("Nama dompet sudah dipakai.")

    # ------------------------------------------------------------------
    # Kategori
    # ------------------------------------------------------------------
    def list_categories(self, tx_type: str = None) -> list:
        if tx_type:
            return self._fetch_all(
                "SELECT id, name, type FROM categories WHERE type = ? ORDER BY id ASC",
                (tx_type,),
            )
        return self._fetch_all("SELECT id, name, type FROM categories ORDER BY id ASC")

    # ------------------------------------------------------------------
    # Transaksi (Tambah, Edit Atomik, Soft-Delete dengan Alasan)
    # ------------------------------------------------------------------
    def add_transaction(
        self,
        wallet_id: int,
        category_id: int,
        tx_type: str,
        amount: int,
        note: str = "",
        tx_date: str = None,
    ) -> int:
        """
        Catat transaksi dan ubah saldo dompet dalam SATU transaksi SQLite.
        Jika salah satu langkah gagal, keduanya dibatalkan (rollback).
        """
        if tx_type not in (TYPE_INCOME, TYPE_EXPENSE):
            raise ValueError("Tipe transaksi tidak valid.")
        if int(amount) <= 0:
            raise ValueError("Nominal harus lebih dari nol.")

        tx_date = tx_date or date.today().isoformat()
        delta = int(amount) if tx_type == TYPE_INCOME else -int(amount)

        with self._lock, self.conn:
            wallet = self.conn.execute(
                "SELECT id FROM wallets WHERE id = ?", (wallet_id,)
            ).fetchone()
            if wallet is None:
                raise ValueError("Dompet tidak ditemukan.")

            self.conn.execute(
                "UPDATE wallets SET balance = balance + ? WHERE id = ?",
                (delta, wallet_id),
            )
            cursor = self.conn.execute(
                """
                INSERT INTO transactions
                    (wallet_id, category_id, type, amount, note, tx_date, created_at, is_deleted)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    wallet_id,
                    category_id,
                    tx_type,
                    int(amount),
                    note or "",
                    tx_date,
                    _now_iso(),
                ),
            )
            return cursor.lastrowid

    def update_transaction(
        self,
        tx_id: int,
        wallet_id: int,
        category_id: int,
        tx_type: str,
        amount: int,
        note: str = "",
    ) -> bool:
        """
        Edit transaksi secara atomik 2-tahap:
          1. Batalkan efek transaksi lama pada dompet lama.
          2. Validasi saldo dompet tujuan lalu terapkan transaksi baru.
        """
        if tx_type not in (TYPE_INCOME, TYPE_EXPENSE):
            raise ValueError("Tipe transaksi tidak valid.")
        new_amount = int(amount)
        if new_amount <= 0:
            raise ValueError("Nominal harus lebih dari nol.")

        with self._lock, self.conn:
            old = self.conn.execute(
                "SELECT id, wallet_id, type, amount, is_deleted "
                "FROM transactions WHERE id = ?",
                (tx_id,),
            ).fetchone()
            if old is None or int(old["is_deleted"]) != 0:
                raise ValueError("Transaksi aktif tidak ditemukan.")

            target_wallet = self.conn.execute(
                "SELECT id, name, balance FROM wallets WHERE id = ?",
                (wallet_id,),
            ).fetchone()
            if target_wallet is None:
                raise ValueError("Dompet tujuan tidak ditemukan.")

            # Hitung saldo dompet tujuan setelah efek transaksi lama dibatalkan
            revert_old = (
                -int(old["amount"])
                if old["type"] == TYPE_INCOME
                else int(old["amount"])
            )
            available_in_target = int(target_wallet["balance"])
            if int(old["wallet_id"]) == int(wallet_id):
                available_in_target += revert_old

            if tx_type == TYPE_EXPENSE and new_amount > available_in_target:
                raise ValueError(
                    f"Saldo {target_wallet['name']} tidak mencukupi untuk nominal baru."
                )

            # Tahap 1: Revert saldo dompet lama
            self.conn.execute(
                "UPDATE wallets SET balance = balance + ? WHERE id = ?",
                (revert_old, old["wallet_id"]),
            )

            # Tahap 2: Terapkan saldo dompet baru
            apply_new = new_amount if tx_type == TYPE_INCOME else -new_amount
            self.conn.execute(
                "UPDATE wallets SET balance = balance + ? WHERE id = ?",
                (apply_new, wallet_id),
            )

            # Tahap 3: Update baris transaksi
            self.conn.execute(
                """
                UPDATE transactions
                SET wallet_id   = ?,
                    category_id = ?,
                    type        = ?,
                    amount      = ?,
                    note        = ?,
                    updated_at  = ?
                WHERE id = ?
                """,
                (
                    wallet_id,
                    category_id,
                    tx_type,
                    new_amount,
                    note or "",
                    _now_iso(),
                    tx_id,
                ),
            )
            return True

    def delete_transaction(self, tx_id: int, reason: str = "") -> bool:
        """
        Soft-delete transaksi dengan alasan wajib (audit log) dan kembalikan
        (revert) saldo dompet seperti sebelum transaksi terjadi. Atomik.
        """
        clean_reason = " ".join((reason or "").split())
        if not clean_reason:
            raise ValueError("Alasan penghapusan wajib diisi.")

        with self._lock, self.conn:
            row = self.conn.execute(
                "SELECT wallet_id, type, amount, is_deleted "
                "FROM transactions WHERE id = ?",
                (tx_id,),
            ).fetchone()
            if row is None or int(row["is_deleted"]) != 0:
                return False

            # Income dibatalkan -> saldo berkurang; expense dibatalkan -> saldo kembali.
            revert = -row["amount"] if row["type"] == TYPE_INCOME else row["amount"]
            self.conn.execute(
                "UPDATE wallets SET balance = balance + ? WHERE id = ?",
                (revert, row["wallet_id"]),
            )
            self.conn.execute(
                """
                UPDATE transactions
                SET is_deleted    = 1,
                    delete_reason = ?,
                    deleted_at    = ?
                WHERE id = ?
                """,
                (clean_reason, _now_iso(), tx_id),
            )
            return True

    def list_transactions(self, limit: int = None) -> list:
        """Daftar transaksi aktif (is_deleted = 0)."""
        sql = """
            SELECT t.id, t.wallet_id, t.category_id, t.type, t.amount, t.note,
                   t.tx_date, t.created_at, t.updated_at,
                   w.name AS wallet_name, c.name AS category_name
            FROM transactions t
            JOIN wallets    w ON w.id = t.wallet_id
            JOIN categories c ON c.id = t.category_id
            WHERE t.is_deleted = 0
            ORDER BY t.tx_date DESC, t.id DESC
        """
        params: tuple = ()
        if limit:
            sql += " LIMIT ?"
            params = (int(limit),)
        return self._fetch_all(sql, params)

    def list_deleted_transactions(self, limit: int = None) -> list:
        """Daftar riwayat transaksi yang dihapus (audit log, is_deleted = 1)."""
        sql = """
            SELECT t.id, t.wallet_id, t.category_id, t.type, t.amount, t.note,
                   t.tx_date, t.created_at, t.updated_at,
                   t.delete_reason, t.deleted_at,
                   w.name AS wallet_name, c.name AS category_name
            FROM transactions t
            JOIN wallets    w ON w.id = t.wallet_id
            JOIN categories c ON c.id = t.category_id
            WHERE t.is_deleted = 1
            ORDER BY t.deleted_at DESC, t.id DESC
        """
        params: tuple = ()
        if limit:
            sql += " LIMIT ?"
            params = (int(limit),)
        return self._fetch_all(sql, params)

    # ------------------------------------------------------------------
    # Agregasi (hanya menghitung transaksi aktif is_deleted = 0)
    # ------------------------------------------------------------------
    def sum_expense_on(self, day_iso: str) -> int:
        row = self._fetch_one(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM transactions "
            "WHERE type = 'expense' AND tx_date = ? AND is_deleted = 0",
            (day_iso,),
        )
        return int(row["total"]) if row else 0

    def sum_by_type_between(self, start_iso: str, end_iso: str) -> dict:
        """Total pemasukan & pengeluaran aktif pada rentang tanggal (inklusif)."""
        rows = self._fetch_all(
            "SELECT type, COALESCE(SUM(amount), 0) AS total FROM transactions "
            "WHERE tx_date BETWEEN ? AND ? AND is_deleted = 0 GROUP BY type",
            (start_iso, end_iso),
        )
        result = {TYPE_INCOME: 0, TYPE_EXPENSE: 0}
        for row in rows:
            result[row["type"]] = int(row["total"])
        return result

    def close(self) -> None:
        with self._lock:
            self.conn.close()