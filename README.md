# Olist E-commerce Data Warehouse

> Data Warehouse theo mô hình Star Schema cho dữ liệu đơn hàng thật của sàn thương mại điện tử
> Olist (Brazil): ETL bằng Python, Airflow chạy hằng ngày, PostgreSQL lưu trữ, Metabase vẽ
> dashboard. Toàn bộ chạy bằng một lệnh Docker Compose.

![Dashboard Metabase](dashboard/screenshots/overview.png)

*Các cột "total_orders" trong ảnh đếm số sản phẩm (dòng của `fact_orders`), không phải số đơn.
Số liệu theo đơn nằm ở mục [Kết quả](#kết-quả).*

## Kết quả

Pipeline nạp 112.650 sản phẩm thuộc 98.666 đơn hàng, đặt từ 09/2016 đến 09/2018, của 95.420
khách hàng. Các câu truy vấn nằm trong [`queries/insights.sql`](queries/insights.sql) và
[`queries/window_functions.sql`](queries/window_functions.sql).

- **Giao trễ làm hỏng đánh giá.** Đơn giao trễ được trung bình 2,27 sao, đơn đúng hạn 4,29 sao.
  Hơn một nửa số đơn trễ (53,8%) bị chấm 1 sao, so với 6,6% của đơn đúng hạn. Đơn trễ chỉ
  chiếm 6,8%.
- **Doanh thu phụ thuộc vào ít người bán.** 10% người bán lớn nhất (310 người) tạo ra 67,6%
  doanh thu.
- **Bán nhiều chưa chắc thu nhiều.** `bed_bath_table` bán được nhiều sản phẩm nhất (11.115),
  nhưng `health_beauty` dẫn đầu doanh thu (9,3%) và `watches_gifts` đứng thứ hai (8,9%).
- **Tháng 11/2017 cao nhất**, hơn 1 triệu BRL, tăng 52,1% so với tháng trước. Đây là tháng có
  Black Friday.
- **Khách ngoài bang São Paulo chờ lâu gấp 1,7 lần:** trung bình 15,3 ngày, so với 8,8 ngày.
- **Rất ít khách quay lại:** chỉ 3,1% mua lần thứ hai, khoảng cách trung vị giữa hai lần mua là 29 ngày.
  Gần 30% số lần mua lại diễn ra trong vòng một ngày, giống tách đơn hơn là quay lại.
- **Ở Rio de Janeiro, ba người bán lớn nhất chiếm 38,2% doanh thu của bang**, ở São Paulo chỉ 7,1%.

Doanh thu là tổng giá sản phẩm (BRL), chưa gồm phí vận chuyển, tính trên mọi trạng thái đơn.

## Kiến trúc

```mermaid
flowchart LR
    CSV["CSV của Olist<br/>data/raw"] --> E["extract.py<br/>đọc, kiểm tra đủ bảng"]
    subgraph AF["Airflow: olist_pipeline_dag, hằng ngày"]
        E --> T["transform.py<br/>làm sạch, dựng dim và fact"]
        T --> L["load.py<br/>1 transaction"]
    end
    L --> DW[("PostgreSQL<br/>star schema")]
    DW --> MB["Metabase<br/>dashboard"]
```

DAG có hai task: `extract` kiểm tra dữ liệu nguồn, rồi `transform_and_load` xử lý và nạp. Hai
bước sau gộp làm một vì DataFrame hơn 100.000 dòng quá nặng để truyền qua XCom.

## Thiết kế Data Warehouse

Mỗi dòng của `fact_orders` là **một sản phẩm trong một đơn hàng**.

```mermaid
erDiagram
    dim_customer ||--o{ fact_orders : customer_key
    dim_product  ||--o{ fact_orders : product_key
    dim_seller   ||--o{ fact_orders : seller_key
    dim_date     ||--o{ fact_orders : "order_date_key, delivered_date_key"
    dim_payment  }o..o{ fact_orders : "order_id, không có khóa ngoại"

    fact_orders {
        int order_item_key PK
        varchar order_id
        int order_item_id
        int customer_key FK
        int product_key FK
        int seller_key FK
        int order_date_key FK
        int delivered_date_key FK
        numeric price
        numeric freight_value
        smallint review_score
        varchar order_status
    }
    dim_customer {
        int customer_key PK
        varchar customer_id
        varchar customer_unique_id
        varchar customer_city
        varchar customer_state
    }
    dim_product {
        int product_key PK
        varchar product_id
        varchar product_category_name_en
    }
    dim_seller {
        int seller_key PK
        varchar seller_id
        varchar seller_state
    }
    dim_date {
        int date_key PK
        date full_date
        int month
        int quarter
        int year
    }
    dim_payment {
        int payment_key PK
        varchar order_id
        varchar payment_type
        int payment_installments
        numeric payment_value
    }
```

Đầy đủ các cột: [`sql/schema.sql`](sql/schema.sql).

- **Surrogate key** (`INT`) thay cho mã 32 ký tự của nguồn: join nhanh hơn, và warehouse không
  phụ thuộc vào định dạng mã của hệ thống gốc.
- **`dim_date` có hai vai trò:** ngày đặt và ngày giao.
- **`dim_payment` không nối thẳng vào fact.** Một đơn có thể có nhiều lần thanh toán và nhiều
  sản phẩm. Join trực tiếp qua `order_id` sẽ nhân tiền lên: 20,3 triệu BRL thay vì 16,0 triệu.
  Phải gộp thanh toán theo đơn trước khi join. Đúng ra đây là một bảng fact thứ hai hơn là một
  dimension.
- **`customer_id` đổi theo từng đơn.** Muốn đếm người thật phải dùng `customer_unique_id`.

## Index

Trong `fact_orders`, `delivered_date_key` từng là khóa ngoại duy nhất chưa có index. Đo trên 112.650 dòng
([`benchmarks/indexes.py`](benchmarks/indexes.py), trung vị 15 lần):

| Truy vấn | Số dòng khớp | Không index | Có index |
|---|---:|---:|---:|
| Đơn giao trong 1 ngày | 245 | 5,7 ms | 0,14 ms |
| Đơn giao trong 1 tháng | 7.419 | 7,2 ms | 2,5 ms |
| Đơn giao trong 1 năm | 63.070 | 11,7 ms | 12,2 ms |
| Đơn giao trong 1 tháng, lọc qua `dim_date` | 7.419 | 13,1 ms | 12,8 ms |
| Xóa 1 ngày khỏi `dim_date` | | 6,2 ms | 0,09 ms |

- **Lọc càng ít dòng, index càng có ích.** Lấy hơn nửa bảng thì đọc thẳng cả bảng rẻ hơn, và Postgres tự
  chọn như vậy dù có index.
- **Lọc qua `dim_date` thì index bị bỏ qua**, vì Postgres coi đọc ngẫu nhiên đắt gấp 4 lần đọc tuần tự. Đặt
  `random_page_cost = 1.1`, hợp với SSD, thì nó dùng index và chỉ còn 3 đến 5 ms.
- **Khóa ngoại cũng cần index.** Xóa một dòng ở dimension thì Postgres phải tìm xem fact còn dòng nào trỏ
  tới không.
- **Ba index bị bỏ** vì trùng với index mà `UNIQUE` tự tạo.

Ở cỡ dữ liệu này mọi câu đều chỉ mất vài mili giây, nên index chưa tạo khác biệt cho người dùng.

## Chạy project

Cần Docker với khoảng 4 GB RAM trống. Các cổng 3000, 5432 và 8080 phải chưa bị dùng.

```bash
git clone https://github.com/minhkoytech/Olist_E-commerce_Data_Warehouse.git
cd Olist_E-commerce_Data_Warehouse
docker compose up -d
```

1. Mở Airflow ở http://localhost:8080 (`admin` / `admin`) và bật `olist_pipeline_dag`. Lượt chạy
   đầu tiên tự bắt đầu và mất khoảng 40 giây.
2. Xem kết quả:

   ```bash
   docker compose exec warehouse-db psql -U admin -d olist_warehouse -f queries/insights.sql
   ```

3. Vẽ dashboard ở Metabase, http://localhost:3000. Khi được hỏi database, chọn PostgreSQL với
   host `warehouse-db`, port `5432`, database `olist_warehouse`, user `admin`, password
   `admin123`.

Xóa tất cả, kể cả dữ liệu: `docker compose down -v`.

Các mật khẩu này chỉ để chạy trên máy cá nhân, và mọi cổng chỉ mở cho `127.0.0.1`. Muốn đổi tài
khoản warehouse, chép `.env.example` thành `.env` rồi sửa **trước** lần `docker compose up` đầu
tiên.

<details>
<summary>Chạy ETL bằng tay, không qua Airflow</summary>

Cần Python 3.12, và `warehouse-db` đang chạy (`docker compose up -d warehouse-db`).

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python etl/load.py              # extract, transform rồi load
```

</details>

## Test

```bash
pip install -r requirements-dev.txt
ruff check . && pytest
```

Test dùng dữ liệu bịa nhỏ, có đủ các trường hợp khó: đơn có hai đánh giá, đơn chưa giao, sản phẩm không
có tên loại. Phần nạp dữ liệu và truy vấn chạy trên PostgreSQL thật khi biến `OLIST_TEST_DB` trỏ tới một
database trống. **Mọi bảng trong database đó sẽ bị xóa và tạo lại**, nên đừng trỏ vào warehouse. GitHub
Actions chạy tất cả sau mỗi lần push.

## Khó khăn và giải pháp

| Khó khăn | Giải pháp |
|---|---|
| DAG chạy hằng ngày nhưng chỉ lần đầu thành công: các lần sau `append` trùng khóa và lỗi `UniqueViolation` | Xóa và nạp lại toàn bộ trong một transaction. Chạy lại bao nhiêu lần cũng ra cùng số dòng; nếu lỗi giữa chừng thì dữ liệu cũ vẫn còn nguyên |
| pandas đọc mã bưu chính thành số, làm mất số 0 ở đầu của 23.995 khách hàng (24%), tất cả ở bang São Paulo | Khai báo kiểu chuỗi cho cột mã bưu chính ngay khi đọc CSV |
| Một đơn có nhiều lần thanh toán, trong khi `fact_orders` có một dòng cho mỗi sản phẩm | Giữ thanh toán ở bảng riêng, gộp theo đơn trước khi join |
| Một đơn có thể có nhiều đánh giá, join vào sẽ nhân số dòng | Chỉ giữ đánh giá mới nhất của mỗi đơn. Ngày đánh giá không có giờ, nên 156 đơn có hai đánh giá cùng ngày phải xét thêm giờ trả lời; bản trước chọn sai điểm của 19 đơn |
| Thiếu một file CSV thì pipeline chỉ cảnh báo rồi chạy tiếp. Vì mỗi lần nạp là thay toàn bộ, đánh giá hoặc thanh toán đang có sẽ bị xóa | Dừng pipeline khi thiếu hoặc không đọc được bất kỳ file nào |
| Tên cột trong `schema.sql` lệch với code Python | Đối chiếu với tên cột gốc của dataset trước khi viết DDL |

## Giới hạn

- **Nạp lại toàn bộ mỗi lần.** Hợp với nguồn là một bộ CSV tĩnh chỉ mất khoảng 40 giây. Nguồn
  lớn hoặc thay đổi liên tục sẽ cần nạp tăng dần (incremental).
- **Dashboard phải chờ trong lúc nạp**, vì `TRUNCATE` khóa bảng.
- **Dimension không lưu lịch sử** (SCD Type 1).

Project tiếp theo của mình giải quyết những điểm này ở quy mô lớn hơn, với dữ liệu streaming,
incremental và SCD Type 2:
[Lakehouse Data Platform](https://github.com/minhkoytech/Lakehouse_Data_Platform).

## Nguồn dữ liệu

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
trên Kaggle, giấy phép [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Các
file CSV gốc có sẵn trong `data/raw/` (khoảng 120 MB), không chỉnh sửa. Pipeline dùng 8 trong 9
file; `olist_geolocation_dataset.csv` chưa dùng tới.

## Tác giả

**Nông Minh Khôi** · [GitHub](https://github.com/minhkoytech) ·
[LinkedIn](https://linkedin.com/in/minhkhoi4805) · minhkhoi4805@gmail.com
