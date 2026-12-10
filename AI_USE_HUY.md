# KHAI BÁO SỬ DỤNG AI

## 1. Thông tin thành viên

- Họ và tên: Huỳnh Hoàng Huy
- MSSV: 2324802010236
- Nhóm: 06
- Học phần: Điện toán đám mây (LING042)
- Dự án: EduSecure
- Vai trò: Trưởng nhóm
- Nhánh kiểm thử: `huy/test-crypto`

## 2. Công cụ AI sử dụng

- ChatGPT của OpenAI.

## 3. Nội dung được AI hỗ trợ

- Phân tích kiến trúc Hybrid Cloud của EduSecure.
- Giải thích cơ chế AES-256-GCM, Envelope Encryption, DEK, KEK và Vault Transit.
- Hỗ trợ xây dựng mã nguồn kiểm thử mã hóa và giải mã hồ sơ sinh viên.
- Hỗ trợ xây dựng các bài kiểm thử phát hiện ciphertext, nonce và wrapped DEK bị thay đổi.
- Hướng dẫn kiểm thử với Vault mô phỏng và Vault thực tế.
- Hướng dẫn sử dụng Git, tạo nhánh, commit, Pull Request và tag phiên bản bài nộp.

## 4. Kiểm tra và xác minh của thành viên

- Thực hiện các thao tác Git trên máy tính cá nhân, sử dụng danh tính Git của mình.
- Tạo tệp `tests/test_crypto.py` và chạy kiểm thử bằng Pytest.
- Kiểm tra quá trình mã hóa và giải mã với dữ liệu thử nghiệm.
- Kiểm tra khả năng từ chối dữ liệu bị thay đổi bằng cách sửa byte trong ciphertext, nonce hoặc wrapped DEK.
- Chạy kiểm thử với Vault mô phỏng và Vault thực tế.
- Tạo commit `242e36c` và Pull Request #1 để thành viên khác kiểm tra chéo.

## 5. Kết quả kiểm thử

- Python: 3.12.10.
- Pytest: 9.2.0.

| Nội dung kiểm thử | Kết quả |
| --- | --- |
| Mã hóa và giải mã hợp lệ | PASS |
| Thay đổi ciphertext số điện thoại | PASS |
| Thay đổi ciphertext địa chỉ | PASS |
| Thay đổi nonce số điện thoại | PASS |
| Thay đổi nonce địa chỉ | PASS |
| Thay đổi wrapped DEK | PASS |
| Tổng cộng | 6/6 PASS |

- Kiểm thử với Vault mô phỏng: 6/6 PASS trong 0,48 giây.
- Kiểm thử với Vault thực tế: 6/6 PASS trong 0,44 giây.

Kết quả PASS của các bài kiểm thử dữ liệu bị thay đổi có nghĩa là hệ thống đã từ chối giải mã đúng như mong đợi.

Các bài kiểm thử sử dụng dữ liệu thử nghiệm, không kiểm thử trực tiếp việc sửa hồ sơ trên cơ sở dữ liệu Supabase thật. Kết quả này không thay thế kiểm thử tích hợp toàn bộ hệ thống.

## 6. Trách nhiệm của thành viên

AI được sử dụng để hỗ trợ xây dựng mã nguồn, tài liệu và giải thích kỹ thuật. Thành viên chịu trách nhiệm đọc, hiểu, kiểm tra và xác minh nội dung được AI hỗ trợ trước khi đưa vào repository.

Kết quả kiểm thử được xác nhận bằng việc chạy thực tế trên máy tính cá nhân. Không tạo minh chứng giả, không commit thay thành viên khác và không đưa mật khẩu, token, khóa bí mật hoặc dữ liệu sinh viên thật vào repository.
