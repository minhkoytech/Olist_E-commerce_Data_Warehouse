# Olist E-commerce Data Warehouse

> Thiết kế và triển khai Data Warehouse cho hệ thống phân tích đơn hàng thương mại điện tử, sử dụng dữ liệu thật từ sàn Olist (Brazil). Xây dựng pipeline ETL tự động, orchestrate bằng Airflow, containerize bằng Docker.

![architecture](docs/architecture.png)

---

## Mục lục
- [Giới thiệu](#-giới-thiệu)
- [Kiến trúc hệ thống](#-kiến-trúc-hệ-thống)
- [Nguồn dữ liệu](#-nguồn-dữ-liệu)
- [Thiết kế Data Warehouse](#-thiết-kế-data-warehouse)
- [Công nghệ sử dụng](#-công-nghệ-sử-dụng)
- [Cài đặt & Chạy project](#-cài-đặt--chạy-project)
- [Kết quả & Dashboard](#-kết-quả--dashboard)
- [Khó khăn & Giải pháp](#-khó-khăn--giải-pháp)
- [Hướng phát triển tiếp theo](#-hướng-phát-triển-tiếp-theo)
- [Tác giả](#-tác-giả)

---

## Giới thiệu

**Bối cảnh:** Các doanh nghiệp thương mại điện tử cần một hệ thống lưu trữ và phân tích dữ liệu tập trung để theo dõi đơn hàng, doanh thu, hành vi khách hàng, và hiệu suất người bán theo thời gian.

**Mục tiêu project:**
- Xây dựng Data Warehouse theo mô hình Star Schema từ dữ liệu giao dịch e-commerce thực tế
- Tự động hóa quy trình ETL (Extract - Transform - Load) bằng Airflow
- Trực quan hóa insight kinh doanh qua dashboard

**Phạm vi:** Dữ liệu đơn hàng, sản phẩm, khách hàng, thanh toán và đánh giá từ sàn Olist (~100k đơn hàng, giai đoạn 2016-2018).

---

## Kiến trúc hệ thống

```
[Raw CSV - Olist Dataset]
        ↓
[Extract - Python/Pandas]
        ↓
[Transform - Clean, chuẩn hóa, join]
        ↓
[Load - PostgreSQL Data Warehouse]
        ↓
[Orchestration - Apache Airflow]
        ↓
[Visualization - Metabase / Power BI]
```

Toàn bộ hệ thống được containerize bằng **Docker Compose**, chạy đồng thời PostgreSQL, Airflow, và Metabase.

---

## Nguồn dữ liệu

**Dataset:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (Kaggle)

Bao gồm 9 bảng dữ liệu liên kết với nhau:

| File | Mô tả |
|---|---|
| `olist_orders_dataset.csv` | Thông tin đơn hàng, trạng thái, thời gian giao hàng |
| `olist_order_items_dataset.csv` | Chi tiết sản phẩm trong từng đơn hàng, giá, phí ship |
| `olist_order_payments_dataset.csv` | Thông tin thanh toán |
| `olist_order_reviews_dataset.csv` | Đánh giá của khách hàng |
| `olist_customers_dataset.csv` | Thông tin khách hàng |
| `olist_products_dataset.csv` | Thông tin sản phẩm |
| `olist_sellers_dataset.csv` | Thông tin người bán |
| `olist_geolocation_dataset.csv` | Dữ liệu vị trí địa lý |
| `product_category_name_translation.csv` | Dịch tên category sang tiếng Anh |

> Dataset không được đính kèm trong repo do dung lượng lớn. Tải về từ link trên và giải nén vào thư mục `data/raw/` trước khi chạy pipeline.

---

## Thiết kế Data Warehouse

### Mô hình: Star Schema

**Fact table:**
- `fact_orders` — order_id, customer_id, product_id, seller_id, price, freight_value, payment_value, review_score, order_date...

**Dimension tables:**
- `dim_customer` — thông tin khách hàng, vị trí
- `dim_product` — thông tin sản phẩm, category
- `dim_seller` — thông tin người bán
- `dim_date` — ngày, tháng, quý, năm (hỗ trợ phân tích theo thời gian)
- `dim_payment` — phương thức thanh toán

### ERD

![erd](sql/erd.png)

Chi tiết DDL: [`sql/schema.sql`](sql/schema.sql)

---

## Công nghệ sử dụng

| Thành phần | Công nghệ |
|---|---|
| Ngôn ngữ | Python 3.x |
| Xử lý dữ liệu | Pandas |
| Database | PostgreSQL |
| Orchestration | Apache Airflow |
| Containerization | Docker, Docker Compose |
| Visualization | Metabase |

---

## Cài đặt & Chạy project

### 1. Clone repo
```bash
git clone https://github.com/<username>/olist-ecommerce-data-warehouse.git
cd olist-ecommerce-data-warehouse
```

### 2. Tải dataset
Tải dataset từ [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), giải nén và copy các file CSV vào `data/raw/`

### 3. Cài đặt môi trường
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Tạo file cấu hình
```bash
cp .env.example .env
# chỉnh sửa .env với thông tin DB của bạn
```

### 5. Khởi chạy toàn bộ hệ thống bằng Docker
```bash
docker-compose up -d
```

### 6. Chạy ETL thủ công (nếu không dùng Airflow)
```bash
python etl/extract.py
python etl/transform.py
python etl/load.py
```

### 7. Truy cập các dịch vụ
- Airflow UI: `http://localhost:8080`
- Metabase: `http://localhost:3000`
- PostgreSQL: `localhost:5432`

---

##  Kết quả & Dashboard

- Đã xử lý và load thành công **112,650 bản ghi đơn hàng** vào Data Warehouse
- Dữ liệu trải dài từ **09/2016 đến 12/2018**, bao gồm 99,441 khách hàng, 32,951 sản phẩm, 3,095 người bán

**Insight nổi bật:**
- [Điền insight bạn thấy từ biểu đồ, VD: "Doanh thu tăng mạnh nhất vào quý 4/2017"]
- [VD: "Category X có số lượng đơn hàng cao nhất"]
- [VD: "Đơn hàng giao trễ có review score trung bình thấp hơn X điểm so với đúng hạn"]

![dashboard](dashboard/screenshots/overview.png)

##  Khó khăn & Giải pháp

| Khó khăn | Giải pháp |
|---|---|
| Tên cột trong `schema.sql` lệch với tên cột thực tế trong code Python (VD: `order_delivered_timestamp` vs `order_delivered_customer_date`) | Đối chiếu lại đúng tên cột gốc từ dataset trước khi viết DDL, sửa schema cho khớp |
| Máy có nhiều phiên bản Python (3.11 và 3.12) gây lỗi `ModuleNotFoundError` dù đã cài thư viện | Luôn cài đặt và chạy bằng đúng 1 đường dẫn Python cố định (`& "C:\Program Files\Python312\python.exe"`) |
| 1 order có thể có nhiều lần thanh toán (trả góp) trong khi `fact_orders` ở granularity order_item | Tách riêng `dim_payment` (chi tiết từng lần) và tổng hợp `payment_aggregated` (theo order_id) để linh hoạt khi phân tích |

---

## Hướng phát triển tiếp theo

- Mở rộng crawl thêm dữ liệu real-time từ sàn TMĐT Việt Nam (Tiki, Shopee)
- Chuyển từ batch sang streaming pipeline (Kafka)
- Thêm model dự đoán doanh thu / churn khách hàng

---

## Tác giả

**[Tên bạn]**
- Email: ...
- LinkedIn: ...
- Portfolio: ...
