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
mãi, mã giảm giá và đơn hàng. Chức năng thanh toán và chống xử lý yêu
cầu trùng lặp đang được lên kế hoạch.

## 1. Tổng quan dự án

Luồng hoạt động chính của hệ thống:

1.  Người dùng đăng nhập và xem danh mục, sản phẩm.
2.  Sản phẩm có thể tham gia các chương trình khuyến mãi trong một
    khoảng thời gian nhất định.
3.  Quyền tham gia chương trình khuyến mãi có thể phụ thuộc vào hạng
    thành viên.
4.  Người dùng có thể áp dụng mã giảm giá hợp lệ khi tạo đơn hàng.
5.  Hệ thống tự tính giá, mức giảm giá, tổng tiền và giữ tồn kho cho đơn
    hàng.
6.  Đơn hàng được tạo ở trạng thái chờ thanh toán và có thời hạn thanh
    toán.
7.  Sau khi thanh toán thành công, đơn hàng được xác nhận.

**Hiện tại:** 8 bảng đã được thiết kế/triển khai trên tổng giới hạn 10
bảng. Hai bảng còn lại dự kiến phục vụ thanh toán và chống xử lý yêu cầu
trùng lặp.

## 2. Cấu trúc cơ sở dữ liệu

### 2.1. `User` -- Người dùng

Sử dụng model có sẵn `django.contrib.auth.models.User` của Django.

Lưu thông tin tài khoản và xác thực, bao gồm tên đăng nhập và mật khẩu
đã được băm. Người dùng có thể sở hữu mã giảm giá cá nhân và tạo nhiều
đơn hàng.

> Các hạng thành viên được sử dụng trong quy tắc khuyến mãi gồm `FREE`,
> `SILVER`, `GOLD` và `DIAMOND`. Model `User` mặc định của Django không
> có sẵn trường hạng thành viên; phần lưu trữ và quản lý hạng thành viên
> cần được triển khai riêng nếu dự án bổ sung chức năng này.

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
| `price` | Giá bán thông thường. |
| `stock` | Số lượng tồn kho. |
| `created_at` | Thời điểm tạo sản phẩm. |
| `category` | Danh mục của sản phẩm. |


Giá thông thường được sử dụng khi sản phẩm không nằm trong chương trình
khuyến mãi đang diễn ra.

### 2.4. `Campaign` -- Chương trình khuyến mãi

Định nghĩa một chương trình khuyến mãi có thời gian áp dụng cụ thể.

| Trường | Mô tả |
| --- | --- |
| `name` | Tên chương trình. |
| `description` | Mô tả chương trình, không bắt buộc. |
| `start_at` | Thời điểm bắt đầu. |
| `end_at` | Thời điểm kết thúc. |
| `created_at` | Thời điểm tạo chương trình. |
| `min_membership` | Hạng thành viên tối thiểu để tham gia. |


Các hạng thành viên:

- `FREE`
- `SILVER`
- `GOLD`
- `DIAMOND`

Ràng buộc cơ sở dữ liệu đảm bảo `end_at` phải sau `start_at`.

### 2.5. `CampaignProduct` -- Sản phẩm trong chương trình khuyến mãi

Đây là bảng trung gian liên kết `Campaign` và `Product`, đồng thời lưu
giá và ưu đãi riêng của từng sản phẩm trong chương trình.

| Trường | Mô tả |
| --- | --- |
| `campaign` | Chương trình khuyến mãi. |
| `product` | Sản phẩm tham gia chương trình. |
| `sale_price` | Giá bán trong chương trình. |
| `silver_bonus` | Ưu đãi bổ sung dành cho thành viên Silver. |
| `gold_bonus` | Ưu đãi bổ sung dành cho thành viên Gold. |
| `diamond_bonus` | Ưu đãi bổ sung dành cho thành viên Diamond. |


Quy tắc nghiệp vụ: một sản phẩm không được tham gia nhiều chương trình
khuyến mãi có thời gian diễn ra chồng lấn. Model hiện tại có ràng buộc
duy nhất cho cặp `(campaign, product)`. Việc ngăn các chương trình bị
chồng lấn thời gian cần được kiểm tra thêm bằng logic nghiệp vụ hoặc cơ
chế ở cơ sở dữ liệu.

### 2.6. `Coupon` -- Mã giảm giá

Lưu mã giảm giá dùng chung hoặc mã được cấp riêng cho từng người dùng.

| Trường | Mô tả |
| --- | --- |
| `code` | Mã giảm giá. |
| `user` | Người sở hữu mã cá nhân; `NULL` nghĩa là mã dùng chung. |
| `category` | Danh mục được áp dụng, không bắt buộc. |
| `campaign` | Chương trình được áp dụng, không bắt buộc. |
| `discount_type` | Loại giảm giá: `PERCENTAGE` hoặc `FIXED`. |
| `discount_value` | Tỷ lệ giảm hoặc số tiền giảm cố định. |
| `max_discount` | Số tiền giảm tối đa. |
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

### 2.7. `Order` -- Đơn hàng

Lưu thông tin tổng quát của một đơn hàng.

| Trường | Mô tả |
| --- | --- |
| `user` | Người tạo đơn hàng. |
| `address` | Địa chỉ giao hàng tại thời điểm đặt đơn, bắt buộc, tối đa 255 ký tự. |
| `status` | Trạng thái đơn hàng. |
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
phút. Người dùng gửi địa chỉ, mã sản phẩm, số lượng và mã giảm giá nếu có. Máy chủ tự xác định
người đặt hàng, giá, giảm giá và tổng tiền. Không tin tưởng các giá trị
này nếu chúng được gửi từ phía client.

### 2.8. `OrderItem` -- Chi tiết đơn hàng

Lưu từng sản phẩm thuộc một đơn hàng.

| Trường | Mô tả |
|---|---|
| `order` | Đơn hàng chứa sản phẩm. |
| `product` | Sản phẩm được tham chiếu; có thể `NULL` để giữ lại lịch sử chi tiết đơn hàng nếu sản phẩm không còn khả dụng. |
| `quantity` | Số lượng mua. |
| `unit_price` | Đơn giá được ghi nhận tại thời điểm tạo đơn. |


Việc lưu `unit_price` trong chi tiết đơn hàng giúp bảo toàn lịch sử giao
dịch ngay cả khi giá hiện tại của sản phẩm thay đổi.

## 3. Quan hệ giữa các bảng

| Quan hệ | Kiểu quan hệ |
|---|---|
| `Category` → `Product` | Một danh mục có nhiều sản phẩm. |
| `Campaign` → `CampaignProduct` | Một chương trình có nhiều sản phẩm tham gia. |
| `Product` → `CampaignProduct` | Một sản phẩm có thể xuất hiện trong nhiều chương trình theo thời gian. |
| `User` → `Order` | Một người dùng có nhiều đơn hàng. |
| `Order` → `OrderItem` | Một đơn hàng có nhiều dòng sản phẩm. |
| `Product` → `OrderItem` | Một sản phẩm có thể xuất hiện trong nhiều chi tiết đơn hàng. |
| `User` → `Coupon` | Một người dùng có nhiều mã cá nhân; mã dùng chung không gắn với người dùng cụ thể. |
| `Category` → `Coupon` | Một danh mục có thể được áp dụng bởi nhiều mã giảm giá. |
| `Campaign` → `Coupon` | Một chương trình có thể được áp dụng bởi nhiều mã giảm giá. |


Sơ đồ quan hệ tổng quát:

``` text
User
 ├── Coupon
 └── Order
      └── OrderItem
           └── Product
                ├── Category
                └── CampaignProduct
                     └── Campaign
                          └── Coupon
```

## 4. Quy tắc nghiệp vụ chính

### 4.1. Giá sản phẩm và chương trình khuyến mãi

- Mỗi sản phẩm có giá bán thông thường.
- Khi một chương trình đang diễn ra và sản phẩm có trong chương trình
    đó, hệ thống sử dụng `sale_price`.
- Người dùng phải đạt hạng thành viên tối thiểu mà chương trình yêu
    cầu.
- `CampaignProduct` có thể quy định ưu đãi bổ sung cho các hạng
    Silver, Gold và Diamond.
- Một sản phẩm không được tham gia các chương trình có thời gian chồng
    lấn.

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
- Chính sách tổng thể là không cộng dồn các loại giảm giá; hệ thống
    chọn một mức giảm có lợi nhất trong số các ưu đãi hợp lệ. Cách so
    sánh giữa ưu đãi thành viên, ưu đãi chiến dịch và coupon cần được
    triển khai nhất quán trong logic tính giá đơn hàng.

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

- Thanh toán thành công sẽ chuyển đơn hàng sang `CONFIRMED`.
- Chỉ tăng lượt sử dụng coupon sau khi thanh toán thành công, không
    tăng khi mới tạo đơn hàng.
- Việc retry hoặc gửi nhiều yêu cầu đồng thời không được gây thanh
    toán trùng, xác nhận đơn nhiều lần hoặc tăng lượt sử dụng coupon
    nhiều lần.
- Bảng `IdempotencyKey` dự kiến hỗ trợ kiểm soát các trường hợp gửi
    lại yêu cầu.

## 5. Các bảng dự kiến bổ sung

Hai bảng sau chưa nằm trong 8 bảng hiện tại; đây là phần thiết kế dự
kiến.

### 9. `Payment` -- Thanh toán (dự kiến)

Lưu các lần thử thanh toán và kết quả tương ứng.

Các trách nhiệm dự kiến:

- Liên kết một lần thanh toán với đơn hàng.
- Lưu số tiền và trạng thái thanh toán.
- Lưu mã giao dịch hoặc mã tham chiếu từ cổng thanh toán.
- Lưu thời điểm tạo và hoàn tất thanh toán.
- Hỗ trợ thanh toán thất bại và thử lại mà không xác nhận nhầm đơn
    hàng.

Các trường cụ thể và cách tích hợp cổng thanh toán chưa được chốt.

### 10. `IdempotencyKey` -- Khóa chống xử lý trùng lặp (dự kiến)

Lưu khóa định danh cho các yêu cầu không được xử lý nhiều lần khi client
gửi lại yêu cầu.

Các trách nhiệm dự kiến:

- Gắn khóa với người dùng và loại thao tác tương ứng.
- Lưu hoặc tham chiếu kết quả của lần xử lý đầu tiên.
- Khi nhận lại cùng khóa, trả về kết quả ban đầu thay vì thực hiện
    thao tác lần nữa.
- Ngăn việc tạo đơn hoặc xử lý thanh toán trùng do lỗi mạng và retry.

Các trường, ràng buộc duy nhất và thời gian lưu khóa vẫn cần được thiết
kế.

## 6. Trạng thái triển khai

| Chức năng | Trạng thái |
|---|---|
| Xác thực người dùng | Sử dụng model `User` có sẵn của Django |
| Danh mục và sản phẩm | Đã có model |
| Chương trình khuyến mãi và sản phẩm khuyến mãi | Đã có model |
| Coupon | Đã có model; tiếp tục hoàn thiện logic kiểm tra và tính giảm giá |
| Đơn hàng và chi tiết đơn hàng | Đã có model và luồng tạo đơn |
| Giữ và hoàn tồn kho | Đã trừ tồn kho khi tạo đơn; cần xử lý chắc chắn việc hoàn kho khi hủy/hết hạn |
| Thanh toán | Chưa triển khai |
| Chống xử lý yêu cầu trùng lặp | Chưa triển khai |


## 7. Công nghệ sử dụng

- Python
- Django
- Django REST Framework
- SQLite (môi trường phát triển)

---

**Tổng số bảng:** 8 bảng hiện tại + 2 bảng dự kiến = 10 bảng.
