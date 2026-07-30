"""
transform.py
------------
Nhận dict DataFrame từ extract.py, thực hiện:
- Clean dữ liệu (xử lý null, duplicate, sai kiểu dữ liệu)
- Build từng dimension table (dim_customer, dim_product, dim_seller, dim_payment)
- Generate dim_date (bảng ngày tháng)
- Build fact_orders (join orders + order_items + reviews)

Trả về dict các DataFrame đã sẵn sàng để load.py insert vào PostgreSQL.

Chạy độc lập để test:
    python etl/transform.py
"""

import logging
import pandas as pd

from extract import extract_all, validate_extracted_data

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------------
# 1. dim_customer
# ----------------------------------------------------------------------------

def build_dim_customer(customers_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build dim_customer từ olist_customers_dataset.csv
    Loại bỏ duplicate theo customer_id (natural key).
    """
    df = customers_df.copy()

    df = df.drop_duplicates(subset=["customer_id"])
    df = df.rename(columns={"customer_city": "customer_city", "customer_state": "customer_state"})

    # Chuẩn hóa: viết hoa city cho đồng nhất (Olist đôi khi lowercase/uppercase lẫn lộn)
    df["customer_city"] = df["customer_city"].str.title()

    logger.info(f"dim_customer: {len(df)} dòng sau khi clean")
    return df[[
        "customer_id", "customer_unique_id",
        "customer_zip_code_prefix", "customer_city", "customer_state"
    ]]


# ----------------------------------------------------------------------------
# 2. dim_product
# ----------------------------------------------------------------------------

def build_dim_product(products_df: pd.DataFrame, category_translation_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build dim_product từ olist_products_dataset.csv, join thêm tên category
    tiếng Anh từ product_category_name_translation.csv.
    """
    df = products_df.copy()

    df = df.drop_duplicates(subset=["product_id"])

    # Join để lấy category tiếng Anh
    df = df.merge(category_translation_df, on="product_category_name", how="left")

    # Xử lý null: category không dịch được thì giữ nguyên tên gốc thay vì để trống
    df["product_category_name_english"] = df["product_category_name_english"].fillna(
        df["product_category_name"]
    )
    df["product_category_name_english"] = df["product_category_name_english"].fillna("unknown")
    df["product_category_name"] = df["product_category_name"].fillna("unknown")

    # Xử lý null cho các trường số (kích thước, cân nặng) — dùng median thay vì 0
    # để tránh làm lệch phân tích (0kg là phi thực tế cho 1 sản phẩm)
    numeric_cols = ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]
    for col in numeric_cols:
        median_val = df[col].median()
        df[col] = df[col].fillna(median_val)

    logger.info(f"dim_product: {len(df)} dòng sau khi clean")
    return df[[
        "product_id", "product_category_name", "product_category_name_english",
        "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"
    ]].rename(columns={"product_category_name_english": "product_category_name_en"})


# ----------------------------------------------------------------------------
# 3. dim_seller
# ----------------------------------------------------------------------------

def build_dim_seller(sellers_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build dim_seller từ olist_sellers_dataset.csv
    """
    df = sellers_df.copy()
    df = df.drop_duplicates(subset=["seller_id"])
    df["seller_city"] = df["seller_city"].str.title()

    logger.info(f"dim_seller: {len(df)} dòng sau khi clean")
    return df[["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"]]


# ----------------------------------------------------------------------------
# 4. dim_payment (aggregate theo order_id)
# ----------------------------------------------------------------------------

def build_dim_payment(order_payments_df: pd.DataFrame) -> pd.DataFrame:
    """
    Giữ nguyên granularity gốc (1 dòng = 1 lần thanh toán) để load vào
    bảng dim_payment riêng, dùng khi cần phân tích chi tiết theo phương thức
    thanh toán / số kỳ trả góp.
    """
    df = order_payments_df.copy()
    df = df.dropna(subset=["order_id"])

    logger.info(f"dim_payment: {len(df)} dòng sau khi clean")
    return df[["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"]]


def aggregate_payment_by_order(order_payments_df: pd.DataFrame) -> pd.DataFrame:
    """
    Tính tổng payment_value theo order_id, dùng để join vào fact_orders
    (vì 1 order có thể có nhiều dòng payment do trả góp).
    """
    agg = (
        order_payments_df.groupby("order_id")
        .agg(total_payment_value=("payment_value", "sum"))
        .reset_index()
    )
    return agg


# ----------------------------------------------------------------------------
# 5. dim_date (generate, không lấy từ nguồn)
# ----------------------------------------------------------------------------

def build_dim_date(orders_df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate bảng ngày tháng phủ toàn bộ khoảng thời gian dataset có dữ liệu,
    dựa vào min/max của order_purchase_timestamp (+ buffer vài ngày để chắc
    chắn phủ luôn ngày giao hàng có thể trễ hơn ngày mua).
    """
    orders_df = orders_df.copy()
    orders_df["order_purchase_timestamp"] = pd.to_datetime(orders_df["order_purchase_timestamp"])

    min_date = orders_df["order_purchase_timestamp"].min().normalize()
    # Buffer 60 ngày để phủ luôn các ngày giao hàng trễ hơn ngày đặt
    max_date = orders_df["order_purchase_timestamp"].max().normalize() + pd.Timedelta(days=60)

    date_range = pd.date_range(start=min_date, end=max_date, freq="D")

    dim_date = pd.DataFrame({"full_date": date_range})
    dim_date["date_key"] = dim_date["full_date"].dt.strftime("%Y%m%d").astype(int)
    dim_date["day"] = dim_date["full_date"].dt.day
    dim_date["month"] = dim_date["full_date"].dt.month
    dim_date["month_name"] = dim_date["full_date"].dt.strftime("%B")
    dim_date["quarter"] = dim_date["full_date"].dt.quarter
    dim_date["year"] = dim_date["full_date"].dt.year
    dim_date["day_of_week"] = dim_date["full_date"].dt.dayofweek  # 0 = Monday (pandas convention)
    dim_date["day_name"] = dim_date["full_date"].dt.strftime("%A")
    dim_date["is_weekend"] = dim_date["day_of_week"].isin([5, 6])

    logger.info(f"dim_date: {len(dim_date)} dòng (từ {min_date.date()} đến {max_date.date()})")
    return dim_date[[
        "date_key", "full_date", "day", "month", "month_name",
        "quarter", "year", "day_of_week", "day_name", "is_weekend"
    ]]


def date_to_key(timestamp: pd.Series) -> pd.Series:
    """Helper: chuyển 1 cột timestamp thành date_key (YYYYMMDD) để join vào dim_date."""
    return pd.to_datetime(timestamp).dt.strftime("%Y%m%d").astype("Int64")  # Int64 để chịu được NaN


# ----------------------------------------------------------------------------
# 6. fact_orders (bảng trung tâm)
# ----------------------------------------------------------------------------

def build_fact_orders(
    orders_df: pd.DataFrame,
    order_items_df: pd.DataFrame,
    order_reviews_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Join order_items + orders + reviews để tạo fact_orders ở granularity
    "1 dòng = 1 sản phẩm trong 1 đơn hàng".

    Lưu ý: 1 order có thể có nhiều review (hiếm khi xảy ra), ở đây lấy
    review gần nhất (theo review_creation_date) để tránh nhân bản dòng fact.
    """
    items = order_items_df.copy()
    orders = orders_df.copy()
    reviews = order_reviews_df.copy()

    # --- Xử lý reviews: nếu 1 order có nhiều review, giữ lại review mới nhất ---
    reviews["review_creation_date"] = pd.to_datetime(reviews["review_creation_date"])
    reviews = reviews.sort_values("review_creation_date").drop_duplicates(
        subset=["order_id"], keep="last"
    )
    reviews_slim = reviews[["order_id", "review_score"]]

    # --- Join order_items với orders (lấy thông tin trạng thái, timestamp) ---
    fact = items.merge(orders, on="order_id", how="left")

    # --- Join thêm review_score (left join vì không phải order nào cũng có review) ---
    fact = fact.merge(reviews_slim, on="order_id", how="left")

    # --- Chuyển timestamp sang datetime đúng kiểu ---
    timestamp_cols = [
        "order_purchase_timestamp", "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]
    for col in timestamp_cols:
        fact[col] = pd.to_datetime(fact[col], errors="coerce")

    # --- Tạo date_key để join vào dim_date ---
    fact["order_date_key"] = date_to_key(fact["order_purchase_timestamp"])
    fact["delivered_date_key"] = date_to_key(fact["order_delivered_customer_date"])

    # --- Xử lý null cho measures ---
    fact["price"] = fact["price"].fillna(0)
    fact["freight_value"] = fact["freight_value"].fillna(0)
    # review_score giữ NULL nếu chưa có review (KHÔNG fill bằng 0, vì 0 không phải
    # là điểm đánh giá hợp lệ trong thang 1-5, để NULL đúng ý nghĩa "chưa đánh giá")

    logger.info(f"fact_orders: {len(fact)} dòng sau khi join")

    return fact[[
        "order_id", "order_item_id", "customer_id", "product_id", "seller_id",
        "order_date_key", "delivered_date_key",
        "price", "freight_value", "review_score", "order_status",
        "order_purchase_timestamp", "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]]


# ----------------------------------------------------------------------------
# Orchestration: chạy toàn bộ transform
# ----------------------------------------------------------------------------

def transform_all(dataframes: dict) -> dict:
    """
    Nhận dict DataFrame thô từ extract_all(), trả về dict DataFrame đã transform,
    sẵn sàng cho load.py insert vào từng bảng tương ứng.
    """
    result = {}

    result["dim_customer"] = build_dim_customer(dataframes["customers"])
    result["dim_product"] = build_dim_product(dataframes["products"], dataframes["category_translation"])
    result["dim_seller"] = build_dim_seller(dataframes["sellers"])
    result["dim_date"] = build_dim_date(dataframes["orders"])

    if "order_payments" in dataframes:
        result["dim_payment"] = build_dim_payment(dataframes["order_payments"])
        result["payment_aggregated"] = aggregate_payment_by_order(dataframes["order_payments"])
    else:
        logger.warning("Không có order_payments, bỏ qua dim_payment")

    reviews_df = dataframes.get("order_reviews", pd.DataFrame(columns=["order_id", "review_score", "review_creation_date"]))
    result["fact_orders"] = build_fact_orders(
        dataframes["orders"], dataframes["order_items"], reviews_df
    )

    return result


if __name__ == "__main__":
    raw_data = extract_all()

    if not validate_extracted_data(raw_data):
        raise SystemExit("Thiếu dữ liệu bắt buộc, dừng transform.")

    transformed = transform_all(raw_data)

    print("\n=== Kết quả transform ===")
    for key, df in transformed.items():
        print(f"- {key}: {len(df)} dòng")
        print(df.head(3), "\n")