"""Đo index bằng EXPLAIN ANALYZE, có và không có index, rồi trả database về như cũ.

    python benchmarks/indexes.py      # đọc cùng .env với etl/load.py

Mỗi câu chạy 15 lần sau 3 lần bỏ đi, lấy trung vị. Mọi thay đổi nằm trong transaction và bị rollback.
"""

import json
import sys
from pathlib import Path
from statistics import median

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).parent.parent / "etl"))
from load import get_engine  # noqa: E402

NAME = "idx_fact_orders_delivered_date_key"
QUERIES = {
    "giao trong 1 ngày": "SELECT SUM(price) FROM fact_orders WHERE delivered_date_key = 20180115",
    "giao trong 1 tháng": "SELECT SUM(price) FROM fact_orders WHERE delivered_date_key BETWEEN 20180101 AND 20180131",
    "giao trong 1 năm": "SELECT SUM(price) FROM fact_orders WHERE delivered_date_key BETWEEN 20180101 AND 20181231",
    "tháng 1/2018, lọc qua dim_date": """
        SELECT SUM(f.price) FROM fact_orders f JOIN dim_date d ON d.date_key = f.delivered_date_key
        WHERE d.year = 2018 AND d.month = 1""",
    "xóa 1 ngày khỏi dim_date": "DELETE FROM dim_date WHERE full_date = DATE '2016-09-10'",
}


def nodes(plan: dict) -> list[str]:
    found = [plan["Node Type"]] if "Scan" in plan["Node Type"] else []
    return found + [name for child in plan.get("Plans", []) for name in nodes(child)]


def explain(connection, query: str) -> tuple[float, str]:
    """(mili giây, cách Postgres đọc bảng)"""
    times = []
    for _ in range(18):
        with connection.begin_nested() as savepoint:
            answer = connection.execute(text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}")).scalar()
            savepoint.rollback()
        result = (answer if isinstance(answer, list) else json.loads(answer))[0]
        times.append(result["Execution Time"])
    return median(times[3:]), " + ".join(nodes(result["Plan"]))


def main() -> None:
    with get_engine().connect() as connection, connection.begin() as transaction:
        connection.execute(text(f"DROP INDEX IF EXISTS {NAME}"))
        connection.execute(text("ANALYZE fact_orders, dim_date"))
        before = {name: explain(connection, query) for name, query in QUERIES.items()}
        connection.execute(text(f"CREATE INDEX {NAME} ON fact_orders(delivered_date_key)"))
        connection.execute(text("ANALYZE fact_orders, dim_date"))
        for name, query in QUERIES.items():
            (slow, old), (fast, new) = before[name], explain(connection, query)
            print(f"{name}: {slow:.2f} ms ({old}) -> {fast:.2f} ms ({new})")
        # Mặc định Postgres coi đọc ngẫu nhiên đắt gấp 4 lần đọc tuần tự, như với đĩa quay.
        connection.execute(text("SET LOCAL random_page_cost = 1.1"))
        joined = "tháng 1/2018, lọc qua dim_date"
        took, how = explain(connection, QUERIES[joined])
        print(f"{joined}, random_page_cost = 1.1: {took:.2f} ms ({how})")
        size = connection.execute(text(f"SELECT pg_size_pretty(pg_relation_size('{NAME}'))")).scalar()
        print(f"index: {size}")
        transaction.rollback()


if __name__ == "__main__":
    main()
