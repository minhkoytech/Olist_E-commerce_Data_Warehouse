from transform import build_dim_customer, build_dim_date, build_dim_product


def test_category_names(raw):
    products = build_dim_product(raw["products"], raw["category_translation"]).set_index("product_id")
    names = products["product_category_name_en"].to_dict()
    # Có bản dịch, chưa có bản dịch thì giữ tên gốc, không có tên thì ghi rõ là không biết.
    assert names == {"p1": "health_beauty", "p2": "sem_traducao", "p3": "unknown"}


def test_a_missing_weight_becomes_the_median(raw):
    products = build_dim_product(raw["products"], raw["category_translation"]).set_index("product_id")
    assert products.loc["p3", "product_weight_g"] == 200


def test_customers_keep_the_zero_in_front_of_a_zip_code(raw):
    customers = build_dim_customer(raw["customers"])
    assert list(customers["customer_zip_code_prefix"]) == ["01037", "01037", "20000"]


def test_a_customer_listed_twice_is_kept_once(raw):
    twice = raw["customers"].iloc[[0, 0, 1, 2]]
    assert list(build_dim_customer(twice)["customer_id"]) == ["c1", "c2", "c3"]


def test_every_order_and_delivery_day_is_in_dim_date(raw):
    """Thiếu một ngày thì khóa ngoại chặn cả lần nạp."""
    raw["orders"].loc[0, "order_delivered_customer_date"] = "2018-08-01 12:00:00"  # trễ hơn nửa năm
    days = build_dim_date(raw["orders"])
    assert {20180110, 20180112, 20180801} <= set(days["date_key"])
    assert days["date_key"].is_unique


def test_weekends(raw):
    days = build_dim_date(raw["orders"]).set_index("date_key")
    assert days.loc[20180113, ["day_name", "is_weekend"]].tolist() == ["Saturday", True]
    assert not days.loc[20180112, "is_weekend"]
