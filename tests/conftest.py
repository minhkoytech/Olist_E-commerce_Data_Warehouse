"""Dữ liệu tự bịa, nhỏ, có đủ các trường hợp khó của dữ liệu thật."""

import pandas as pd
import pytest


@pytest.fixture
def raw():
    """Cùng cấu trúc với kết quả của extract_all()."""
    orders = pd.DataFrame(
        [
            ("o1", "c1", "delivered", "2018-01-10 09:00:00", "2018-01-15 12:00:00", "2018-01-20 00:00:00"),
            ("o2", "c2", "shipped", "2018-01-11 10:00:00", None, "2018-01-25 00:00:00"),
            ("o3", "c3", "canceled", "2018-01-12 11:00:00", None, "2018-01-25 00:00:00"),
        ],
        columns=[
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    )
    items = pd.DataFrame(
        [("o1", 1, "p1", "s1", 10.0, 1.0), ("o1", 2, "p2", "s1", 20.0, 2.0), ("o2", 1, "p3", "s2", 5.0, None)],
        columns=["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"],
    )
    # o1 được chấm hai lần, o2 chưa có đánh giá.
    reviews = pd.DataFrame(
        [
            ("o1", 5, "2018-01-20 00:00:00", "2018-01-21 08:00:00"),
            ("o1", 1, "2018-01-16 00:00:00", "2018-01-30 08:00:00"),
        ],
        columns=["order_id", "review_score", "review_creation_date", "review_answer_timestamp"],
    )
    payments = pd.DataFrame(
        [("o1", 1, "credit_card", 3, 30.0), ("o1", 2, "voucher", 1, 3.0), ("o2", 1, "boleto", 1, 5.0)],
        columns=["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
    )
    customers = pd.DataFrame(
        [
            ("c1", "u1", "01037", "sao paulo", "SP"),
            ("c2", "u1", "01037", "sao paulo", "SP"),
            ("c3", "u2", "20000", "rio", "RJ"),
        ],
        columns=[
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ],
    )
    products = pd.DataFrame(
        [
            ("p1", "beleza", 100.0, 1.0, 1.0, 1.0),
            ("p2", "sem_traducao", 300.0, 3.0, 3.0, 3.0),
            ("p3", None, None, None, None, None),
        ],
        columns=[
            "product_id",
            "product_category_name",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
    )
    sellers = pd.DataFrame(
        [("s1", "01000", "sao paulo", "SP"), ("s2", "20000", "rio", "RJ")],
        columns=["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
    )
    translation = pd.DataFrame(
        [("beleza", "health_beauty")], columns=["product_category_name", "product_category_name_english"]
    )
    return {
        "orders": orders,
        "order_items": items,
        "order_reviews": reviews,
        "order_payments": payments,
        "customers": customers,
        "products": products,
        "sellers": sellers,
        "category_translation": translation,
    }
