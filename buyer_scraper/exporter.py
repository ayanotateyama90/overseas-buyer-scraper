import csv
import io
from .db import db, Result


COLUMNS = [
    "company", "country", "email", "website_url",
    "buyer_type", "company_size", "email_valid", "url_valid", "source",
]


def _get_results(run_id: str) -> list[Result]:
    return db.session.query(Result).filter_by(run_id=run_id).all()


def export_csv(run_id: str) -> io.BytesIO:
    records = _get_results(run_id)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS)
    writer.writeheader()
    for r in records:
        writer.writerow({col: getattr(r, col, "") for col in COLUMNS})
    return io.BytesIO(buf.getvalue().encode("utf-8"))


def export_xlsx(run_id: str) -> io.BytesIO:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    records = _get_results(run_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "Buyers"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1E3A5F")

    for col_idx, col in enumerate(COLUMNS, 1):
        cell = ws.cell(row=1, column=col_idx, value=col.replace("_", " ").title())
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for row_idx, r in enumerate(records, 2):
        for col_idx, col in enumerate(COLUMNS, 1):
            ws.cell(row=row_idx, column=col_idx, value=getattr(r, col, ""))

    for col_idx in range(1, len(COLUMNS) + 1):
        col_letter = get_column_letter(col_idx)
        max_len = max(
            (len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(1, ws.max_row + 1)),
            default=10,
        )
        ws.column_dimensions[col_letter].width = min(max_len + 4, 50)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
