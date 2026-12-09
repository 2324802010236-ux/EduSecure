# EduSecure

EduSecure là ứng dụng FastAPI quản lý hồ sơ sinh viên. Điện thoại và địa chỉ được mã hóa bằng AES-256-GCM với DEK riêng cho từng hồ sơ. Vault Transit bảo vệ DEK bằng KEK. PostgreSQL lưu bản mã, nonce, DEK đã bọc, tài khoản và audit log. Giao diện HTML/CSS/JavaScript hỗ trợ Admin/Viewer, 2FA cho tài khoản đã liên kết, cảnh báo và import Excel.

| Thành phần | Vị trí khi demo |
| --- | --- |
| Mã nguồn và cấu hình mẫu | Repository GitHub Private |
| FastAPI, giao diện và công cụ quản trị | Windows, `127.0.0.1:8000` |
| HashiCorp Vault Transit và KEK hiện hữu | Windows, `http://127.0.0.1:8200` |
| PostgreSQL | Máy local hoặc Supabase Free qua TLS |
| HTTPS công khai | Cloudflare Tunnel chuyển tiếp về FastAPI trên loopback |

