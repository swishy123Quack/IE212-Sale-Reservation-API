# IE212-Sale-Reservation-API

## Cài đặt (Windows, PowerShell)

Cần Python 3.14. Chạy trong thư mục gốc của repo:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Mở http://127.0.0.1:8000/.

Nếu PowerShell chặn `Activate.ps1`, bỏ qua bước đó và thay `python` bằng `.\.venv\Scripts\python.exe` trong các lệnh sau.

## Quy ước

- Không commit `.venv/` hay `venv/`: môi trường ảo chứa đường dẫn riêng của từng máy.
- Thêm thư viện mới thì ghi tên và phiên bản vào `requirements.txt` rồi commit file đó.
- Sau khi pull, chạy lại `python -m pip install -r requirements.txt` nếu file này thay đổi.

# Shop API -- Hệ thống quản lý cửa hàng trực tuyến

Dự án xây dựng API quản lý cửa hàng trực tuyến bằng Django và Django
REST Framework, bao gồm quản lý sản phẩm, danh mục, chương trình khuyến
mãi, mã giảm giá, đơn hàng, thanh toán giả lập và đánh giá sản phẩm.

## 1. Tổng quan dự án

Luồng hoạt động chính của hệ thống:

1.  Người dùng đăng nhập và xem danh mục, sản phẩm.
2.  Sản phẩm có thể tham gia các chương trình khuyến mãi trong một
    khoảng thời gian nhất định.
3.  Người dùng có thể áp dụng mã giảm giá hợp lệ khi tạo đơn hàng.
4.  Hệ thống tự tính giá, mức giảm giá, tổng tiền và giữ tồn kho cho đơn
    hàng.
5.  Đơn hàng được tạo ở trạng thái chờ thanh toán và có thời hạn thanh
    toán.
6.  Sau khi thanh toán thành công, đơn hàng được xác nhận.
7.  Người mua có thể đánh giá sản phẩm trong đơn đã xác nhận.

## 2. Cấu trúc cơ sở dữ liệu

### 2.1. `User` -- Người dùng

Model `shop.User` kế thừa `AbstractUser` của Django, lưu thông tin tài
khoản và mật khẩu đã được băm.

| Trường | Mô tả |
| --- | --- |
| `role` | Vai trò: `CUSTOMER` (mặc định) hoặc `SELLER`. |

Quản trị viên được xác định bằng trường `is_staff` có sẵn của Django.
Người dùng có thể sở hữu mã giảm giá cá nhân và tạo nhiều đơn hàng;
người bán sở hữu các sản phẩm của mình.

### 2.2. `Category` -- Danh mục sản phẩm

Dùng để phân loại sản phẩm.

| Trường | Mô tả |
| --- | --- |
| `name` | Tên danh mục. |
| `description` | Mô tả danh mục, không bắt buộc. |


Một danh mục có thể chứa nhiều sản phẩm.

### 2.3. `Product` -- Sản phẩm

Lưu thông tin sản phẩm và số lượng tồn kho.

| Trường | Mô tả |
| --- | --- |
| `name` | Tên sản phẩm. |
| `description` | Mô tả sản phẩm, không bắt buộc. |
| `seller` | Người bán, có thể `NULL`. |
| `price` | Giá bán thông thường, lớn hơn 0. |
| `stock` | Số lượng tồn kho, không âm. |
| `created_at` | Thời điểm tạo sản phẩm. |
| `category` | Danh mục của sản phẩm. |
| `campaign` | Chương trình khuyến mãi đang tham gia, có thể `NULL`. |
| `sale_price` | Giá khuyến mãi, lớn hơn 0 và thấp hơn `price`; cần có `campaign`. |


Mỗi sản phẩm tham gia tối đa một chương trình tại một thời điểm. Giá
thông thường được sử dụng khi sản phẩm không nằm trong chương trình
khuyến mãi đang diễn ra. Không thể xóa sản phẩm đã có trong đơn hàng
hoặc danh mục còn sản phẩm.

### 2.4. `Campaign` -- Chương trình khuyến mãi

Định nghĩa một chương trình khuyến mãi có thời gian áp dụng cụ thể.

| Trường | Mô tả |
| --- | --- |
| `name` | Tên chương trình. |
| `description` | Mô tả chương trình, không bắt buộc. |
| `start_at` | Thời điểm bắt đầu. |
| `end_at` | Thời điểm kết thúc. |
| `created_at` | Thời điểm tạo chương trình. |

Ràng buộc cơ sở dữ liệu đảm bảo `end_at` phải sau `start_at`.

### 2.5. `Coupon` -- Mã giảm giá

Lưu mã giảm giá dùng chung hoặc mã được cấp riêng cho từng người dùng.

| Trường | Mô tả |
| --- | --- |
| `code` | Mã giảm giá. |
| `user` | Người sở hữu mã cá nhân; `NULL` nghĩa là mã dùng chung. |
| `category` | Danh mục được áp dụng, không bắt buộc. |
| `campaign` | Chương trình được áp dụng, không bắt buộc. |
| `discount_type` | Loại giảm giá: `PERCENTAGE` hoặc `FIXED`. |
| `discount_value` | Tỷ lệ giảm hoặc số tiền giảm cố định. |
| `max_discount` | Số tiền giảm tối đa, không âm. |
| `start_at` | Thời điểm bắt đầu hiệu lực. |
| `end_at` | Thời điểm hết hiệu lực. |
| `usage_limit` | Số lượt sử dụng tối đa. |
| `used_count` | Số lượt đã sử dụng thành công. |
| `created_at` | Thời điểm tạo mã. |


Quy tắc áp dụng mã:

- Mã có thể là mã dùng chung (`user = NULL`) hoặc mã cá nhân.
- Khi tìm mã, hệ thống ưu tiên mã cá nhân của người dùng; nếu không có
    thì mới tìm mã dùng chung.
- Mã có thể giới hạn theo danh mục, chương trình khuyến mãi hoặc đồng
    thời cả hai. Nếu có cả hai điều kiện, sản phẩm phải thỏa mãn cả hai.
- Mã có hiệu lực từ `start_at` (bao gồm) đến `end_at` (không bao gồm).
- Mã phần trăm bị giới hạn bởi `max_discount`.
- Số tiền giảm không được vượt quá tổng giá trị các sản phẩm đủ điều
    kiện.
- Đơn hàng đang chờ thanh toán chưa được tính là một lượt sử dụng mã.
    Chỉ tăng `used_count` sau khi thanh toán thành công.
- Giá trị giảm phải lớn hơn 0; tỷ lệ phần trăm không được vượt quá
    100%.
- Cơ sở dữ liệu kiểm tra thời gian hiệu lực hợp lệ và đảm bảo
    `used_count` không vượt `usage_limit`.
- Mã dùng chung không được trùng với mã dùng chung khác. Mã cá nhân
    phải duy nhất trong phạm vi từng người dùng.

### 2.6. `Order` -- Đơn hàng

Lưu thông tin tổng quát của một đơn hàng.

| Trường | Mô tả |
| --- | --- |
| `user` | Người tạo đơn hàng. |
| `address` | Địa chỉ giao hàng tại thời điểm đặt đơn, bắt buộc, tối đa 255 ký tự. |
| `status` | Trạng thái đơn hàng. |
| `coupon` | Mã giảm giá đã dùng, có thể `NULL`. |
| `discount_description` | Mô tả ưu đãi đã áp dụng. |
| `original_amount` | Tổng tiền trước khi giảm giá. |
| `final_amount` | Tổng tiền sau khi giảm giá. |
| `created_at` | Thời điểm tạo đơn. |
| `expires_at` | Thời hạn thanh toán của đơn hàng. |


Các trạng thái:

- `PENDING` -- Đơn hàng đang chờ thanh toán.
- `CONFIRMED` -- Thanh toán thành công và đơn hàng đã được xác nhận.
- `CANCELLED` -- Đơn hàng đã bị hủy.
- `EXPIRED` -- Đơn hàng hết hạn thanh toán.

Đơn hàng mới được tạo ở trạng thái `PENDING` với thời hạn thanh toán 15
phút. Người dùng gửi địa chỉ, mã sản phẩm, số lượng và mã giảm giá nếu
có. Đơn phải có ít nhất một sản phẩm. Máy chủ tự xác định
người đặt hàng, giá, giảm giá và tổng tiền. Không tin tưởng các giá trị
này nếu chúng được gửi từ phía client.

### 2.7. `OrderItem` -- Chi tiết đơn hàng

Lưu từng sản phẩm thuộc một đơn hàng.

| Trường | Mô tả |
|---|---|
| `order` | Đơn hàng chứa sản phẩm. |
| `product` | Sản phẩm được tham chiếu; có thể `NULL` để giữ lại lịch sử chi tiết đơn hàng nếu sản phẩm không còn khả dụng. |
| `quantity` | Số lượng mua. |
| `unit_price` | Đơn giá được ghi nhận tại thời điểm tạo đơn. |


Việc lưu `unit_price` trong chi tiết đơn hàng giúp bảo toàn lịch sử giao
dịch ngay cả khi giá hiện tại của sản phẩm thay đổi.

### 2.8. `Payment` -- Thanh toán

Lưu từng lần thử thanh toán. Cổng thanh toán hiện là giả lập (`MOCK`).

| Trường | Mô tả |
| --- | --- |
| `order` | Đơn hàng được thanh toán. |
| `provider` | Cổng thanh toán. |
| `amount` | Số tiền, lớn hơn 0. |
| `status` | `SUCCEEDED` hoặc `FAILED`. |
| `provider_transaction_id` | Mã giao dịch, không trùng trong cùng một cổng. |
| `created_at`, `completed_at` | Thời điểm tạo và hoàn tất. |

Một đơn có thể có nhiều lần thanh toán thất bại nhưng chỉ có tối đa một
lần thành công, được đảm bảo bằng ràng buộc ở cơ sở dữ liệu.

### 2.9. `Review` -- Đánh giá

| Trường | Mô tả |
| --- | --- |
| `user` | Người đánh giá. |
| `order_item` | Dòng sản phẩm đã mua; mỗi dòng có tối đa một đánh giá. |
| `rating` | Điểm từ 0 đến 10. |
| `comment` | Nhận xét, không bắt buộc. |
| `created_at` | Thời điểm đánh giá. |

Chỉ người mua được đánh giá, và đơn hàng phải ở trạng thái `CONFIRMED`.

## 3. Quan hệ giữa các bảng

| Quan hệ | Kiểu quan hệ |
|---|---|
| `Category` → `Product` | Một danh mục có nhiều sản phẩm. |
| `User` → `Product` | Một người bán có nhiều sản phẩm. |
| `Campaign` → `Product` | Một chương trình có nhiều sản phẩm; mỗi sản phẩm thuộc tối đa một chương trình. |
| `User` → `Order` | Một người dùng có nhiều đơn hàng. |
| `Order` → `OrderItem` | Một đơn hàng có nhiều dòng sản phẩm. |
| `Product` → `OrderItem` | Một sản phẩm có thể xuất hiện trong nhiều chi tiết đơn hàng. |
| `Coupon` → `Order` | Một mã có thể được dùng trong nhiều đơn hàng. |
| `Order` → `Payment` | Một đơn hàng có nhiều lần thử thanh toán. |
| `OrderItem` → `Review` | Một dòng sản phẩm có tối đa một đánh giá. |
| `User` → `Review` | Một người dùng có nhiều đánh giá. |
| `User` → `Coupon` | Một người dùng có nhiều mã cá nhân; mã dùng chung không gắn với người dùng cụ thể. |
| `Category` → `Coupon` | Một danh mục có thể được áp dụng bởi nhiều mã giảm giá. |
| `Campaign` → `Coupon` | Một chương trình có thể được áp dụng bởi nhiều mã giảm giá. |


Sơ đồ quan hệ tổng quát:

``` text
User
 ├── Product (người bán)
 ├── Coupon
 ├── Review
 └── Order
      ├── Coupon
      ├── Payment
      └── OrderItem
           ├── Review
           └── Product
                ├── Category
                └── Campaign
```

## 4. Quy tắc nghiệp vụ chính

### 4.1. Giá sản phẩm và chương trình khuyến mãi

- Mỗi sản phẩm có giá bán thông thường.
- Khi một chương trình đang diễn ra và sản phẩm có trong chương trình
    đó, hệ thống sử dụng `sale_price`.

### 4.2. Áp dụng mã giảm giá

- Máy chủ kiểm tra mã, người sở hữu hoặc phạm vi dùng chung, thời hạn,
    số lượt sử dụng và điều kiện sản phẩm.
- Nếu mã có giới hạn danh mục và chương trình, sản phẩm phải thỏa mãn
    đồng thời cả hai.
- Chỉ tính giảm giá trên tổng giá trị sản phẩm đủ điều kiện.
- Mã giảm cố định không thể giảm nhiều hơn giá trị hàng hóa đủ điều
    kiện.
- Mã giảm theo phần trăm bị giới hạn bởi `max_discount` và giá trị
    hàng hóa đủ điều kiện.
- Coupon được tính trên giá sau khuyến mãi của sản phẩm.

### 4.3. Tạo đơn hàng và quản lý tồn kho

- Người dùng được xác định từ thông tin xác thực trên máy chủ, không
    lấy từ dữ liệu client gửi lên.
- Máy chủ tự truy vấn giá hiện tại và giá khuyến mãi, sau đó tính tổng
    tiền.
- Các dòng sản phẩm trùng nhau trong yêu cầu có thể được gộp để kiểm
    tra tổng số lượng.
- Máy chủ kiểm tra tồn kho trước khi tạo đơn.
- Tồn kho được trừ/giữ ngay khi tạo đơn hàng đang chờ thanh toán.
- Nếu quá trình tạo đơn thất bại, transaction phải rollback các thay
    đổi.
- Khi đơn bị hủy hoặc hết hạn, số lượng tồn kho đã giữ phải được hoàn
    lại đúng một lần.
- Đơn hàng chờ thanh toán hết hạn sau 15 phút nếu không thanh toán
    thành công.

### 4.4. Thanh toán và lượt sử dụng coupon

- Chỉ đơn `PENDING` có số tiền lớn hơn 0 mới thanh toán được.
- Thanh toán thành công sẽ chuyển đơn hàng sang `CONFIRMED`.
- Chỉ tăng lượt sử dụng coupon sau khi thanh toán thành công, không
    tăng khi mới tạo đơn hàng.
- Mỗi đơn chỉ được thanh toán thành công một lần.

## 5. Danh sách API

| Phương thức và đường dẫn | Chức năng | Quyền |
|---|---|---|
| `POST /users/register/` | Đăng ký | Mọi người |
| `POST /users/login` | Đăng nhập, nhận token | Mọi người |
| `GET /users/`, `GET /users/{id}/` | Xem người dùng | Quản trị |
| `GET /products/`, `GET /products/{id}/` | Xem sản phẩm | Mọi người |
| `POST /products/` | Thêm sản phẩm | Người bán, quản trị |
| `PUT`, `PATCH`, `DELETE /products/{id}/` | Sửa, xóa sản phẩm | Người bán sở hữu, quản trị |
| `GET /products/my/` | Sản phẩm của tôi | Người bán, quản trị |
| `GET /products/{id}/orders/` | Các dòng đơn hàng của sản phẩm | Người bán sở hữu, quản trị |
| `GET /products/{id}/reviews/` | Xem đánh giá | Mọi người |
| `POST /products/{id}/reviews/post/` | Viết đánh giá | Người đã mua |
| `PATCH`, `DELETE /products/{id}/reviews/{review_id}/` | Sửa, xóa đánh giá | Người viết, quản trị |
| `GET /categories/`, `GET /campaigns/` | Xem danh mục, chương trình | Mọi người |
| `POST`, `PUT`, `PATCH`, `DELETE` trên `/categories/`, `/campaigns/`, `/coupons/` | Quản lý danh mục, chương trình, coupon | Quản trị |
| `GET /coupons/` | Xem mã dùng chung và mã của mình | Đã đăng nhập |
| `GET /orders/`, `GET /orders/{id}/` | Xem đơn hàng của mình (quản trị xem tất cả) | Đã đăng nhập |
| `POST /orders/` | Đặt hàng | Đã đăng nhập |
| `POST /orders/{id}/pay/` | Thanh toán giả lập, `result` là `SUCCESS` hoặc `FAILED` | Chủ đơn, quản trị |
| `POST /orders/{id}/cancel/` | Hủy đơn đang chờ thanh toán | Chủ đơn, quản trị |

## 6. Trạng thái triển khai

| Chức năng | Trạng thái |
|---|---|
| Đăng ký, đăng nhập, phân quyền người bán và quản trị | Đã triển khai |
| Danh mục, sản phẩm, chương trình khuyến mãi | Đã triển khai |
| Coupon | Đã triển khai |
| Đơn hàng, địa chỉ giao hàng, giữ và hoàn tồn kho | Đã triển khai; đơn quá hạn được xử lý khi gọi API đơn hàng |
| Thanh toán | Đã triển khai dạng giả lập |
| Đánh giá sản phẩm | Đã triển khai |
| Chống xử lý yêu cầu trùng lặp (`IdempotencyKey`) | Chưa triển khai |

## 7. Công nghệ sử dụng

- Python
- Django
- Django REST Framework
- SQLite (môi trường phát triển)

---

**Tổng số bảng:** 9 bảng.
