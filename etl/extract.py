"""
extract.py
----------
Đọc toàn bộ file CSV raw của dataset Olist từ thư mục data/raw/
và trả về dưới dạng dict các DataFrame, để transform.py xử lý tiếp.

Chạy độc lập để test:
    python etl/extract.py
"""

import logging
import os

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Đường dẫn tới thư mục chứa data raw (điều chỉnh nếu bạn đặt khác)
RAW_DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")

# Danh sách file cần đọc, map với tên "key" dễ dùng trong code
FILES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}


# Mã bưu chính là mã số, không phải con số: để pandas tự đoán kiểu thì "01037" thành 1037,
# mất số 0 ở đầu (24% khách hàng, toàn bộ khu vực São Paulo)
ZIP_COLUMNS = {
    "customers": {"customer_zip_code_prefix": str},
    "sellers": {"seller_zip_code_prefix": str},
}


def extract_all() -> dict:
    """
    Đọc toàn bộ file CSV trong FILES, trả về dict:
        { "orders": DataFrame, "order_items": DataFrame, ... }

    Nếu 1 file không tồn tại, log cảnh báo và bỏ qua (không crash toàn bộ),
    để dễ debug xem thiếu file nào.
    """
    dataframes = {}

    for key, filename in FILES.items():
        filepath = os.path.join(RAW_DATA_DIR, filename)

        if not os.path.exists(filepath):
            logger.warning(f"Không tìm thấy file: {filepath} — bỏ qua '{key}'")
            continue

        try:
            df = pd.read_csv(filepath, dtype=ZIP_COLUMNS.get(key))
            dataframes[key] = df
            logger.info(f"Đọc '{key}' thành công: {df.shape[0]} dòng, {df.shape[1]} cột")
        except Exception as e:
            logger.error(f"Lỗi khi đọc file {filename}: {e}")

    return dataframes


def validate_extracted_data(dataframes: dict) -> bool:
    """
    Kiểm tra nhanh xem các bảng quan trọng nhất đã có đủ chưa
    (orders, order_items là 2 bảng bắt buộc phải có để build fact_orders).

    Returns:
        True nếu đủ dữ liệu tối thiểu để chạy transform, False nếu thiếu.
    """
    required_keys = ["orders", "order_items", "customers", "products", "sellers"]
    missing = [k for k in required_keys if k not in dataframes]

    if missing:
        logger.error(f"Thiếu các bảng bắt buộc: {missing}. Kiểm tra lại thư mục data/raw/")
        return False

    logger.info("Đã có đủ các bảng bắt buộc để tiếp tục transform.")
    return True


if __name__ == "__main__":
    logger.info(f"Đang đọc dữ liệu từ: {os.path.abspath(RAW_DATA_DIR)}")

    dfs = extract_all()

    print("\n=== Tổng hợp các bảng đã đọc được ===")
    for key, df in dfs.items():
        print(f"- {key}: {df.shape[0]} dòng x {df.shape[1]} cột")
        print(f"  Cột: {list(df.columns)}\n")

    is_valid = validate_extracted_data(dfs)
    print(f"\nDữ liệu đủ để chạy transform tiếp theo: {is_valid}")