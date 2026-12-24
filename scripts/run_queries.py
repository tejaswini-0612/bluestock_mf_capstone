"""Run every query in sql/queries.sql and save the results to sql/query_results.md."""
import re
import sqlite3

import pandas as pd

from config import DB_PATH, SQL_DIR


def load_queries() -> list[tuple[str, str]]:
    """Return [(title, sql)] from queries.sql, split on the '-- Qn.' headers."""
    text = (SQL_DIR / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- (Q\d+\. .+)$", text, flags=re.M)[1:]
    return [(t.strip(), q.strip()) for t, q in zip(parts[::2], parts[1::2])]


def to_markdown(df: pd.DataFrame) -> str:
    """Small markdown table writer, so no extra dependency is needed."""
    rows = [df.columns, ["---"] * df.shape[1], *df.astype(object).where(df.notna(), "").to_numpy()]
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows)


def main() -> None:
    out = ["# Query results\n"]
    con = sqlite3.connect(DB_PATH)
    try:
        for title, sql in load_queries():
            df = pd.read_sql(sql, con)
            out.append(f"## {title}\n\n{to_markdown(df)}\n")
            print(f"{title}: {len(df)} rows")
    finally:
        con.close()
    (SQL_DIR / "query_results.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
