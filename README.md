# Tiki_Price_-_Review_Data_Pipeline
# Tiki Price Data Warehouse

> Hệ thống ETL tự động thu thập, lưu trữ và trực quan hóa biến động giá sản phẩm thương mại điện tử từ Tiki.vn, phục vụ mục đích theo dõi xu hướng giá và hỗ trợ ra quyết định.

![Status](https://img.shields.io/badge/status-in%20progress-yellow)
![Python](https://img.shields.io/badge/python-3.10-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Overview

Giá sản phẩm trên các sàn thương mại điện tử biến động liên tục do các chương trình flash sale, khuyến mãi theo mùa, và cạnh tranh giữa các nhà bán. Project này xây dựng một **data pipeline end-to-end** để:

- Tự động thu thập dữ liệu giá và đánh giá sản phẩm từ Tiki.vn theo lịch trình hàng ngày
- Lưu trữ dữ liệu vào một **Data Warehouse** được thiết kế theo mô hình Star Schema
- Trực quan hóa xu hướng giá, hỗ trợ phân tích biến động theo thời gian

Phạm vi hiện tại: crawl dữ liệu từ **1-2 ngành hàng cụ thể** (VD: điện thoại, đồ gia dụng) để đảm bảo tính khả thi trong thời gian thực hiện.

---

## Architecture

```
┌─────────────┐     ┌──────────┐     ┌──────────────┐     ┌───────────┐     ┌──────────────────┐
│  Tiki API   │ --> │ Crawler  │ --> │ Raw Storage  │ --> │ Transform │ --> │  Data Warehouse   │
│ (products,  │     │ (Python) │     │ (JSON/Stage) │     │ (Pandas)  │     │   (PostgreSQL)    │
│  price)     │     └──────────┘     └──────────────┘     └───────────┘     └──────────────────┘
└─────────────┘                                                                      │
                                                                                      ▼
                     ┌───────────────────────────────────────────┐          ┌──────────────┐
                     │  Orchestration: Apache Airflow (daily DAG) │ <------> │  Dashboard   │
                     └───────────────────────────────────────────┘          │  (Metabase)  │
                                                                             └──────────────┘
```

*(Ảnh sơ đồ kiến trúc chi tiết: `docs/images/architecture.png`)*

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10 |
| Crawling | Requests, BeautifulSoup |
| Data Processing | Pandas |
| Orchestration | Apache Airflow |
| Database / Warehouse | PostgreSQL |
| Containerization | Docker, Docker Compose |
| Visualization | Metabase |
| Data Quality (optional) | Great Expectations |

---

## Features

- [ ] Crawl dữ liệu giá, rating, review sản phẩm theo category từ Tiki API
- [ ] Xử lý pagination và retry logic khi request thất bại
- [ ] Data Warehouse thiết kế theo Star Schema
- [ ] ETL pipeline tự động hóa với Airflow (chạy hàng ngày)
- [ ] Data quality validation trước khi load vào warehouse
- [ ] Dashboard trực quan hóa xu hướng giá theo thời gian
- [ ] Đóng gói toàn bộ hệ thống bằng Docker Compose

---

## Data Warehouse Schema

*(Ảnh ERD: `docs/images/erd.png`)*

**Fact table**

`fact_price_history`
| Column | Type | Description |
|---|---|---|
| price_id | SERIAL (PK) | |
| product_id | FK → dim_product | |
| date_id | FK → dim_date | |
| price | NUMERIC | Giá tại thời điểm crawl |
| discount_percent | NUMERIC | |
| rating_snapshot | NUMERIC | Rating trung bình tại thời điểm crawl |

**Dimension tables**

`dim_product`
| Column | Type | Description |
|---|---|---|
| product_id | SERIAL (PK) | |
| name | TEXT | |
| category_id | FK → dim_category | |
| brand | TEXT | |
| seller_id | FK → dim_seller | |

`dim_category` — id, category_name, parent_category

`dim_date` — date_id, full_date, day, month, quarter, year

`dim_seller` — seller_id, seller_name, seller_type

---

## How to Run

### Prerequisites
- Docker & Docker Compose
- Python 3.10+
- Git

### 1. Clone repository
```bash
git clone https://github.com/yourusername/tiki-price-data-warehouse.git
cd tiki-price-data-warehouse
```

### 2. Setup environment
```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Start infrastructure (PostgreSQL + Airflow + Metabase)
```bash
docker-compose up -d
```

### 4. Initialize database schema
```bash
psql -h localhost -U postgres -d tiki_dw -f sql/schema.sql
```

### 5. Run crawler manually (test)
```bash
python crawler/crawl_products.py --category dien-thoai
```

### 6. Trigger Airflow DAG
- Truy cập Airflow UI tại `http://localhost:8080`
- Bật DAG `tiki_etl_pipeline` để chạy tự động theo lịch

### 7. View dashboard
- Truy cập Metabase tại `http://localhost:3000`
- Kết nối tới PostgreSQL (`tiki_dw`) để xem báo cáo

---

## Sample Results

*(Điền sau khi có dữ liệu thật)*

- Số lượng sản phẩm đã crawl: `___`
- Khoảng thời gian theo dõi: `___`
- Insight nổi bật: `___` (VD: "giá điện thoại giảm mạnh nhất vào cuối tháng")

*(Screenshot dashboard: `docs/images/dashboard.png`)*

---

## Project Structure

```
tiki-price-data-warehouse/
├── dags/                   # Airflow DAGs
│   └── tiki_etl_dag.py
├── crawler/                # Scripts crawl dữ liệu từ Tiki API
│   └── crawl_products.py
├── etl/                    # Transform & load scripts
│   ├── transform.py
│   └── load.py
├── sql/                    # DDL scripts, schema
│   └── schema.sql
├── docs/
│   └── images/
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## Challenges & Learnings

*(Điền sau khi làm xong, ví dụ:)*
- Xử lý anti-bot / rate limiting khi crawl số lượng lớn request
- Thiết kế schema sao cho tối ưu cho truy vấn phân tích theo thời gian
- Debug Airflow DAG khi task phụ thuộc lẫn nhau

---

## Future Improvements

- [ ] Mở rộng crawl thêm Shopee/Lazada để so sánh giá đa sàn
- [ ] Chuyển từ batch sang real-time streaming (Kafka)
- [ ] Thêm model dự đoán xu hướng giá (time series forecasting)
- [ ] Thêm alerting khi phát hiện giá giảm bất thường

---

## License

This project is licensed under the MIT License.
