import csv
import io
from typing import List, Dict


REQUIRED_COLS = {"name", "url", "quantity"}


def parse_bom_csv(contents: bytes) -> List[Dict]:
    """
    Parse BOM CSV. Required columns: name, url, quantity.
    Any additional columns (e.g. part_number, supplier, notes) are passed through.

    Expected CSV format:
        name,url,quantity,part_number,supplier,notes
        Arduino Uno,https://...,2,ARD-001,Amazon,Main controller
    """
    text = contents.decode("utf-8-sig")  # handles BOM in UTF-8 files
    reader = csv.DictReader(io.StringIO(text))

    if reader.fieldnames is None:
        return []

    # Normalize headers
    fieldnames = [f.strip().lower() for f in reader.fieldnames]
    reader.fieldnames = fieldnames

    missing = REQUIRED_COLS - set(fieldnames)
    if missing:
        raise ValueError(f"CSV missing required columns: {missing}")

    items = []
    for i, row in enumerate(reader):
        row = {k.strip(): v.strip() for k, v in row.items() if k}
        if not row.get("url") or not row.get("name"):
            continue  # skip blank rows
        try:
            row["quantity"] = int(row["quantity"])
        except (ValueError, KeyError):
            row["quantity"] = 1
        items.append(row)

    return items
