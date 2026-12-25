"""SQLite tabanlı harcama takip ve gerçek SQL özet/rapor modülü."""

from __future__ import annotations

from collections import defaultdict
from datetime import date as date_cls
from typing import Any

from .contradiction import tr_lower
from .db import GeceLenaDB, utc_now_iso

_CURRENCY_ALIASES = {
    "TL": "TRY",
    "₺": "TRY",
    "TRL": "TRY",
    "LIRA": "TRY",
    "LİRA": "TRY",
    "$": "USD",
    "DOLAR": "USD",
    "€": "EUR",
    "EURO": "EUR",
    "£": "GBP",
    "STERLIN": "GBP",
    "STERLİN": "GBP",
}

_TR_MONTHS = {
    1: "Ocak",
    2: "Şubat",
    3: "Mart",
    4: "Nisan",
    5: "Mayıs",
    6: "Haziran",
    7: "Temmuz",
    8: "Ağustos",
    9: "Eylül",
    10: "Ekim",
    11: "Kasım",
    12: "Aralık",
}


def normalize_currency(currency: str | None) -> str:
    code = (currency or "TRY").strip().upper()
    return _CURRENCY_ALIASES.get(code, code or "TRY")


class ExpenseTracker:
    """Harcama kayıtlarını SQLite üzerinde saklar ve SQL ile doğru toplam/kırılım hesaplar."""

    def __init__(self, db: GeceLenaDB) -> None:
        self.db = db

    def add_expense(
        self,
        amount: float,
        merchant: str,
        category: str = "genel",
        currency: str = "TRY",
        date: str | None = None,
        note: str = "",
        source: str = "text",
        receipt_path: str | None = None,
    ) -> dict[str, Any]:
        """Yeni harcama kaydı ekler ve kaydedilen satırı döndürür."""
        val = round(float(amount), 2)
        if val <= 0:
            raise ValueError("Harcama tutarı 0'dan büyük olmalıdır.")
        clean_merchant = str(merchant).strip()
        if not clean_merchant:
            raise ValueError("İşletme/açıklama (merchant) boş olamaz.")

        clean_category = tr_lower(str(category).strip()) or "genel"
        clean_currency = normalize_currency(currency)
        clean_date = (date or date_cls.today().isoformat()).strip()
        now = utc_now_iso()

        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO expenses
                    (date, amount, currency, merchant, category, note, source, receipt_path, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_date,
                    val,
                    clean_currency,
                    clean_merchant,
                    clean_category,
                    str(note or "").strip(),
                    str(source or "text").strip(),
                    receipt_path,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM expenses WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return dict(row)

    def _build_period_filter(
        self,
        period: str,
        year: int | None,
        month: int | None,
    ) -> tuple[str, list[Any], int | None, int | None]:
        today = date_cls.today()
        norm_period = (period or "month").strip().lower()

        if norm_period == "all":
            return "", [], None, None

        if norm_period == "year":
            target_year = int(year) if year is not None else today.year
            return "WHERE date LIKE ?", [f"{target_year:04d}%"], target_year, None

        if norm_period == "day":
            return "WHERE date = ?", [today.isoformat()], today.year, today.month

        # Varsayılan: month
        target_year = int(year) if year is not None else today.year
        target_month = int(month) if month is not None else today.month
        if target_month < 1 or target_month > 12:
            raise ValueError("Ay değeri 1 ile 12 arasında olmalıdır.")
        prefix = f"{target_year:04d}-{target_month:02d}%"
        return "WHERE date LIKE ?", [prefix], target_year, target_month

    def get_summary(
        self,
        period: str = "month",
        year: int | None = None,
        month: int | None = None,
    ) -> dict[str, Any]:
        """Gerçek SQL SUM/COUNT sorguları ile toplam, kategori ve para birimi kırılımı döndürür."""
        where_sql, params, target_year, target_month = self._build_period_filter(
            period, year, month
        )

        with self.db.connection() as conn:
            totals_row = conn.execute(
                f"SELECT COUNT(*) AS cnt, COALESCE(SUM(amount), 0.0) AS total FROM expenses {where_sql}",
                params,
            ).fetchone()

            currency_rows = conn.execute(
                f"""
                SELECT currency, COUNT(*) AS cnt, COALESCE(SUM(amount), 0.0) AS total
                FROM expenses
                {where_sql}
                GROUP BY currency
                ORDER BY total DESC
                """,
                params,
            ).fetchall()

            cat_rows = conn.execute(
                f"""
                SELECT category, currency, COUNT(*) AS cnt, COALESCE(SUM(amount), 0.0) AS total
                FROM expenses
                {where_sql}
                GROUP BY category, currency
                ORDER BY total DESC
                """,
                params,
            ).fetchall()

        by_currency: dict[str, float] = {}
        currency_breakdown: list[dict[str, Any]] = []
        for row in currency_rows:
            total = round(float(row["total"]), 2)
            by_currency[row["currency"]] = total
            currency_breakdown.append(
                {
                    "currency": row["currency"],
                    "count": int(row["cnt"]),
                    "total": total,
                }
            )

        by_category: dict[str, float] = defaultdict(float)
        category_breakdown: list[dict[str, Any]] = []
        for row in cat_rows:
            total = round(float(row["total"]), 2)
            by_category[row["category"]] = round(by_category[row["category"]] + total, 2)
            category_breakdown.append(
                {
                    "category": row["category"],
                    "currency": row["currency"],
                    "count": int(row["cnt"]),
                    "total": total,
                }
            )

        primary_currency = (
            currency_breakdown[0]["currency"] if currency_breakdown else "TRY"
        )
        return {
            "period": (period or "month").strip().lower(),
            "year": target_year,
            "month": target_month,
            "count": int(totals_row["cnt"]),
            "total_amount": round(float(totals_row["total"]), 2),
            "primary_currency": primary_currency,
            "by_currency": by_currency,
            "currency_breakdown": currency_breakdown,
            "by_category": dict(by_category),
            "category_breakdown": category_breakdown,
        }

    def list_expenses(
        self,
        limit: int = 50,
        category: str | None = None,
        year: int | None = None,
        month: int | None = None,
    ) -> list[dict[str, Any]]:
        """Harcama kayıtlarını en yeniden eskiye listeler."""
        clauses: list[str] = []
        params: list[Any] = []
        if category:
            clauses.append("category = ?")
            params.append(tr_lower(category.strip()))
        if year is not None and month is not None:
            clauses.append("date LIKE ?")
            params.append(f"{int(year):04d}-{int(month):02d}%")
        elif year is not None:
            clauses.append("date LIKE ?")
            params.append(f"{int(year):04d}%")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        safe_limit = max(1, min(int(limit), 1000))
        params.append(safe_limit)

        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM expenses
                {where_sql}
                ORDER BY date DESC, id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_expense(self, expense_id: int) -> bool:
        with self.db.connection() as conn:
            cur = conn.execute("DELETE FROM expenses WHERE id = ?", (int(expense_id),))
        return cur.rowcount > 0

    def export_monthly_markdown(self, year: int, month: int) -> str:
        """Obsidian kasasına yazılmaya hazır aylık harcama Markdown tablosu üretir."""
        summary = self.get_summary(period="month", year=year, month=month)
        items = self.list_expenses(limit=1000, year=year, month=month)
        month_name = _TR_MONTHS.get(int(month), f"{int(month):02d}")
        ym = f"{int(year):04d}-{int(month):02d}"

        lines = [
            "---",
            f"title: Harcama Özeti — {month_name} {int(year)}",
            f"period: {ym}",
            f"total_records: {summary['count']}",
            "tags:",
            "  - gece-lena",
            "  - harcamalar",
            "---",
            "",
            f"# Harcama Özeti — {month_name} {int(year)}",
            "",
            f"- **Kayıt Sayısı:** {summary['count']}",
        ]
        if summary["currency_breakdown"]:
            for cur in summary["currency_breakdown"]:
                lines.append(
                    f"- **Toplam ({cur['currency']}):** {cur['total']:.2f} {cur['currency']} ({cur['count']} işlem)"
                )
        else:
            lines.append("- **Toplam:** 0.00 TRY")

        lines.extend(["", "## Kategori Kırılımı", "", "| Kategori | Para Birimi | İşlem | Toplam |", "| --- | --- | ---: | ---: |"])
        if summary["category_breakdown"]:
            for cat in summary["category_breakdown"]:
                lines.append(
                    f"| {cat['category']} | {cat['currency']} | {cat['count']} | {cat['total']:.2f} |"
                )
        else:
            lines.append("| - | - | 0 | 0.00 |")

        lines.extend(
            [
                "",
                "## İşlem Listesi",
                "",
                "| Tarih | İşletme | Kategori | Tutar | Para Birimi | Not | Kaynak |",
                "| --- | --- | --- | ---: | --- | --- | --- |",
            ]
        )
        if items:
            for item in items:
                note = str(item.get("note", "")).replace("|", "/")
                merchant = str(item.get("merchant", "")).replace("|", "/")
                lines.append(
                    f"| {item['date']} | {merchant} | {item['category']} | "
                    f"{float(item['amount']):.2f} | {item['currency']} | {note} | {item['source']} |"
                )
        else:
            lines.append("| - | Henüz kayıt yok | - | 0.00 | TRY | - | - |")

        return "\n".join(lines) + "\n"
