
# EduSecure – Hệ thống bảo mật hồ sơ sinh viên trên Hybrid Cloud

## 1. Giới thiệu đề tài

EduSecure là ứng dụng quản lý và bảo mật hồ sơ sinh viên được xây dựng bằng FastAPI. Hệ thống giải quyết vấn đề bảo vệ thông tin cá nhân khi lưu trữ dữ liệu trên cơ sở dữ liệu cục bộ hoặc nền tảng điện toán đám mây.

Thông tin số điện thoại và địa chỉ được mã hóa bằng AES-256-GCM với khóa mã hóa dữ liệu (DEK) riêng cho từng hồ sơ. HashiCorp Vault Transit bảo vệ DEK bằng khóa mã hóa khóa (KEK).

Hệ thống cung cấp các chức năng:

- Quản lý hồ sơ sinh viên.
- Mã hóa và giải mã thông tin cá nhân.
- Nhập danh sách sinh viên từ Excel.
- Xác thực và phân quyền Admin/Viewer.
- Xác thực hai yếu tố (2FA).
- Nhật ký kiểm toán và cảnh báo bảo mật.
- Quản lý phiên bản khóa mã hóa.
- Hỗ trợ triển khai theo mô hình Hybrid Cloud.

## 2. Kiến trúc hệ thống

| Thành phần | Công nghệ và vị trí triển khai |
| --- | --- |
| Mã nguồn | GitHub |
| Backend | Python, FastAPI, Uvicorn trên Windows |
| Frontend | HTML, CSS, JavaScript |
| Mã hóa dữ liệu | AES-256-GCM |
| Quản lý khóa | HashiCorp Vault Transit trên Windows |
| Cơ sở dữ liệu | PostgreSQL local hoặc Supabase |
| Bảo mật kết nối | TLS, xác minh chứng chỉ máy chủ |
| Truy cập Internet | Cloudflare Tunnel |
| Kiểm thử tự động | Pytest |
| Tích hợp liên tục | GitHub Actions |

Luồng kết nối khi triển khai Hybrid Cloud:

```text
Admin / Viewer
      |
    HTTPS
      |
Cloudflare Tunnel
      |
FastAPI / Uvicorn
      |
      +--- HashiCorp Vault Transit (Local)
      |
      +--- Supabase PostgreSQL (Cloud, TLS)
```

GitHub lưu trữ mã nguồn và lịch sử phát triển. Vault và FastAPI chạy trên máy Windows, trong khi cơ sở dữ liệu có thể triển khai trên Supabase.

## 3. Yêu cầu môi trường

- Windows 10 hoặc Windows 11.
- Git.
- Python 3.12 x64 (đã kiểm thử với Python 3.12.10).
- HashiCorp Vault có hỗ trợ Transit Secrets Engine.
- PostgreSQL local hoặc tài khoản Supabase.
- Cloudflared nếu cần truy cập ứng dụng qua Internet.
- Tài khoản GitHub để tham gia phát triển mã nguồn.

Các phiên bản thư viện Python được khai báo trong requirements.txt.

Một số thư viện chính:

| Thư viện | Phiên bản |
| --- | --- |
| FastAPI | 0.163.0 |
| Uvicorn | 0.54.0 |
| Psycopg | 3.3.9 |
| Cryptography | 50.0.2 |
| PyOTP | 2.12.0 |
| OpenPyXL | 3.1.5 |
| Pytest | 9.2.0 |
| HTTPX | 0.29.0 |

## 4. Hướng dẫn cài đặt

### 4.1. Tải mã nguồn

Mở CMD trên Windows:

```cmd
git clone https://github.com/2324802010236-ux/EduSecure.git
cd EduSecure
```

### 4.2. Tạo môi trường Python

```cmd
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

### 4.3. Tạo tệp cấu hình môi trường

Chỉ thực hiện khi chưa có tệp .env:

```cmd
copy .env.example .env
notepad .env
```

Điền các thông tin phù hợp với môi trường triển khai.

Không đưa tệp .env, mật khẩu cơ sở dữ liệu, Vault Token, Unseal Keys hoặc SESSION_SECRET lên GitHub.

Biến môi trường của tiến trình được ưu tiên hơn giá trị trong tệp .env.

## 5. Cấu hình hệ thống

### 5.1. Cấu hình Vault Transit

| Biến môi trường | Ý nghĩa |
| --- | --- |
| VAULT_ADDR | Địa chỉ máy chủ Vault |
| VAULT_KEY_NAME | Tên khóa KEK |
| VAULT_TOKEN | Token ứng dụng được cấp quyền phù hợp |
| SESSION_SECRET | Bí mật dùng để ký phiên đăng nhập và dẫn xuất khóa bảo vệ TOTP |
| SESSION_COOKIE_SECURE | Bật thuộc tính Secure cho cookie khi sử dụng HTTPS |

Cấu hình mặc định:

- Vault Address: http://127.0.0.1:8200
- Transit mount: transit
- Tên KEK: edusecure-kek

Vault phải được khởi tạo, unseal và có khóa Transit phù hợp trước khi sử dụng chức năng mã hóa hoặc giải mã.

Token ứng dụng cần quyền update trên:

- transit/datakey/plaintext/edusecure-kek
- transit/decrypt/edusecure-kek

Trang quản lý khóa cần quyền read trên:

- transit/keys/edusecure-kek

Không sử dụng Root Token làm token ứng dụng thường xuyên.

Khi sử dụng dữ liệu đã mã hóa, phải giữ đúng KEK và các phiên bản khóa cần thiết.

SESSION_SECRET phải có tối thiểu 32 ký tự và được giữ ổn định. Không tự ý thay đổi nếu hệ thống đã có tài khoản liên kết 2FA.

### 5.2. Cấu hình PostgreSQL local

Đặt DB_MODE=local.

| Biến | Giá trị hoặc chức năng |
| --- | --- |
| DB_HOST | Mặc định 127.0.0.1 |
| DB_PORT | Mặc định 5432 |
| DB_NAME | Mặc định edusecure_db |
| DB_USER | Mặc định edusecure_app |
| DB_PASSWORD | Mật khẩu PostgreSQL |
| DB_SSLMODE | Chế độ TLS |
| DB_SSLROOTCERT | Đường dẫn chứng chỉ CA |

Khi kết nối loopback, DB_SSLMODE để trống sẽ sử dụng prefer.

Đối với PostgreSQL từ xa, ứng dụng bắt buộc sử dụng verify-full để xác minh máy chủ.

### 5.3. Cấu hình Supabase

Đặt DB_MODE=supabase.

| Biến | Chức năng |
| --- | --- |
| SUPABASE_DB_HOST | Host PostgreSQL |
| SUPABASE_DB_PORT | Cổng kết nối |
| SUPABASE_DB_NAME | Tên database |
| SUPABASE_DB_USER | Tài khoản PostgreSQL |
| SUPABASE_DB_PASSWORD | Mật khẩu PostgreSQL |
| SUPABASE_DB_SSLROOTCERT | Đường dẫn đến chứng chỉ CA tin cậy |

Lấy thông tin kết nối từ mục Connect của Supabase. Có thể sử dụng Direct connection hoặc Session pooler tùy khả năng kết nối mạng.

Host, port và username phải thuộc cùng một phương thức kết nối.

Mã nguồn bắt buộc sử dụng sslmode=verify-full khi kết nối Supabase.

Chứng chỉ CA cần được lưu bên ngoài repository và khai báo đường dẫn phù hợp trong tệp .env.

Với dự án Supabase dành riêng cho EduSecure, nên tắt Data API nếu không sử dụng, vì backend kết nối PostgreSQL trực tiếp bằng Psycopg.

### 5.4. Khởi tạo cơ sở dữ liệu

Chỉ thực hiện đối với cơ sở dữ liệu mới, sau khi đã cấu hình đúng PostgreSQL và SESSION_SECRET.

```cmd
python init_db.py
python init_audit.py
python setup_auth.py
python setup_2fa.py
python setup_2fa_recovery.py
```

Chức năng của các tệp:

| Tệp | Chức năng |
| --- | --- |
| init_db.py | Khởi tạo bảng hồ sơ sinh viên |
| init_audit.py | Khởi tạo nhật ký kiểm toán |
| setup_auth.py | Thiết lập tài khoản và xác thực |
| setup_2fa.py | Thiết lập xác thực hai yếu tố |
| setup_2fa_recovery.py | Thiết lập mã khôi phục 2FA |

Nếu cơ sở dữ liệu đã có đầy đủ bảng và tài khoản thì không cần thực hiện lại các bước trên.

Thay đổi DB_MODE chỉ thay đổi nơi kết nối, không tự động chuyển dữ liệu giữa các cơ sở dữ liệu.

## 6. Chạy ứng dụng

Kích hoạt môi trường Python và chạy:

```cmd
.venv\Scripts\activate
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Truy cập ứng dụng:

http://127.0.0.1:8000/

Kiểm tra trạng thái FastAPI:

http://127.0.0.1:8000/api/health

Đối với truy cập HTTP local, đặt SESSION_COOKIE_SECURE=false.

Khi sử dụng HTTPS công khai, đặt SESSION_COOKIE_SECURE=true và khởi động lại ứng dụng.

## 7. Triển khai Cloudflare Tunnel

Cloudflare Tunnel cho phép truy cập FastAPI qua Internet mà không cần mở cổng trực tiếp trên router.

Có thể sử dụng Quick Tunnel để trình diễn tạm thời:

```cmd
cloudflared tunnel --url http://127.0.0.1:8000
```

Sử dụng đường dẫn HTTPS được cloudflared cung cấp để truy cập ứng dụng.

Đối với triển khai ổn định, có thể sử dụng Named Tunnel và hostname đã cấu hình trên Cloudflare.

Lưu ý:

- Cần duy trì hoạt động của FastAPI và cloudflared.
- Máy chạy Vault phải hoạt động khi cần mã hóa hoặc giải mã.
- Quick Tunnel có địa chỉ tạm thời, không phù hợp cho triển khai production.
- Không công khai trực tiếp cổng Vault hoặc PostgreSQL.
- Không đưa token Cloudflare Tunnel lên GitHub.
- Chỉ sử dụng dữ liệu giả lập khi trình diễn công khai.

## 8. Kiểm thử tự động

### 8.1. Cài đặt thư viện kiểm thử

```cmd
python -m pip install pytest==9.2.0 httpx==0.29.0
```

### 8.2. Chạy toàn bộ kiểm thử

```cmd
python -m pytest -v
```

### 8.3. Kiểm thử theo từng chức năng

Kiểm thử mã hóa:

```cmd
python -m pytest -v tests/test_crypto.py
```

Kiểm thử cấu hình cơ sở dữ liệu:

```cmd
python -m pytest -v tests/test_database.py
```

Sau khi tích hợp phần kiểm thử xác thực và 2FA:

```cmd
python -m pytest -v tests/test_auth.py
python -m pytest -v tests/test_2fa.py
```

### 8.4. Phạm vi kiểm thử

| Nhóm kiểm thử | Nội dung | Số test |
| --- | --- | ---: |
| Mã hóa | Mã hóa, giải mã, phát hiện ciphertext, nonce và wrapped DEK bị thay đổi | 6 |
| Xác thực và phân quyền | Đăng nhập, quyền Admin/Viewer, session và CSRF | 9 |
| Xác thực hai yếu tố | OTP, chống sử dụng lại OTP và bảo vệ TOTP | 6 |
| Cơ sở dữ liệu | PostgreSQL local, Supabase, TLS và cấu hình không hợp lệ | 10 |
| Tổng dự kiến sau hợp nhất | | 31 |

Các kiểm thử mặc định sử dụng dữ liệu giả lập và mô phỏng những dịch vụ bên ngoài khi cần thiết.

Kiểm thử cấu hình PostgreSQL xác nhận tham số kết nối và khả năng từ chối cấu hình không an toàn. Các kiểm thử này không thay thế việc xác minh kết nối TLS với máy chủ thật.

### 8.5. GitHub Actions CI

Workflow CI của nhóm được thiết kế chạy khi:

- Có Pull Request hướng đến nhánh main.
- Có thay đổi được push lên nhánh main.

Sau khi workflow được tích hợp, GitHub Actions sẽ tự động cài đặt Python 3.12, cài đặt các thư viện và chạy toàn bộ bài kiểm thử.

Kết quả kiểm thử có thể xem tại tab Actions hoặc Checks trên Pull Request.

## 9. Cấu trúc mã nguồn

```text
EduSecure/
|-- .env.example
|-- .gitignore
|-- README.md
|-- requirements.txt
|-- main.py
|-- database.py
|-- crypto_service.py
|-- init_db.py
|-- init_audit.py
|-- setup_auth.py
|-- setup_2fa.py
|-- setup_2fa_recovery.py
|-- rewrap_deks.py
|-- viewer_accounts.py
|-- static/
|   |-- css/
|   |-- js/
|   `-- favicon.svg
|-- templates/
`-- tests/
    |-- test_crypto.py
    `-- test_database.py
```

Sau khi hợp nhất phần việc của tất cả thành viên, thư mục tests sẽ có thêm test_auth.py, test_2fa.py và repository sẽ có workflow GitHub Actions.

| Thành phần | Chức năng |
| --- | --- |
| main.py | Xử lý API và nghiệp vụ ứng dụng |
| database.py | Cấu hình kết nối PostgreSQL |
| crypto_service.py | Xử lý mã hóa và giải mã |
| rewrap_deks.py | Công cụ bảo trì và bọc lại DEK |
| viewer_accounts.py | Công cụ quản lý tài khoản Viewer |
| static/ | CSS, JavaScript và tài nguyên giao diện |
| templates/ | Các mẫu giao diện HTML |
| tests/ | Mã nguồn kiểm thử tự động |
| .env.example | Cấu hình môi trường mẫu |
| .gitignore | Loại trừ tệp bí mật và tệp không cần thiết |

## 10. Thành viên và phân công

Nhóm 6 – Học phần Điện toán đám mây (LING042).

| Thành viên | MSSV | Phân công hoàn thiện repository |
| --- | --- | --- |
| Huỳnh Hoàng Huy | 2324802010236 | Kiến trúc hệ thống, kiểm thử mã hóa AES-GCM, Vault Transit và tổng hợp sản phẩm |
| Ngô Sỷ Minh Phước | 2324802010325 | Kiểm thử xác thực, phân quyền, 2FA và GitHub Actions CI |
| Phan Thanh Thuận | 2324802010363 | Kiểm thử cấu hình PostgreSQL, bảo mật TLS, tài liệu cài đặt và cấu hình repository |

Các thành viên thực hiện công việc trên nhánh riêng, tạo commit bằng tài khoản cá nhân và sử dụng Pull Request để kiểm tra chéo trước khi hợp nhất.

## 11. Bảo mật mã nguồn

- Không lưu mật khẩu, token hoặc khóa bí mật trên GitHub.
- Sử dụng .env.example để cung cấp cấu hình mẫu.
- Không commit cơ sở dữ liệu, bản sao lưu hoặc hồ sơ sinh viên thật.
- Không commit môi trường .venv và các tệp cache.
- Giữ nguyên lịch sử commit và các tag của nhóm.
- Kiểm tra mã nguồn và kết quả CI trước khi hợp nhất.

## 12. Hạn chế và hướng phát triển

### Hạn chế

- FastAPI và Vault vẫn phụ thuộc vào máy Windows.
- Chưa triển khai High Availability cho toàn bộ hệ thống.
- Kiểm thử mô phỏng chưa thay thế kiểm thử tích hợp trên môi trường thật.
- Quick Tunnel chỉ phù hợp với mục đích trình diễn.

### Hướng phát triển

- Triển khai FastAPI và Vault trên máy chủ chuyên dụng.
- Tăng cường giám sát và cảnh báo bảo mật.
- Mở rộng kiểm thử tích hợp và kiểm thử hiệu năng.
- Hoàn thiện cơ chế quản lý và luân chuyển khóa.
- Nghiên cứu mô hình triển khai có tính sẵn sàng cao.

## 13. Tài liệu tham khảo

- Python: https://docs.python.org/3/
- FastAPI: https://fastapi.tiangolo.com/
- HashiCorp Vault: https://developer.hashicorp.com/vault
- Supabase: https://supabase.com/docs
- PostgreSQL: https://www.postgresql.org/docs/
- Cloudflare Tunnel: https://developers.cloudflare.com/cloudflare-one/
- Pytest: https://docs.pytest.org/
- GitHub Actions: https://docs.github.com/en/actions


### Kết quả kiểm thử thực tế

Ngày 10/12/2026, nhóm thực hiện kiểm thử toàn bộ mã nguồn
sau khi hợp nhất các Pull Request.

- Python: 3.12.10.
- Pytest: 9.2.0.
- Tổng số bài kiểm thử: 31.
- Thành công: 31/31.
- Thất bại: 0.
- Tỷ lệ thành công: 100%.
- Thời gian thực hiện trên Windows: 2,57 giây.

Kết quả: 31 passed, 1 warning in 2.57s.

GitHub Actions CI cũng đã được tích hợp để tự động chạy
kiểm thử khi tạo Pull Request hoặc cập nhật nhánh main.

## Khai báo sử dụng AI

Xem tại [AI_USE.md](AI_USE.md).

