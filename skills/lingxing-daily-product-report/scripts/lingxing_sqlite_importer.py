import argparse
import datetime as dt
import glob
import hashlib
import json
import re
import sqlite3
import sys


def qident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def safe_name(value: str) -> str:
    name = re.sub(r"[^0-9A-Za-z_]+", "_", str(value)).strip("_").lower()
    if not name:
        name = "field"
    if name[0].isdigit():
        name = "f_" + name
    return name[:120]


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


IDENTITY_FIELDS = {
    "shops": ["profile_id", "sid", "store_id"],
    "ad_portfolio": ["profile_id", "portfolio_id", "key", "name"],
    "ad_campaign": ["profile_id", "campaign_id", "campaignId", "name"],
    "ad_group": ["profile_id", "campaign_id", "ad_group_id", "adGroupId", "name"],
    "ad_keyword": ["profile_id", "campaign_id", "ad_group_id", "keyword_id", "keywordId", "keyword_text"],
    "ad_targeting": ["profile_id", "campaign_id", "ad_group_id", "target_id", "targetId", "record_id", "targeting_text", "targeting_text_zh", "exp_type", "exp_type_text", "target_sub_type"],
    "ad_search_term": ["profile_id", "campaign_id", "ad_group_id", "query", "search_term", "keyword_id", "target_id"],
    "ops_performance": ["dimensionKey", "dimension_key", "sid", "seller_id", "seller_name", "store_name"],
    "ops_performance_total": ["dimensionKey", "dimension_key", "sid", "seller_name", "store_name"],
    "order_profit_msku": ["seller_sku", "msku", "sid", "asin", "local_sku"],
    "return_analysis_msku": ["seller_sku", "msku", "sid", "asin", "local_sku"],
}


def record_key(dataset: str, record: dict) -> str:
    pieces = []
    for field in IDENTITY_FIELDS.get(dataset, []):
        value = record.get(field)
        if value is not None and value != "":
            pieces.append(f"{field}={value}")
    if pieces:
        return "|".join(pieces)
    identity = {}
    for key, value in record.items():
        low = key.lower()
        if any(token in low for token in ("id", "sku", "asin", "name", "query", "term", "date")):
            identity[key] = value
    payload = canonical_json(identity if identity else record)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def normalize_value(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (dict, list)):
        return canonical_json(value)
    return value


class Importer:
    def __init__(self, db_path: str):
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.counts = {}
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sync_runs (
                run_id TEXT PRIMARY KEY,
                pulled_at TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                timezone TEXT NOT NULL,
                source TEXT NOT NULL,
                notes TEXT
            );
            CREATE TABLE IF NOT EXISTS raw_pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                dataset TEXT NOT NULL,
                page_no INTEGER,
                request_params_json TEXT NOT NULL,
                response_meta_json TEXT,
                records_json TEXT NOT NULL,
                record_count INTEGER NOT NULL,
                UNIQUE(run_id, dataset, page_no),
                FOREIGN KEY(run_id) REFERENCES sync_runs(run_id)
            );
            CREATE TABLE IF NOT EXISTS field_map (
                dataset TEXT NOT NULL,
                source_field TEXT NOT NULL,
                sqlite_column TEXT NOT NULL,
                PRIMARY KEY(dataset, source_field)
            );
            """
        )

    def register_run(self, obj):
        self.conn.execute(
            """INSERT OR REPLACE INTO sync_runs
               (run_id, pulled_at, period_start, period_end, timezone, source, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                obj["run_id"], obj["pulled_at"], obj["period_start"], obj["period_end"],
                obj.get("timezone", "Asia/Shanghai"), obj.get("source", "Lingxing MCP"), obj.get("notes"),
            ),
        )

    def _table(self, dataset: str) -> str:
        return "lx_" + safe_name(dataset)

    def _ensure_table(self, dataset: str):
        table = self._table(dataset)
        self.conn.execute(
            f"""CREATE TABLE IF NOT EXISTS {qident(table)} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                record_key TEXT NOT NULL,
                raw_json TEXT NOT NULL,
                UNIQUE(run_id, record_key),
                FOREIGN KEY(run_id) REFERENCES sync_runs(run_id)
            )"""
        )
        return table

    def _columns(self, table: str):
        return {row[1] for row in self.conn.execute(f"PRAGMA table_info({qident(table)})")}

    def _column_for(self, dataset: str, source_field: str, used: set) -> str:
        row = self.conn.execute(
            "SELECT sqlite_column FROM field_map WHERE dataset=? AND source_field=?",
            (dataset, source_field),
        ).fetchone()
        if row:
            return row[0]
        base = safe_name(source_field)
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}_{suffix}"
            suffix += 1
        self.conn.execute(
            "INSERT INTO field_map(dataset, source_field, sqlite_column) VALUES (?, ?, ?)",
            (dataset, source_field, candidate),
        )
        return candidate

    def import_page(self, obj):
        dataset = obj["dataset"]
        records = obj.get("records") or []
        if isinstance(records, dict):
            records = [records]
        table = self._ensure_table(dataset)
        existing = self._columns(table)
        mappings = {}
        for record in records:
            if not isinstance(record, dict):
                record = {"value": record}
            for source_field in record:
                column = self._column_for(dataset, source_field, existing | set(mappings.values()))
                mappings[source_field] = column
                if column not in existing:
                    self.conn.execute(f"ALTER TABLE {qident(table)} ADD COLUMN {qident(column)}")
                    existing.add(column)

        for record in records:
            if not isinstance(record, dict):
                record = {"value": record}
            source_fields = list(record.keys())
            columns = [mappings[k] for k in source_fields]
            fixed_columns = ["run_id", "period_start", "period_end", "record_key", "raw_json"]
            values = [
                obj["run_id"], obj["period_start"], obj["period_end"],
                record_key(dataset, record), canonical_json(record),
            ] + [normalize_value(record[k]) for k in source_fields]
            all_columns = fixed_columns + columns
            placeholders = ",".join("?" for _ in all_columns)
            col_sql = ",".join(qident(c) for c in all_columns)
            update_sql = ",".join(
                f"{qident(c)}=excluded.{qident(c)}" for c in ["period_start", "period_end", "raw_json"] + columns
            )
            self.conn.execute(
                f"INSERT INTO {qident(table)} ({col_sql}) VALUES ({placeholders}) "
                f"ON CONFLICT(run_id, record_key) DO UPDATE SET {update_sql}",
                values,
            )

        self.conn.execute(
            """INSERT OR REPLACE INTO raw_pages
               (run_id, dataset, page_no, request_params_json, response_meta_json, records_json, record_count)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                obj["run_id"], dataset, obj.get("page_no"),
                canonical_json(obj.get("request_params", {})),
                canonical_json(obj.get("response_meta", {})),
                canonical_json(records), len(records),
            ),
        )
        self.counts[dataset] = self.counts.get(dataset, 0) + len(records)

    def close(self):
        self.conn.commit()
        result = {
            "counts": self.counts,
            "tables": [row[0] for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )],
        }
        self.conn.close()
        return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("db_path")
    parser.add_argument("--input-dir")
    args = parser.parse_args()
    importer = Importer(args.db_path)
    if args.input_dir:
        sources = []
        for path in sorted(glob.glob(args.input_dir.rstrip("/\\") + "/*.jsonl")):
            sources.append(open(path, "r", encoding="utf-8"))
    else:
        sources = [sys.stdin]
    for source in sources:
      for line in source:
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if obj.get("type") == "run":
            importer.register_run(obj)
        elif obj.get("type") == "page":
            importer.import_page(obj)
        importer.conn.commit()
      if source is not sys.stdin:
          source.close()
    print(json.dumps(importer.close(), ensure_ascii=False))


if __name__ == "__main__":
    main()

