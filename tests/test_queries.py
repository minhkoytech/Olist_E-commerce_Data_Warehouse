"""Chạy các file trong queries/ trên dữ liệu bịa, để sửa bảng mà quên sửa truy vấn thì biết ngay."""

from decimal import Decimal
from pathlib import Path

import pytest
from load import load_all
from sqlalchemy import text
from test_load import ADDRESS, engine  # noqa: F401
from transform import transform_all

pytestmark = pytest.mark.skipif(not ADDRESS, reason="chưa đặt OLIST_TEST_DB")
QUERIES = Path(__file__).parent.parent / "queries"


def results(engine, name):  # noqa: F811
    """Kết quả từng câu trong file. Dòng \\echo là lệnh của psql, không phải SQL."""
    lines = (QUERIES / name).read_text(encoding="utf-8").splitlines()
    statements = "\n".join(line.split("--")[0] for line in lines if not line.startswith("\\")).split(";")
    with engine.connect() as connection:
        return [[tuple(r) for r in connection.execute(text(s))] for s in statements if s.strip()]


def test_insights_run(engine, raw):  # noqa: F811
    load_all(transform_all(raw), engine)
    totals = results(engine, "insights.sql")[0][0]
    assert totals[:3] == (3, 2, 1)  # 3 sản phẩm, 2 đơn, 1 người thật với hai customer_id


def test_window_functions(engine, raw):  # noqa: F811
    load_all(transform_all(raw), engine)
    sellers, repeat, monthly = results(engine, "window_functions.sql")
    assert [(row[0], row[1], row[2]) for row in sellers] == [("SP", 1, "s1"), ("RJ", 1, "s2")]
    # u1 mua hai đơn cách nhau 25 giờ. Đơn đầu có hai sản phẩm nhưng chỉ là một lần mua.
    assert repeat == [(1, 1, Decimal("100.0"), Decimal("1.0"), Decimal("0.0"))]
    assert monthly == [(2018, 1, 35, 35, 35)]
