import pandas as pd
from transform import build_fact_orders


def fact_of(raw):
    fact = build_fact_orders(raw["orders"], raw["order_items"], raw["order_reviews"])
    return fact.set_index(["order_id", "order_item_id"])


def test_one_row_per_item_even_with_two_reviews(raw):
    fact = fact_of(raw)
    assert list(fact.index) == [("o1", 1), ("o1", 2), ("o2", 1)]
    assert fact["price"].sum() == 35


def test_the_newest_review_counts(raw):
    assert set(fact_of(raw).loc["o1", "review_score"]) == {5}


def test_an_order_without_a_review_has_no_score(raw):
    """0 sẽ kéo điểm trung bình xuống, dù khách chưa chấm gì."""
    assert pd.isna(fact_of(raw).loc[("o2", 1), "review_score"])


def test_an_order_not_delivered_has_no_delivery_date(raw):
    fact = fact_of(raw)
    assert pd.isna(fact.loc[("o2", 1), "delivered_date_key"])
    assert fact.loc[("o1", 1), "delivered_date_key"] == 20180115
