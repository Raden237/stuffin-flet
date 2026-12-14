"""
components.py - Komponen UI reusable Stuffin (Dark Mode fintech, Material 3).

Semua fungsi mengembalikan kontrol Flet (bukan subclass UserControl, yang
sudah deprecated). Tidak ada akses database di sini; aksi dikirim lewat callback.
"""

from datetime import date, datetime

import flet as ft

import logic
from database import TYPE_EXPENSE, TYPE_INCOME

# ----------------------------------------------------------------------
# Palet warna
# ----------------------------------------------------------------------
BG = "#0E1118"
SURFACE = "#171B25"
SURFACE_2 = "#202636"
BORDER = "#2A3142"
TEXT = "#F1F4FA"
TEXT_MUTED = "#98A2B8"
ACCENT = "#5B8CFF"
GREEN = "#2DD4A0"
YELLOW = "#F5C451"
RED = "#FF6B6B"

STATUS_COLORS = {
    logic.STATUS_GREEN: GREEN,
    logic.STATUS_YELLOW: YELLOW,
    logic.STATUS_RED: RED,
}

DELETE_REASON_PRESETS = [
    "Salah input nominal",
    "Salah pilih dompet/kategori",
    "Transaksi dibatalkan / refund",
    "Duplikat pencatatan",
]


# ----------------------------------------------------------------------
# Helper umum
# ----------------------------------------------------------------------
def tint(color: str, opacity: float = 0.14) -> str:
    return ft.Colors.with_opacity(opacity, color)


def _border(color: str = BORDER, width: int = 1) -> ft.Border:
    side = ft.BorderSide(width=width, color=color)
    return ft.Border(top=side, right=side, bottom=side, left=side)


def _pad(left=0, top=0, right=0, bottom=0) -> ft.Padding:
    return ft.Padding(left=left, top=top, right=right, bottom=bottom)


def _text(value, size=14, color=TEXT, weight=None, **kwargs) -> ft.Text:
    return ft.Text(value, size=size, color=color, weight=weight, **kwargs)


def open_overlay(page: ft.Page, control) -> None:
    """Tampilkan dialog / bottom sheet / snackbar / date picker (lintas versi Flet)."""
    if hasattr(page, "show_dialog"):
        page.show_dialog(control)
    else:
        page.open(control)


def close_overlay(page: ft.Page, control) -> None:
    if hasattr(page, "pop_dialog"):
        page.pop_dialog()
    else:
        page.close(control)


def show_snack(page: ft.Page, message: str, is_error: bool = False) -> None:
    snack = ft.SnackBar(
        content=_text(message, color=TEXT),
        bgcolor="#3A1F28" if is_error else SURFACE_2,
        duration=2500,
    )
    open_overlay(page, snack)


def _dropdown_option(key: str, text: str):
    option_cls = getattr(ft, "DropdownOption", None)
    if option_cls is None:
        option_cls = ft.dropdown.Option
    return option_cls(key=key, text=text)


def _make_dropdown(label: str, items: list, value) -> ft.Dropdown:
    return ft.Dropdown(
        label=label,
        value=value,
        options=[_dropdown_option(key, text) for key, text in items],
        filled=True,
        bgcolor=SURFACE_2,
        border_radius=12,
        border_color=BORDER,
        expand=True,
    )


def _make_bottom_sheet(content: ft.Control) -> ft.BottomSheet:
    """Buat BottomSheet yang bisa di-scroll saat keyboard muncul (lintas versi)."""
    for extra in ({"scrollable": True}, {"is_scroll_controlled": True}, {}):
        try:
            return ft.BottomSheet(content=content, bgcolor=SURFACE, **extra)
        except TypeError:
            continue
    return ft.BottomSheet(content=content)


def _sheet_body(title: str, controls: list) -> ft.Container:
    return ft.Container(
        padding=_pad(left=20, top=14, right=20, bottom=28),
        content=ft.Column(
            [_text(title, size=20, weight=ft.FontWeight.BOLD), *controls],
            tight=True,
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )


def _text_field(label: str, **kwargs) -> ft.TextField:
    return ft.TextField(
        label=label,
        filled=True,
        bgcolor=SURFACE_2,
        border_radius=12,
        border_color=BORDER,
        focused_border_color=ACCENT,
        color=TEXT,
        **kwargs,
    )


def _wallet_icon(name: str):
    lowered = name.lower()
    if "tunai" in lowered or "cash" in lowered:
        return ft.Icons.PAYMENTS
    if "bank" in lowered or "rekening" in lowered or "atm" in lowered:
        return ft.Icons.ACCOUNT_BALANCE
    if any(key in lowered for key in ("dana", "ovo", "gopay", "shopee", "wallet")):
        return ft.Icons.ACCOUNT_BALANCE_WALLET
    return ft.Icons.WALLET


_CATEGORY_ICONS = {
    "Uang Saku": ft.Icons.SAVINGS,
    "Bonus/Kerja": ft.Icons.WORK,
    "Makan & Minum": ft.Icons.RESTAURANT,
    "Transportasi": ft.Icons.DIRECTIONS_BUS,
    "Kebutuhan Kuliah": ft.Icons.SCHOOL,
    "Hiburan": ft.Icons.SPORTS_ESPORTS,
}


def _category_icon(name: str):
    return _CATEGORY_ICONS.get(name, ft.Icons.CATEGORY)


# ----------------------------------------------------------------------
# Kartu Utama Safe-to-Spend
# ----------------------------------------------------------------------
def safe_to_spend_card(dashboard: dict, on_edit_target) -> ft.Container:
    safe = dashboard["safe"]
    color = STATUS_COLORS[safe["status"]]
    target = dashboard["target_date"]

    status_chip = ft.Container(
        padding=_pad(left=10, top=4, right=10, bottom=4),
        border_radius=20,
        bgcolor=tint(color, 0.18),
        content=ft.Row(
            [
                ft.Container(width=8, height=8, border_radius=4, bgcolor=color),
                _text(safe["status_label"], size=12, color=color, weight=ft.FontWeight.W_600),
            ],
            spacing=6,
            tight=True,
        ),
    )

    header = ft.Row(
        [
            _text("Aman dibelanjakan hari ini", size=13, color=TEXT_MUTED, expand=True),
            status_chip,
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    amount = _text(
        logic.format_rupiah(safe["daily_limit"]),
        size=36,
        color=color,
        weight=ft.FontWeight.BOLD,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
    )

    target_row = ft.Row(
        [
            ft.Icon(ft.Icons.EVENT, size=16, color=TEXT_MUTED),
            _text(
                f"{safe['days_left']} hari hingga {logic.format_date_id(target)}",
                size=12,
                color=TEXT_MUTED,
                expand=True,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            ft.IconButton(
                icon=ft.Icons.SETTINGS,
                icon_size=18,
                icon_color=TEXT_MUTED,
                tooltip="Ubah tanggal target",
                on_click=lambda e: on_edit_target(),
            ),
        ],
        spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    def stat(label: str, value: str) -> ft.Column:
        return ft.Column(
            [
                _text(label, size=11, color=TEXT_MUTED),
                _text(
                    value,
                    size=15,
                    weight=ft.FontWeight.W_600,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=2,
            expand=True,
        )

    stats = ft.Container(
        padding=12,
        border_radius=14,
        bgcolor=SURFACE_2,
        content=ft.Row(
            [
                stat("Total saldo", logic.format_rupiah(dashboard["total_balance"])),
                stat("Terpakai hari ini", logic.format_rupiah(dashboard["spent_today"])),
            ],
            spacing=12,
        ),
    )

    return ft.Container(
        padding=18,
        border_radius=24,
        bgcolor=SURFACE,
        border=_border(tint(color, 0.45), 1),
        content=ft.Column(
            [
                header,
                amount,
                target_row,
                stats,
                _text(safe["message"], size=12, color=TEXT_MUTED),
            ],
            spacing=8,
        ),
    )


# ----------------------------------------------------------------------
# Ringkasan bulan berjalan
# ----------------------------------------------------------------------
def month_summary_card(summary: dict) -> ft.Container:
    def tile(label: str, value: int, color: str, icon) -> ft.Container:
        return ft.Container(
            expand=True,
            padding=12,
            border_radius=14,
            bgcolor=tint(color, 0.10),
            content=ft.Column(
                [
                    ft.Row(
                        [ft.Icon(icon, size=16, color=color), _text(label, size=12, color=color)],
                        spacing=6,
                    ),
                    _text(
                        logic.format_rupiah(value),
                        size=15,
                        weight=ft.FontWeight.W_600,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=6,
            ),
        )

    net = summary["net"]
    net_color = GREEN if net >= 0 else RED

    return ft.Container(
        padding=16,
        border_radius=20,
        bgcolor=SURFACE,
        content=ft.Column(
            [
                ft.Row(
                    [
                        _text(
                            f"Ringkasan {summary['label']}",
                            size=14,
                            weight=ft.FontWeight.W_600,
                            expand=True,
                        ),
                        _text(
                            f"Selisih {logic.format_rupiah(net)}",
                            size=12,
                            color=net_color,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(
                    [
                        tile("Pemasukan", summary["income"], GREEN, ft.Icons.ARROW_DOWNWARD),
                        tile("Pengeluaran", summary["expense"], RED, ft.Icons.ARROW_UPWARD),
                    ],
                    spacing=12,
                ),
            ],
            spacing=12,
        ),
    )


# ----------------------------------------------------------------------
# Daftar Dompet
# ----------------------------------------------------------------------
def wallet_card(wallet: dict) -> ft.Container:
    return ft.Container(
        width=158,
        padding=14,
        border_radius=18,
        bgcolor=SURFACE,
        border=_border(BORDER),
        content=ft.Column(
            [
                ft.Container(
                    width=36,
                    height=36,
                    border_radius=18,
                    bgcolor=tint(ACCENT, 0.18),
                    alignment=ft.Alignment(0, 0),
                    content=ft.Icon(_wallet_icon(wallet["name"]), size=18, color=ACCENT),
                ),
                _text(
                    wallet["name"],
                    size=13,
                    color=TEXT_MUTED,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                _text(
                    logic.format_rupiah(wallet["balance"]),
                    size=16,
                    weight=ft.FontWeight.BOLD,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=8,
        ),
    )


def wallet_list_section(wallets: list, on_add_wallet) -> ft.Column:
    cards = [wallet_card(w) for w in wallets]
    cards.append(
        ft.Container(
            width=120,
            padding=14,
            border_radius=18,
            border=_border(BORDER),
            on_click=lambda e: on_add_wallet(),
            ink=True,
            content=ft.Column(
                [
                    ft.Icon(ft.Icons.ADD_CIRCLE_OUTLINE, size=26, color=ACCENT),
                    _text("Tambah dompet", size=12, color=ACCENT, text_align=ft.TextAlign.CENTER),
                ],
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
        )
    )

    return ft.Column(
        [
            _text("Dompet", size=16, weight=ft.FontWeight.W_600),
            ft.Row(cards, spacing=12, scroll=ft.ScrollMode.AUTO),
        ],
        spacing=10,
    )


# ----------------------------------------------------------------------
# Item Riwayat Transaksi (Aktif & Log Dihapus)
# ----------------------------------------------------------------------
def transaction_item(tx: dict, on_edit=None, on_delete=None) -> ft.Container:
    is_income = tx["type"] == TYPE_INCOME
    color = GREEN if is_income else RED
    sign = "+" if is_income else "-"

    subtitle = tx["wallet_name"]
    if tx.get("note"):
        subtitle = f"{subtitle} - {tx['note']}"

    title_row = [
        _text(
            tx["category_name"],
            size=14,
            weight=ft.FontWeight.W_600,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
    ]
    if tx.get("updated_at"):
        title_row.append(
            ft.Container(
                padding=_pad(left=6, top=1, right=6, bottom=1),
                border_radius=6,
                bgcolor=tint(ACCENT, 0.16),
                content=_text("Diedit", size=10, color=ACCENT, weight=ft.FontWeight.W_600),
            )
        )

    row_controls = [
        ft.Container(
            width=40,
            height=40,
            border_radius=20,
            bgcolor=tint(color, 0.14),
            alignment=ft.Alignment(0, 0),
            content=ft.Icon(_category_icon(tx["category_name"]), size=20, color=color),
        ),
        ft.Column(
            [
                ft.Row(title_row, spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                _text(
                    subtitle,
                    size=12,
                    color=TEXT_MUTED,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=2,
            expand=True,
        ),
        _text(
            f"{sign}{logic.format_rupiah(tx['amount'])}",
            size=14,
            color=color,
            weight=ft.FontWeight.W_600,
            max_lines=1,
        ),
    ]

    has_actions = on_edit is not None or on_delete is not None
    if has_actions:
        action_buttons = []
        if on_edit is not None:
            action_buttons.append(
                ft.IconButton(
                    icon=ft.Icons.EDIT_OUTLINED,
                    icon_size=19,
                    icon_color=ACCENT,
                    tooltip="Edit transaksi",
                    on_click=lambda e, item=tx: on_edit(item),
                )
            )
        if on_delete is not None:
            action_buttons.append(
                ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE,
                    icon_size=19,
                    icon_color=RED,
                    tooltip="Hapus transaksi",
                    on_click=lambda e, item=tx: on_delete(item),
                )
            )
        row_controls.append(ft.Row(action_buttons, spacing=0, tight=True))

    return ft.Container(
        padding=_pad(left=12, top=8, right=4 if has_actions else 12, bottom=8),
        content=ft.Row(
            row_controls,
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def deleted_transaction_item(tx: dict) -> ft.Container:
    """Kartu khusus item riwayat yang telah dihapus beserta alasan audit log."""
    is_income = tx["type"] == TYPE_INCOME
    color = GREEN if is_income else RED
    sign = "+" if is_income else "-"

    subtitle = tx["wallet_name"]
    if tx.get("note"):
        subtitle = f"{subtitle} - {tx['note']}"

    deleted_time = logic.format_datetime_id(tx.get("deleted_at"))
    reason = tx.get("delete_reason") or "Tanpa keterangan"

    return ft.Container(
        padding=12,
        border_radius=16,
        bgcolor=SURFACE,
        border=_border(tint(RED, 0.28), 1),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(
                            width=36,
                            height=36,
                            border_radius=18,
                            bgcolor=tint(TEXT_MUTED, 0.14),
                            alignment=ft.Alignment(0, 0),
                            content=ft.Icon(
                                _category_icon(tx["category_name"]),
                                size=18,
                                color=TEXT_MUTED,
                            ),
                        ),
                        ft.Column(
                            [
                                _text(
                                    tx["category_name"],
                                    size=14,
                                    weight=ft.FontWeight.W_600,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                                _text(
                                    subtitle,
                                    size=12,
                                    color=TEXT_MUTED,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        _text(
                            f"{sign}{logic.format_rupiah(tx['amount'])}",
                            size=14,
                            color=color,
                            weight=ft.FontWeight.W_600,
                        ),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Container(
                    padding=_pad(left=10, top=8, right=10, bottom=8),
                    border_radius=10,
                    bgcolor=tint(RED, 0.10),
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.INFO_OUTLINE, size=14, color=RED),
                                    _text(
                                        "Alasan dihapus:",
                                        size=11,
                                        color=RED,
                                        weight=ft.FontWeight.W_600,
                                        expand=True,
                                    ),
                                    _text(deleted_time, size=10, color=TEXT_MUTED),
                                ],
                                spacing=6,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            _text(reason, size=12, color=TEXT),
                        ],
                        spacing=4,
                    ),
                ),
            ],
            spacing=8,
        ),
    )


def transaction_group(label: str, items: list, on_edit=None, on_delete=None) -> ft.Column:
    return ft.Column(
        [
            _text(label, size=13, color=TEXT_MUTED, weight=ft.FontWeight.W_600),
            ft.Container(
                border_radius=18,
                bgcolor=SURFACE,
                padding=_pad(top=4, bottom=4),
                content=ft.Column(
                    [transaction_item(tx, on_edit=on_edit, on_delete=on_delete) for tx in items],
                    spacing=0,
                ),
            ),
        ],
        spacing=8,
    )


def empty_state(title: str, message: str, icon=ft.Icons.RECEIPT_LONG) -> ft.Container:
    return ft.Container(
        padding=30,
        alignment=ft.Alignment(0, 0),
        content=ft.Column(
            [
                ft.Icon(icon, size=44, color=TEXT_MUTED),
                _text(title, size=16, weight=ft.FontWeight.W_600),
                _text(message, size=13, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
            ],
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


# ----------------------------------------------------------------------
# Dialog Hapus dengan Alasan (Audit Log) & Date Picker
# ----------------------------------------------------------------------
def open_delete_reason_dialog(
    page: ft.Page, tx: dict, on_confirm_delete, on_success=None
) -> None:
    """
    Dialog konfirmasi penghapusan transaksi yang mewajibkan pengisian alasan.
    on_confirm_delete(reason_text) -> (ok, pesan)
    on_success(pesan) dipanggil SETELAH dialog ditutup agar SnackBar tidak tertukar stack.
    """
    sign = "+" if tx["type"] == TYPE_INCOME else "-"
    reason_field = _text_field(
        "Alasan penghapusan (wajib)",
        hint_text="Mis. Salah input nominal atau transaksi batal",
        max_length=logic.MAX_REASON_LENGTH,
    )
    error_text = _text("", size=12, color=RED, visible=False)

    def pick_preset(preset_text: str) -> None:
        reason_field.value = preset_text
        error_text.visible = False
        reason_field.update()
        error_text.update()

    preset_chips = ft.Row(
        [
            ft.Container(
                padding=_pad(left=10, top=6, right=10, bottom=6),
                border_radius=14,
                bgcolor=SURFACE_2,
                border=_border(BORDER),
                ink=True,
                on_click=lambda e, p=preset: pick_preset(p),
                content=_text(preset, size=11, color=TEXT_MUTED),
            )
            for preset in DELETE_REASON_PRESETS
        ],
        wrap=True,
        spacing=6,
        run_spacing=6,
    )

    def cancel(e) -> None:
        close_overlay(page, dialog)

    def confirm(e) -> None:
        ok, message = on_confirm_delete(reason_field.value)
        if not ok:
            error_text.value = message
            error_text.visible = True
            error_text.update()
            return
        close_overlay(page, dialog)
        if on_success is not None:
            on_success(message)

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=SURFACE,
        title=_text("Hapus transaksi?", size=18, weight=ft.FontWeight.BOLD),
        content=ft.Column(
            [
                _text(
                    f"{tx['category_name']} {sign}{logic.format_rupiah(tx['amount'])} "
                    f"({tx['wallet_name']}) akan dibatalkan dan saldonya dikembalikan.",
                    size=13,
                    color=TEXT_MUTED,
                ),
                _text("Pilih cepat atau tulis alasan:", size=12, color=TEXT_MUTED),
                preset_chips,
                reason_field,
                error_text,
            ],
            tight=True,
            spacing=10,
        ),
        actions=[
            ft.TextButton("Batal", on_click=cancel),
            ft.TextButton(
                "Hapus & Catat Alasan",
                on_click=confirm,
                style=ft.ButtonStyle(color=RED),
            ),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    open_overlay(page, dialog)

def open_date_picker(page: ft.Page, current: date, on_pick) -> None:
    today = date.today()

    def handle_change(e):
        value = e.control.value
        if value is None:
            return
        picked = value.date() if isinstance(value, datetime) else value
        on_pick(picked)

    picker = ft.DatePicker(
        first_date=datetime(today.year, today.month, today.day),
        last_date=datetime(today.year + 5, 12, 31),
        value=datetime(current.year, current.month, current.day),
        on_change=handle_change,
    )
    open_overlay(page, picker)


# ----------------------------------------------------------------------
# Bottom Sheet: Tambah & Edit Transaksi
# ----------------------------------------------------------------------
def open_transaction_sheet(
    page: ft.Page,
    wallets: list,
    categories: dict,
    on_submit,
    on_success,
    existing_tx: dict = None,
    default_type: str = TYPE_EXPENSE,
) -> None:
    """
    Digunakan untuk menambah transaksi baru (existing_tx=None) maupun
    mengedit transaksi lama (existing_tx=dict).

    on_submit(wallet_id, category_id, tx_type, amount_text, note) -> (ok, pesan)
    on_success(pesan) dipanggil setelah sheet tertutup bila ok.
    """
    is_edit = existing_tx is not None
    initial_type = existing_tx["type"] if is_edit else default_type
    state = {"type": initial_type}

    default_wallet_id = (
        str(existing_tx["wallet_id"])
        if is_edit
        else (str(wallets[0]["id"]) if wallets else None)
    )
    wallet_dropdown = _make_dropdown(
        "Dompet",
        [(str(w["id"]), f"{w['name']} ({logic.format_rupiah(w['balance'])})") for w in wallets],
        default_wallet_id,
    )
    category_dropdown = _make_dropdown("Kategori", [], None)
    amount_field = _text_field(
        "Nominal (Rp)",
        value=str(existing_tx["amount"]) if is_edit else "",
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.NumbersOnlyInputFilter(),
    )
    note_field = _text_field(
        "Catatan (opsional)",
        value=existing_tx.get("note", "") if is_edit else "",
        max_length=logic.MAX_NOTE_LENGTH,
    )
    error_text = _text("", size=12, color=RED, visible=False)

    expense_toggle = ft.Container(
        expand=True,
        padding=12,
        border_radius=12,
        alignment=ft.Alignment(0, 0),
        ink=True,
    )
    income_toggle = ft.Container(
        expand=True,
        padding=12,
        border_radius=12,
        alignment=ft.Alignment(0, 0),
        ink=True,
    )

    def style_toggles() -> None:
        for toggle, label, tx_type, color in (
            (expense_toggle, "Pengeluaran", TYPE_EXPENSE, RED),
            (income_toggle, "Pemasukan", TYPE_INCOME, GREEN),
        ):
            active = state["type"] == tx_type
            toggle.bgcolor = tint(color, 0.18) if active else SURFACE_2
            toggle.border = _border(color if active else BORDER)
            toggle.content = _text(
                label,
                size=14,
                color=color if active else TEXT_MUTED,
                weight=ft.FontWeight.W_600,
                text_align=ft.TextAlign.CENTER,
            )

    def fill_categories(preferred_category_id=None) -> None:
        items = categories.get(state["type"], [])
        category_dropdown.options = [_dropdown_option(str(c["id"]), c["name"]) for c in items]
        valid_ids = {str(c["id"]) for c in items}
        if preferred_category_id and str(preferred_category_id) in valid_ids:
            category_dropdown.value = str(preferred_category_id)
        else:
            category_dropdown.value = str(items[0]["id"]) if items else None

    def select_type(tx_type: str, refresh: bool = True, preferred_cat=None) -> None:
        state["type"] = tx_type
        style_toggles()
        fill_categories(preferred_category_id=preferred_cat)
        if refresh:
            expense_toggle.update()
            income_toggle.update()
            category_dropdown.update()

    expense_toggle.on_click = lambda e: select_type(TYPE_EXPENSE)
    income_toggle.on_click = lambda e: select_type(TYPE_INCOME)
    select_type(
        initial_type,
        refresh=False,
        preferred_cat=existing_tx["category_id"] if is_edit else None,
    )

    def show_error(message: str) -> None:
        error_text.value = message
        error_text.visible = True
        error_text.update()

    def handle_save(e) -> None:
        wallet_id = int(wallet_dropdown.value) if wallet_dropdown.value else None
        category_id = int(category_dropdown.value) if category_dropdown.value else None
        ok, message = on_submit(
            wallet_id, category_id, state["type"], amount_field.value, note_field.value
        )
        if not ok:
            show_error(message)
            return
        close_overlay(page, sheet)
        on_success(message)

    save_button = ft.FilledButton(
        "Simpan perubahan" if is_edit else "Simpan transaksi",
        icon=ft.Icons.CHECK,
        height=48,
        on_click=handle_save,
    )

    sheet = _make_bottom_sheet(
        _sheet_body(
            "Edit transaksi" if is_edit else "Catat transaksi",
            [
                ft.Row([expense_toggle, income_toggle], spacing=10),
                ft.Row([wallet_dropdown]),
                ft.Row([category_dropdown]),
                amount_field,
                note_field,
                error_text,
                save_button,
            ],
        )
    )
    open_overlay(page, sheet)


def open_add_transaction_sheet(
    page: ft.Page,
    wallets: list,
    categories: dict,
    on_submit,
    on_success,
    default_type: str = TYPE_EXPENSE,
) -> None:
    """Wrapper kompatibilitas untuk membuka form tambah transaksi."""
    open_transaction_sheet(
        page=page,
        wallets=wallets,
        categories=categories,
        on_submit=on_submit,
        on_success=on_success,
        existing_tx=None,
        default_type=default_type,
    )


# ----------------------------------------------------------------------
# Bottom Sheet: Tambah Dompet
# ----------------------------------------------------------------------
def open_add_wallet_sheet(page: ft.Page, on_submit, on_success) -> None:
    """
    on_submit(nama, saldo_awal_text) -> (ok, pesan)
    on_success(pesan) dipanggil setelah sheet tertutup bila ok.
    """
    name_field = _text_field("Nama dompet (mis. Rekening Bank, E-Wallet)", max_length=logic.MAX_WALLET_NAME)
    balance_field = _text_field(
        "Saldo awal (Rp, opsional)",
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.NumbersOnlyInputFilter(),
    )
    error_text = _text("", size=12, color=RED, visible=False)

    def handle_save(e) -> None:
        ok, message = on_submit(name_field.value, balance_field.value)
        if not ok:
            error_text.value = message
            error_text.visible = True
            error_text.update()
            return
        close_overlay(page, sheet)
        on_success(message)

    sheet = _make_bottom_sheet(
        _sheet_body(
            "Tambah dompet",
            [
                name_field,
                balance_field,
                error_text,
                ft.FilledButton("Simpan dompet", icon=ft.Icons.CHECK, height=48, on_click=handle_save),
            ],
        )
    )
    open_overlay(page, sheet)