# DuckDB and Parquet: why does one filter leave 4 or 32 candidate groups?

[Leia em português](README.pt-BR.md)

AWS announced a preview of Amazon Athena powered by DuckDB on December 1, 2026. Here’s a local way to understand what file layout can change before you measure query time or cost. Run the same filter on the same rows, stored in two different orders. [AWS announcement](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-athena-now-powered-by-duckdb/) · [DuckDB announcement](https://duckdb.org/2026/12/01/duckdb-scales)

## Run the experiment

From this directory, install the [pinned dependency](requirements.txt) in a virtual environment and run the [script](check_parquet.py). It generates synthetic data and writes both files to a temporary local directory.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python check_parquet.py
```

The script writes 65,536 rows in 2,048-row Parquet groups. Ordering by `id` keeps the 8,192 rows for each month together. Ordering by `id % 8192, id` interleaves the months. `WHERE mes = 3` returns the same 8,192 IDs from both files.

| File layout | Matched rows | Row groups | Candidate groups |
| --- | ---: | ---: | ---: |
| Grouped by month | 8,192 | 32 | 4 |
| Interleaved months | 8,192 | 32 | 32 |

A group is a candidate when 3 falls between its minimum and maximum month values. Only four groups match that condition in the first file. In the interleaved file, every group has a minimum of 0 and a maximum of 7. DuckDB can use those statistics to skip groups that fall outside the filter. [DuckDB Parquet documentation](https://duckdb.org/docs/data/parquet)

This exercise counts candidates using file metadata. To compare performance in Athena, measure bytes read, time, and cost with representative files and queries. If your queries usually filter by date, inspect these statistics before testing a new file layout.
