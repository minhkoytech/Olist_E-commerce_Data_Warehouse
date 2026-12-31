"""Cần một database trống, chỉ dùng cho test: OLIST_TEST_DB=postgresql+psycopg2://user:password@host/db

schema.sql xóa rồi tạo lại mọi bảng trong database đó.
"""

import os
from pathlib import Path

import pytest
from load import load_all
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from transform import transform_all

ADDRESS = os.getenv("OLIST_TEST_DB")
SCHEMA = Path(__file__).parent.parent / "sql" / "schema.sql"

pytestmark = pytest.mark.skipif(not ADDRESS, reason="chưa đặt OLIST_TEST_DB")


@pytest.fixture
def engine():
    engine = create_engine(ADDRESS)
    with engine.begin() as connection:
        connection.connection.cursor().execute(SCHEMA.read_text(encoding="utf-8"))
    yield engine
    engine.dispose()


def rows(engine, query):
    with engine.connect() as connection:
        return [tuple(row) for row in connection.execute(text(query))]


def test_the_fact_points_to_the_right_dimensions(engine, raw):
    load_all(transform_all(raw), engine)
    query = """
        SELECT f.order_id, f.order_item_id, c.customer_id, p.product_id, s.seller_id, bought.full_date::text,
               delivered.full_date::text
        FROM fact_orders f
        JOIN dim_customer c USING (customer_key)
        JOIN dim_product p USING (product_key)
        JOIN dim_seller s USING (seller_key)
        JOIN dim_date bought ON bought.date_key = f.order_date_key
        LEFT JOIN dim_date delivered ON delivered.date_key = f.delivered_date_key
        ORDER BY 1, 2
    """
    assert rows(engine, query) == [
        ("o1", 1, "c1", "p1", "s1", "2018-01-10", "2018-01-15"),
        ("o1", 2, "c1", "p2", "s1", "2018-01-10", "2018-01-15"),
        ("o2", 1, "c2", "p3", "s2", "2018-01-11", None),
    ]


def test_loading_twice_gives_the_same_rows(engine, raw):
    counts = """
        SELECT (SELECT COUNT(*) FROM fact_orders), (SELECT COUNT(*) FROM dim_payment), MAX(customer_key)
        FROM dim_customer
    """
    load_all(transform_all(raw), engine)
    first = rows(engine, counts)
    load_all(transform_all(raw), engine)
    assert rows(engine, counts) == first == [(3, 3, 3)]


def test_a_load_that_fails_halfway_keeps_the_old_data(engine, raw):
    load_all(transform_all(raw), engine)
    broken = transform_all(raw)
    broken["fact_orders"]["order_date_key"] = 19000101  # không có trong dim_date
    with pytest.raises(IntegrityError):
        load_all(broken, engine)
    assert rows(engine, "SELECT COUNT(*), COUNT(review_score) FROM fact_orders") == [(3, 2)]


def test_joining_payments_without_grouping_them_multiplies_money(engine, raw):
    """Lý do dim_payment không có khóa ngoại: o1 có 2 sản phẩm và 2 lần thanh toán."""
    load_all(transform_all(raw), engine)
    joined = "SELECT SUM(payment_value) FROM fact_orders JOIN dim_payment USING (order_id)"
    assert rows(engine, joined)[0][0] == 71
    assert rows(engine, "SELECT SUM(payment_value) FROM dim_payment")[0][0] == 38


def test_every_foreign_key_has_an_index(engine):
    """Postgres tự tạo index cho khóa chính và UNIQUE, nhưng không cho khóa ngoại."""
    query = """
        SELECT attname FROM pg_constraint c JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
        WHERE contype = 'f' AND NOT EXISTS (
            SELECT FROM pg_index i WHERE i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1]
        )
    """
    assert rows(engine, query) == []


def test_no_two_indexes_cover_the_same_columns(engine):
    query = "SELECT indrelid::regclass, indkey::text FROM pg_index WHERE indrelid::regclass::text ~ '^(dim|fact)_'"
    found = rows(engine, query)
    assert len(found) == len(set(found))


def test_the_database_refuses_a_repeated_item(engine, raw):
    transformed = transform_all(raw)
    fact = transformed["fact_orders"]
    transformed["fact_orders"] = fact.iloc[[0, 0, 1, 2]]
    with pytest.raises(IntegrityError, match="order_item_id"):
        load_all(transformed, engine)
