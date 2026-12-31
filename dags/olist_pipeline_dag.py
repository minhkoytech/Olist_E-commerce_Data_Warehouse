"""
olist_pipeline_dag.py
----------------------
Airflow DAG orchestrate pipeline ETL cho Olist Data Warehouse:
    extract -> transform -> load

Chạy theo lịch hàng ngày (có thể chỉnh sửa `schedule_interval` tùy nhu cầu).
Mỗi bước là 1 PythonOperator riêng, giúp:
- Xem log riêng cho từng bước trên Airflow UI
- Nếu 1 bước lỗi, không cần chạy lại từ đầu (Airflow hỗ trợ retry từng task)

Lưu ý quan trọng: file này được mount vào /opt/airflow/dags/ trong container
Airflow (xem docker-compose.yml). Thư mục etl/ cũng được mount vào
/opt/airflow/dags/etl/ để import được các module extract, transform, load.
"""

import os
import sys
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

# ----------------------------------------------------------------------------
# Đảm bảo import được các module trong etl/ (đã mount vào cùng thư mục dags/)
# ----------------------------------------------------------------------------
ETL_DIR = os.path.join(os.path.dirname(__file__), "etl")
if ETL_DIR not in sys.path:
    sys.path.insert(0, ETL_DIR)

# ----------------------------------------------------------------------------
# Map biến môi trường: docker-compose.yml định nghĩa WAREHOUSE_DB_*,
# nhưng load.py đọc DB_* (khớp với .env.example dùng khi chạy local).
# Set lại ở đây để 1 bộ code load.py dùng được cả 2 môi trường
# (chạy tay trên máy Windows local VÀ chạy trong Airflow container).
# ----------------------------------------------------------------------------
os.environ.setdefault("DB_HOST", os.getenv("WAREHOUSE_DB_HOST", "warehouse-db"))
os.environ.setdefault("DB_PORT", os.getenv("WAREHOUSE_DB_PORT", "5432"))
os.environ.setdefault("DB_NAME", os.getenv("WAREHOUSE_DB_NAME", "olist_warehouse"))
os.environ.setdefault("DB_USER", os.getenv("WAREHOUSE_DB_USER", "admin"))
os.environ.setdefault("DB_PASSWORD", os.getenv("WAREHOUSE_DB_PASSWORD", "admin123"))


# ----------------------------------------------------------------------------
# Các hàm task — import trễ (trong function) thay vì đầu file, để tránh lỗi
# import khi Airflow parse DAG lúc chưa có đủ dependency/network sẵn sàng.
# ----------------------------------------------------------------------------

def run_extract(**context):
    """Task 1: Extract - đọc toàn bộ CSV raw, đẩy kết quả qua XCom để transform dùng lại."""
    from extract import extract_all, validate_extracted_data

    dataframes = extract_all()

    if not validate_extracted_data(dataframes):
        raise ValueError("Thiếu dữ liệu bắt buộc, dừng pipeline tại bước extract.")

    # Không đẩy DataFrame qua XCom (quá nặng), chỉ cần validate ở đây.
    # transform_and_load sẽ tự extract lại (dữ liệu đọc từ CSV rất nhanh, không tốn kém).
    context["ti"].xcom_push(key="extract_status", value="success")


def run_transform_and_load(**context):
    """
    Task 2: Transform + Load gộp chung 1 task.

    Lý do gộp: DataFrame sau transform khá nặng (100k+ dòng), không nên đẩy
    qua XCom giữa các task (XCom chỉ phù hợp cho dữ liệu nhỏ như string/số).
    Thay vào đó, task này tự extract lại rồi transform + load luôn trong
    cùng 1 process, tránh chi phí serialize/deserialize DataFrame lớn.
    """
    from extract import extract_all
    from load import get_engine, load_all
    from transform import transform_all

    raw_data = extract_all()
    transformed_data = transform_all(raw_data)

    engine = get_engine()
    load_all(transformed_data, engine)


# ----------------------------------------------------------------------------
# Định nghĩa DAG
# ----------------------------------------------------------------------------

default_args = {
    "owner": "data-engineer",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="olist_pipeline_dag",
    description="ETL pipeline: extract -> transform -> load dữ liệu Olist vào Data Warehouse",
    default_args=default_args,
    start_date=datetime(2024, 1, 1),
    schedule_interval="@daily",   # chạy mỗi ngày 1 lần; đổi thành None nếu chỉ muốn chạy thủ công
    catchup=False,                # không backfill các ngày trong quá khứ
    max_active_runs=1,            # mỗi lần chạy nạp lại toàn bộ warehouse, nên không chạy chồng
    tags=["olist", "etl", "data-warehouse"],
) as dag:

    extract_task = PythonOperator(
        task_id="extract",
        python_callable=run_extract,
    )

    transform_load_task = PythonOperator(
        task_id="transform_and_load",
        python_callable=run_transform_and_load,
    )

    # Thứ tự chạy: extract xong mới tới transform_and_load
    extract_task >> transform_load_task