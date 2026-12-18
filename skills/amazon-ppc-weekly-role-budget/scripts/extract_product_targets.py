#!/usr/bin/env python3
"""Normalize product-target XLSX rows, including workbooks with an incorrect A1 dimension."""

import argparse
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def cell_text(cell, shared_strings):
    cell_type = cell.get("t")
    inline = cell.find("m:is", NS)
    if inline is not None:
        return "".join(inline.itertext()).strip()
    value = cell.find("m:v", NS)
    if value is None or value.text is None:
        return ""
    if cell_type == "s":
        try:
            return shared_strings[int(value.text)]
        except (ValueError, IndexError):
            return value.text
    return value.text.strip()


def load_shared_strings(archive):
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    return ["".join(item.itertext()) for item in root.findall("m:si", NS)]


def extract_rows(path):
    with zipfile.ZipFile(path) as archive:
        shared_strings = load_shared_strings(archive)
        sheets = sorted(name for name in archive.namelist() if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"))
        if not sheets:
            raise ValueError("No worksheet XML found")
        root = ET.fromstring(archive.read(sheets[0]))

    raw_rows = []
    for row in root.findall(".//m:sheetData/m:row", NS):
        values = {}
        for cell in row.findall("m:c", NS):
            match = re.match(r"([A-Z]+)", cell.get("r", ""))
            if match:
                values[match.group(1)] = cell_text(cell, shared_strings)
        if values:
            raw_rows.append(values)

    if not raw_rows:
        return []
    headers = raw_rows[0]
    records = []
    for row in raw_rows[1:]:
        record = {headers[col]: value for col, value in row.items() if headers.get(col)}
        if any(str(value).strip() for value in record.values()):
            records.append(record)
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Source XLSX path")
    parser.add_argument("--output", required=True, help="Normalized UTF-8 JSON path")
    args = parser.parse_args()

    source = Path(args.input)
    output = Path(args.output)
    records = extract_rows(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"input": str(source), "output": str(output), "rows": len(records)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
