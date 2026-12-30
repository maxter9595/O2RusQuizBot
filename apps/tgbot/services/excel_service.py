"""Excel generation for ratings — pure function returning bytes."""

import io

from openpyxl import Workbook


def build_rating_xlsx(headers, data_list, my_telegram_id=None):
    """Build a rating workbook in memory and return its bytes.

    When ``my_telegram_id`` is set, only the header row and the row of that
    participant are included.
    """
    result_list = [headers] + data_list

    wb = Workbook()
    ws = wb.active

    for idx, row in enumerate(result_list):
        if not my_telegram_id or my_telegram_id == row[3] or idx == 0:
            ws.append(row)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
