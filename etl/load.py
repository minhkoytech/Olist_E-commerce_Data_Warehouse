"""
load.py
-------
Nhận dict DataFrame đã transform từ transform.py, insert vào PostgreSQL
theo đúng thứ tự: dimension trước, fact sau (vì fact có FK trỏ tới dimension).

Cần map dim_customer.customer_id -> customer_key trước khi insert fact_orders
(vì fact_orders lưu surrogate key, không lưu thẳng natural key).

Chạy độc lập để test toàn bộ pipeline (extract -> transform -> load):
    python etl/load.py
"""

import os
import logging
import pandas as pd
from sqlalchemy import create_engine

from extract import extract_all, validate_extracted_data
from transform import transform_all

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ----------------------------------------------------------------------------
# Cấu hình kết nối DB — đọc từ biến môi trường, có giá trị mặc định khớp với
# container Docker đã tạo ở bước trước (olist-postgres)
# ----------------------------------------------------------------------------

DB_USER = os.getenv("DB_USER", "admin")
DB_PASSWORD = os.getenv("DB_PASSWORD", "admin123")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "olist_warehouse")

DB_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"


def get_engine():
    """Tạo SQLAlchemy engine để kết nối PostgreSQL."""
    return create_engine(DB_URL)


# ----------------------------------------------------------------------------
# Load từng dimension table (dùng to_sql với if_exists='append')
# ----------------------------------------------------------------------------

def load_dimension(df: pd.DataFrame, table_name: str, engine) -> None:
    """
    Insert 1 DataFrame vào 1 bảng dimension.
    Dùng if_exists='append' vì bảng đã được tạo sẵn bởi schema.sql
    (append thay vì replace để giữ nguyên cấu trúc PRIMARY KEY, INDEX đã tạo).
    """
    try:
        df.to_sql(table_name, engine, if_exists="append", index=False, method="multi", chunksize=1000)
        logger.info(f"Load thành công {len(df)} dòng vào bảng '{table_name}'")
    except Exception as e:
        logger.error(f"Lỗi khi load bảng '{table_name}': {e}")
        raise


# ----------------------------------------------------------------------------
# Map natural key -> surrogate key (đọc lại từ DB sau khi đã insert dimension)
# ----------------------------------------------------------------------------

def get_key_mapping(engine, table_name: str, key_column: str, natural_key_column: str) -> pd.DataFrame:
    """
    Đọc lại bảng dimension vừa insert để lấy mapping:
        natural_key (VD: customer_id) -> surrogate key (VD: customer_key)

    Cần bước này vì fact_orders phải lưu surrogate key (INT) thay vì
    natural key (VARCHAR) để tối ưu join.
    """
    query = f"SELECT {key_column}, {natural_key_column} FROM {table_name}"
    mapping_df = pd.read_sql(query, engine)
    return mapping_df


def map_fact_keys(fact_df: pd.DataFrame, engine) -> pd.DataFrame:
    """
    Join fact_orders với các bảng mapping key để thay natural key
    bằng surrogate key trước khi insert.
    """
    fact = fact_df.copy()

    # --- customer_id -> customer_key ---
    customer_map = get_key_mapping(engine, "dim_customer", "customer_key", "customer_id")
    fact = fact.merge(customer_map, on="customer_id", how="left")

    # --- product_id -> product_key ---
    product_map = get_key_mapping(engine, "dim_product", "product_key", "product_id")
    fact = fact.merge(product_map, on="product_id", how="left")

    # --- seller_id -> seller_key ---
    seller_map = get_key_mapping(engine, "dim_seller", "seller_key", "seller_id")
    fact = fact.merge(seller_map, on="seller_id", how="left")

    missing_customer = fact["customer_key"].isna().sum()
    missing_product = fact["product_key"].isna().sum()
    missing_seller = fact["seller_key"].isna().sum()

    if missing_customer or missing_product or missing_seller:
        logger.warning(
            f"Có bản ghi không map được key: "
            f"customer={missing_customer}, product={missing_product}, seller={missing_seller}"
        )

    return fact[[
        "order_id", "order_item_id",
        "customer_key", "product_key", "seller_key",
        "order_date_key", "delivered_date_key",
        "price", "freight_value", "review_score", "order_status",
        "order_purchase_timestamp", "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]]


# ----------------------------------------------------------------------------
# Orchestration: load toàn bộ theo đúng thứ tự
# ----------------------------------------------------------------------------

def load_all(transformed: dict, engine) -> None:
    """
    Load theo đúng thứ tự bắt buộc:
    1. Dimension tables trước (không phụ thuộc bảng nào khác)
    2. fact_orders sau cùng (cần map surrogate key từ dimension đã load)
    """
    # --- 1. Load dimension tables ---
    load_dimension(transformed["dim_customer"], "dim_customer", engine)
    load_dimension(transformed["dim_product"], "dim_product", engine)
    load_dimension(transformed["dim_seller"], "dim_seller", engine)
    load_dimension(transformed["dim_date"], "dim_date", engine)

    if "dim_payment" in transformed:
        load_dimension(transformed["dim_payment"], "dim_payment", engine)

    # --- 2. Map surrogate key cho fact_orders rồi mới load ---
    logger.info("Đang map surrogate key cho fact_orders...")
    fact_ready = map_fact_keys(transformed["fact_orders"], engine)

    load_dimension(fact_ready, "fact_orders", engine)  # dùng chung hàm vì logic to_sql giống nhau

    logger.info("Hoàn tất load toàn bộ dữ liệu vào Data Warehouse!")


if __name__ == "__main__":
    logger.info("=== BẮT ĐẦU PIPELINE ETL ===")

    # 1. Extract
    raw_data = extract_all()
    if not validate_extracted_data(raw_data):
        raise SystemExit("Thiếu dữ liệu bắt buộc, dừng pipeline.")

    # 2. Transform
    transformed_data = transform_all(raw_data)

    # 3. Load
    engine = get_engine()
    load_all(transformed_data, engine)

    logger.info("=== PIPELINE ETL HOÀN TẤT ===")