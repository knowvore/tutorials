"""Compare candidate Parquet row groups using the same rows in two orders."""

from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb


def main():
    with TemporaryDirectory() as directory, duckdb.connect() as db:
        print(f"DuckDB {duckdb.__version__}")
        print("layout       | matched rows | row groups | candidate groups")
        for layout, order, expected_candidates in (
            ("by_month", "id", 4),
            ("interleaved", "id % 8192, id", 32),
        ):
            parquet = str(Path(directory) / f"{layout}.parquet")
            rows = db.sql(f"""
                SELECT floor(id / 8192)::INTEGER AS mes, id
                FROM range(65536) AS source(id)
                ORDER BY {order}
            """)
            rows.write_parquet(parquet, row_group_size=2048)

            matching_ids = db.execute("""
                SELECT list(id ORDER BY id) FROM read_parquet(?) WHERE mes = 3
            """, [parquet]).fetchone()[0]
            groups, candidates = db.execute("""
                SELECT count(*),
                    count(*) FILTER (WHERE 3 BETWEEN stats_min_value::INTEGER AND stats_max_value::INTEGER)
                FROM parquet_metadata(?) WHERE path_in_schema = 'mes'
            """, [parquet]).fetchone()
            assert matching_ids == list(range(24576, 32768)), layout
            assert (groups, candidates) == (32, expected_candidates), layout
            print(f"{layout:12} | {len(matching_ids):12} | {groups:10} | {candidates:16}")


if __name__ == "__main__":
    main()
