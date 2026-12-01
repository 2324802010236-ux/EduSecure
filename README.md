# EduSecure

EduSecure là ứng dụng FastAPI quản lý hồ sơ sinh viên. Điện thoại và địa chỉ được mã hóa bằng AES-256-GCM với DEK riêng cho từng hồ sơ. Vault Transit bảo vệ DEK bằng KEK. PostgreSQL lưu bản mã, nonce, DEK đã bọc, tài khoản và audit log. Giao diện HTML/CSS/JavaScript hỗ trợ Admin/Viewer, 2FA cho tài khoản đã liên kết, cảnh báo và import Excel.

| Thành phần | Vị trí khi demo |
| --- | --- |
| Mã nguồn và cấu hình mẫu | Repository GitHub Private |
| FastAPI, giao diện và công cụ quản trị | Windows, `127.0.0.1:8000` |
| HashiCorp Vault Transit và KEK hiện hữu | Windows, `http://127.0.0.1:8200` |
| PostgreSQL | Máy local hoặc Supabase Free qua TLS |
| HTTPS công khai | Cloudflare Tunnel chuyển tiếp về FastAPI trên loopback |

## Cài trên Windows

Dùng Python 3.12 x64. Giữ bản dành để upload sạch. Để chạy, tải mã nguồn về một thư mục riêng rồi mở PowerShell ở thư mục chứa `main.py`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item -LiteralPath .env.example -Destination .env
```

Chỉ thực hiện dòng cuối khi thư mục chạy chưa có `.env`. Điền giá trị bằng trình soạn thảo trên máy Windows. Biến môi trường của tiến trình được ưu tiên hơn `.env`. Chạy lại FastAPI sau khi thay đổi cấu hình.

### Vault và phiên đăng nhập

- Giữ `VAULT_ADDR=http://127.0.0.1:8200` và `VAULT_KEY_NAME=edusecure-kek` như dự án gốc. Ứng dụng cần Vault hiện hữu ở trạng thái unsealed, với Transit mount `transit`. Khi dùng dữ liệu cũ, phải dùng đúng KEK và các phiên bản đã bọc DEK.
- Điền `VAULT_TOKEN` bằng token ứng dụng được cấp trên máy Windows. Các chức năng chính dùng quyền `update` trên `transit/datakey/plaintext/edusecure-kek` và `transit/decrypt/edusecure-kek`. Trang quản lý khóa cần `read` trên `transit/keys/edusecure-kek`. Công cụ bảo trì rewrap có quyền riêng và không thuộc quy trình cài đặt. Giữ Root Token, Unseal Keys và dữ liệu Vault bên ngoài mã nguồn.
- Điền `SESSION_SECRET` hiện hữu nếu sử dụng tài khoản đã đăng ký 2FA. Giá trị này vừa ký cookie vừa dẫn xuất khóa giải mã TOTP. Với một môi trường hoàn toàn mới, tạo một giá trị ngẫu nhiên riêng bằng trình quản lý mật khẩu, tối thiểu 32 ký tự. Lưu bí mật này ổn định qua các lần khởi động.
- Đặt `SESSION_COOKIE_SECURE=false` cho truy cập HTTP local. Đặt `true` trước khi dùng hostname HTTPS công khai.

### Chọn PostgreSQL

| | PostgreSQL local | Supabase Free |
| --- | --- | --- |
| Chọn đích | `DB_MODE=local` | `DB_MODE=supabase` |
| Máy chủ và cổng | `DB_HOST`, `DB_PORT`. Mặc định `127.0.0.1:5432` | `SUPABASE_DB_HOST`, `SUPABASE_DB_PORT`, lấy đúng bộ thông số trong **Connect** |
| Database và tài khoản | `DB_NAME`, `DB_USER`, `DB_PASSWORD` của môi trường local | `SUPABASE_DB_NAME`, `SUPABASE_DB_USER`, `SUPABASE_DB_PASSWORD` của PostgreSQL |
| TLS | `DB_SSLMODE` trống dùng `prefer` trên loopback. Để xác minh máy chủ, dùng `verify-full`, `DB_SSLROOTCERT` và hostname khớp chứng chỉ | Mã nguồn bắt buộc `verify-full`. Điền `SUPABASE_DB_SSLROOTCERT` bằng đường dẫn tuyệt đối đến tệp CA tin cậy trên Windows |

Khi dùng Supabase sau này, mở **Connect**. Chọn **Direct connection** nếu máy Windows có IPv6, hoặc **Session pooler** trên cổng 5432 nếu dùng IPv4. Sao chép host và username cùng một phương thức. Với shared pooler, username có phần định danh dự án. Các biến nhận giá trị từng trường, mật khẩu nhập ở dạng gốc. Tải CA trong **Database Settings → SSL Configuration**, lưu ngoài thư mục mã nguồn rồi điền đường dẫn, ví dụ `C:/EduSecure-certs/supabase-ca.crt`. Nếu xác minh TLS thất bại, kiểm tra CA và hostname của endpoint đã chọn. [Kết nối PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres) · [TLS và CA](https://supabase.com/docs/guides/platform/ssl-enforcement)

Với dự án Supabase dành riêng cho EduSecure, tắt **Enable Data API** trước khi tạo bảng. Backend dùng Psycopg trực tiếp và các bảng ứng dụng nằm trong schema `public`. Bước này tránh công bố các bảng qua REST tự sinh. Các script khởi tạo cần quyền tạo bảng, index, khóa ngoại và thêm cột trong `public`. Khi chạy FastAPI, dùng role có các quyền đọc/ghi bảng và dùng sequence cần thiết. [Cấu hình Data API](https://supabase.com/docs/guides/api/securing-your-api)

### Khởi tạo một database trống

Với database EduSecure đã có đủ bảng và tài khoản, sang thẳng phần chạy ứng dụng. Đổi `DB_MODE` chỉ chọn nơi kết nối. Dữ liệu và tài khoản cũ không tự chuyển sang đích mới.

Chỉ chạy các lệnh sau khi đã chủ động chọn **database mới** trong cấu hình. Chạy lần lượt và hoàn tất từng bước trước khi sang bước tiếp theo.

```powershell
.\.venv\Scripts\python.exe init_db.py
.\.venv\Scripts\python.exe init_audit.py
.\.venv\Scripts\python.exe setup_auth.py
.\.venv\Scripts\python.exe setup_2fa.py
.\.venv\Scripts\python.exe setup_2fa_recovery.py
```

`setup_auth.py` hỏi mật khẩu cho `admin_demo` và `viewer_demo`. `setup_2fa.py` thêm các cột TOTP mà ứng dụng dùng khi đăng nhập, rồi yêu cầu quét QR và xác minh OTP của Admin. Hoàn tất liên kết trước khi tạo mã khôi phục. Lưu các mã hiển thị một lần vào nơi riêng tư. `rewrap_deks.py` là công cụ bảo trì riêng cho phiên bản KEK đích 2, có ghi dữ liệu. Không chạy nó khi cài đặt hoặc chuyển cấu hình PostgreSQL.

### Chạy FastAPI

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000/`. `/api/health` xác nhận FastAPI đang phục vụ. Để xác minh tích hợp sau khi đã cấu hình dịch vụ, đăng nhập Admin bằng OTP, mở trang quản lý khóa, import một Excel mẫu chứa dữ liệu giả, thử giải mã rồi xem audit log. Dùng Viewer để kiểm tra phạm vi truy cập.

### Cloudflare Tunnel cho buổi demo

1. Chuẩn bị domain đã thêm vào Cloudflare. Trên Windows, đặt `SESSION_COOKIE_SECURE=true` rồi khởi động lại FastAPI với lệnh trên.
2. Trong Cloudflare, mở **Networking → Tunnels**, tạo tunnel, chọn Windows và thực hiện lệnh cài connector do dashboard cấp trên máy chạy FastAPI. Lưu token của connector ngoài repository và ngoài `.env` của FastAPI.
3. Thêm **Published application** với hostname HTTPS của buổi demo và **Service URL** là `http://127.0.0.1:8000`. Giới hạn tunnel ở dịch vụ FastAPI. Giữ Vault và PostgreSQL ngoài các route công khai.
4. Truy cập hostname bằng HTTPS, kiểm tra trang đăng nhập và cookie `edusecure_session` có thuộc tính `Secure` sau khi đăng nhập. [Hướng dẫn Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/)

## Upload bằng trình duyệt

1. Trên GitHub, tạo repository mới, chọn **Private** và để trống các lựa chọn tạo sẵn README hoặc .gitignore.
2. Chọn **uploading an existing file** trong repository trống, hoặc **Add file → Upload files**. Trong File Explorer bật **View → Show → Hidden items**.
3. Mở **EduSecure_GitHub_Ready**, kéo **nội dung bên trong** lên trang upload. Giữ nguyên `static/` và `templates/`. Kiểm tra `main.py`, `.env.example` và `.gitignore` ở cấp gốc. Nếu trình duyệt bỏ qua tệp bắt đầu bằng dấu chấm, dùng **choose your files** để chọn riêng hai tệp đó, hoặc **Add file → Create new file** và dán đúng nội dung mẫu.
4. Đối chiếu danh sách trước khi commit. Chỉ chọn các tệp trong bản bàn giao, nhất là khi upload thủ công bằng trình duyệt. Nhập thông điệp, chọn **Commit changes**, rồi kiểm tra cây tệp và nhãn **Private**. [Hướng dẫn upload của GitHub](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository)
