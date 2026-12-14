"""
main.py - Entry point aplikasi Stuffin (Flet, offline-first).

Menjalankan:
    Desktop : python main.py        (atau: flet run main.py)
    Android : flet build apk
"""

from datetime import date

import flet as ft

import components as ui
import logic
from database import SETTING_TARGET_DATE, TYPE_EXPENSE, TYPE_INCOME, Database

TAB_HOME = 0
TAB_HISTORY = 1

HISTORY_FILTER_ACTIVE = "active"
HISTORY_FILTER_DELETED = "deleted"


def main(page: ft.Page) -> None:
    # ------------------------------------------------------------------
    # Pengaturan halaman
    # ------------------------------------------------------------------
    page.title = "Stuffin"
    page.theme_mode = ft.ThemeMode.DARK
    page.theme = ft.Theme(color_scheme_seed=ui.ACCENT, use_material3=True)
    page.dark_theme = ft.Theme(color_scheme_seed=ui.ACCENT, use_material3=True)
    page.bgcolor = ui.BG
    page.padding = 0
    page.spacing = 0

    try:  # Ukuran jendela hanya berlaku di desktop (simulasi layar HP).
        page.window.width = 390
        page.window.height = 800
    except Exception:
        pass

    # ------------------------------------------------------------------
    # Database & state
    # ------------------------------------------------------------------
    db = Database()
    db.initialize()

    state = {
        "tab": TAB_HOME,
        "history_filter": HISTORY_FILTER_ACTIVE,
    }
    body = ft.Container(expand=True)

    # ------------------------------------------------------------------
    # Aksi
    # ------------------------------------------------------------------
    def submit_transaction(wallet_id, category_id, tx_type, amount_text, note):
        wallets = db.list_wallets()
        categories = db.list_categories(tx_type)
        ok, error, data = logic.validate_transaction(
            wallets, categories, wallet_id, category_id, tx_type, amount_text, note
        )
        if not ok:
            return False, error
        try:
            db.add_transaction(
                wallet_id=data["wallet_id"],
                category_id=data["category_id"],
                tx_type=data["tx_type"],
                amount=data["amount"],
                note=data["note"],
                tx_date=date.today().isoformat(),
            )
        except Exception as ex:
            return False, f"Gagal menyimpan transaksi: {ex}"

        label = "Pemasukan" if tx_type == TYPE_INCOME else "Pengeluaran"
        return True, f"{label} {logic.format_rupiah(data['amount'])} tersimpan"

    def submit_edit_transaction(old_tx: dict, wallet_id, category_id, tx_type, amount_text, note):
        wallets = db.list_wallets()
        categories = db.list_categories(tx_type)
        ok, error, data = logic.validate_edit_transaction(
            wallets, categories, old_tx, wallet_id, category_id, tx_type, amount_text, note
        )
        if not ok:
            return False, error
        try:
            db.update_transaction(
                tx_id=data["tx_id"],
                wallet_id=data["wallet_id"],
                category_id=data["category_id"],
                tx_type=data["tx_type"],
                amount=data["amount"],
                note=data["note"],
            )
        except ValueError as ex:
            return False, str(ex)
        except Exception as ex:
            return False, f"Gagal memperbarui transaksi: {ex}"

        return True, f"Transaksi diperbarui ({logic.format_rupiah(data['amount'])})"

    def submit_wallet(name, balance_text):
        ok, error, data = logic.validate_wallet(name, balance_text, db.list_wallets())
        if not ok:
            return False, error
        try:
            db.add_wallet(data["name"], data["initial_balance"])
        except ValueError as ex:
            return False, str(ex)
        except Exception as ex:
            return False, f"Gagal menyimpan dompet: {ex}"
        return True, f"Dompet {data['name']} ditambahkan"

    def after_success(message: str) -> None:
        refresh()
        ui.show_snack(page, message)

    def open_add_transaction(e=None) -> None:
        wallets = db.list_wallets()
        categories = {
            TYPE_INCOME: db.list_categories(TYPE_INCOME),
            TYPE_EXPENSE: db.list_categories(TYPE_EXPENSE),
        }
        ui.open_transaction_sheet(
            page,
            wallets=wallets,
            categories=categories,
            on_submit=submit_transaction,
            on_success=after_success,
            existing_tx=None,
        )

    def open_edit_transaction(tx: dict) -> None:
        wallets = db.list_wallets()
        categories = {
            TYPE_INCOME: db.list_categories(TYPE_INCOME),
            TYPE_EXPENSE: db.list_categories(TYPE_EXPENSE),
        }
        ui.open_transaction_sheet(
            page,
            wallets=wallets,
            categories=categories,
            on_submit=lambda w_id, c_id, t_type, amt, nt: submit_edit_transaction(
                tx, w_id, c_id, t_type, amt, nt
            ),
            on_success=after_success,
            existing_tx=tx,
        )

    def open_add_wallet() -> None:
        ui.open_add_wallet_sheet(page, on_submit=submit_wallet, on_success=after_success)

    def edit_target_date() -> None:
        current = logic.resolve_target_date(db.get_setting(SETTING_TARGET_DATE), date.today())

        def on_pick(picked: date) -> None:
            ok, _ = logic.validate_target_date(picked, date.today())
            if not ok:
                return
            db.set_setting(SETTING_TARGET_DATE, picked.isoformat())
            refresh()

        ui.open_date_picker(page, current, on_pick)

    def delete_transaction(tx: dict) -> None:
        def do_delete(reason_text: str):
            ok, err_msg, clean_reason = logic.validate_delete_reason(reason_text)
            if not ok:
                return False, err_msg
            try:
                deleted = db.delete_transaction(tx["id"], clean_reason)
            except ValueError as ex:
                return False, str(ex)
            except Exception as ex:
                return False, f"Gagal menghapus: {ex}"

            if not deleted:
                return False, "Transaksi tidak ditemukan."
            return True, f"Transaksi dihapus & saldo {tx['wallet_name']} dikembalikan"

        ui.open_delete_reason_dialog(
            page,
            tx=tx,
            on_confirm_delete=do_delete,
            on_success=after_success,
        )

    def set_history_filter(mode: str) -> None:
        state["history_filter"] = mode
        refresh()

    # ------------------------------------------------------------------
    # Tampilan
    # ------------------------------------------------------------------
    def build_home() -> ft.Control:
        today = date.today()
        dashboard = logic.build_dashboard(db, today)

        header = ft.Column(
            [
                ui._text("Stuffin", size=26, weight=ft.FontWeight.BOLD),
                ui._text(logic.format_date_id(today, with_weekday=True), size=12, color=ui.TEXT_MUTED),
            ],
            spacing=0,
        )

        if dashboard["recent"]:
            recent_content = ft.Container(
                border_radius=18,
                bgcolor=ui.SURFACE,
                padding=ui._pad(top=4, bottom=4),
                content=ft.Column(
                    [ui.transaction_item(tx) for tx in dashboard["recent"]],
                    spacing=0,
                ),
            )
        else:
            recent_content = ui.empty_state(
                "Belum ada transaksi",
                "Ketuk tombol + untuk mencatat pemasukan atau pengeluaran pertamamu.",
            )

        return ft.Column(
            [
                header,
                ui.safe_to_spend_card(dashboard, edit_target_date),
                ui.month_summary_card(dashboard["month"]),
                ui.wallet_list_section(dashboard["wallets"], open_add_wallet),
                ft.Column(
                    [
                        ui._text("Transaksi terbaru", size=16, weight=ft.FontWeight.W_600),
                        recent_content,
                    ],
                    spacing=10,
                ),
                ft.Container(height=88),  # ruang agar FAB tidak menutupi konten
            ],
            spacing=18,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def build_history() -> ft.Control:
        today = date.today()
        active_transactions = db.list_transactions()
        deleted_transactions = db.list_deleted_transactions()
        current_filter = state["history_filter"]

        def filter_tab(label: str, mode: str, count: int, active_color: str) -> ft.Container:
            is_selected = current_filter == mode
            return ft.Container(
                expand=True,
                padding=_pad_tab(),
                border_radius=12,
                bgcolor=ui.tint(active_color, 0.20) if is_selected else ui.SURFACE,
                border=ui._border(active_color if is_selected else ui.BORDER),
                alignment=ft.Alignment(0, 0),
                ink=True,
                on_click=lambda e, m=mode: set_history_filter(m),
                content=ui._text(
                    f"{label} ({count})",
                    size=13,
                    color=active_color if is_selected else ui.TEXT_MUTED,
                    weight=ft.FontWeight.W_600,
                ),
            )

        def _pad_tab():
            return ui._pad(left=10, top=10, right=10, bottom=10)

        filter_bar = ft.Row(
            [
                filter_tab("Transaksi Aktif", HISTORY_FILTER_ACTIVE, len(active_transactions), ui.ACCENT),
                filter_tab("Riwayat Dihapus", HISTORY_FILTER_DELETED, len(deleted_transactions), ui.RED),
            ],
            spacing=10,
        )

        controls = [
            ui._text("Riwayat", size=26, weight=ft.FontWeight.BOLD),
            filter_bar,
        ]

        if current_filter == HISTORY_FILTER_ACTIVE:
            if not active_transactions:
                controls.append(
                    ui.empty_state(
                        "Riwayat masih kosong",
                        "Transaksi yang kamu catat akan muncul di sini.",
                    )
                )
            else:
                for label, items in logic.group_transactions_by_date(active_transactions, today):
                    controls.append(
                        ui.transaction_group(
                            label,
                            items,
                            on_edit=open_edit_transaction,
                            on_delete=delete_transaction,
                        )
                    )
        else:
            if not deleted_transactions:
                controls.append(
                    ui.empty_state(
                        "Belum ada riwayat dihapus",
                        "Transaksi yang dihapus beserta alasannya akan tercatat di log ini.",
                        icon=ft.Icons.DELETE_SWEEP_OUTLINED,
                    )
                )
            else:
                for tx in deleted_transactions:
                    controls.append(ui.deleted_transaction_item(tx))

        controls.append(ft.Container(height=88))

        return ft.Column(
            controls,
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def refresh() -> None:
        content = build_home() if state["tab"] == TAB_HOME else build_history()
        body.content = ft.Container(
            content=content,
            padding=ui._pad(left=16, top=16, right=16, bottom=0),
            expand=True,
        )
        page.update()

    def on_nav_change(e) -> None:
        state["tab"] = int(e.control.selected_index)
        refresh()

    # ------------------------------------------------------------------
    # Navigasi bawah & FAB
    # ------------------------------------------------------------------
    page.navigation_bar = ft.NavigationBar(
        selected_index=TAB_HOME,
        bgcolor=ui.SURFACE,
        indicator_color=ui.tint(ui.ACCENT, 0.25),
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(
                icon=ft.Icons.HOME_OUTLINED,
                selected_icon=ft.Icons.HOME,
                label="Beranda",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.HISTORY,
                selected_icon=ft.Icons.HISTORY,
                label="Riwayat",
            ),
        ],
    )

    page.floating_action_button = ft.FloatingActionButton(
        icon=ft.Icons.ADD,
        bgcolor=ui.ACCENT,
        foreground_color="#FFFFFF",
        tooltip="Catat transaksi",
        on_click=open_add_transaction,
    )

    page.add(ft.SafeArea(content=body, expand=True))
    refresh()


if __name__ == "__main__":
    if hasattr(ft, "run"):
        ft.run(main)
    else:
        ft.app(target=main)