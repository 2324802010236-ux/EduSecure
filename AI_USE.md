# EduSecure - Khai bao su dung AI cua nhom 6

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

---

# Khai báo sử dụng AI - Ngô Sỷ Minh Phước

- Họ và tên: Ngô Sỷ Minh Phước
- MSSV: 2324802010325
- Nhóm: 06 - EduSecure
- Công cụ AI sử dụng: ChatGPT

## Nội dung sử dụng AI

- Hỗ trợ phân tích mã nguồn xác thực và phân quyền người dùng.
- Hỗ trợ xây dựng các bài kiểm thử tự động bằng pytest.
- Hỗ trợ xây dựng bài kiểm thử xác thực hai yếu tố TOTP.
- Hỗ trợ cấu hình GitHub Actions CI.
- Hỗ trợ xử lý lỗi Python, PATH và các lệnh Git.

## Phương pháp kiểm chứng

- Đối chiếu mã kiểm thử với mã nguồn thực tế của EduSecure.
- Chạy kiểm thử trực tiếp trên máy cá nhân bằng Python 3.12.10 và pytest 9.2.0.
- Kiểm tra kết quả 9 bài test xác thực, phân quyền và 6 bài test bảo mật 2FA.
- Chạy lại toàn bộ 15 bài kiểm thử, kết quả đều thành công.
- Kiểm tra workflow CI trên GitHub sau khi tạo Pull Request.

## Kết quả

15/15 bài kiểm thử thành công trên máy cá nhân. Các bài kiểm thử sử dụng dữ liệu giả lập, không truy cập cơ sở dữ liệu thực tế.

Người thực hiện và kiểm chứng: Ngô Sỷ Minh Phước.

---

\# KHAI BÁO SỬ DỤNG AI



\## 1. Thông tin thành viên



\- Họ và tên: Phan Thanh Thuận

\- MSSV: 2324802010363

\- Nhóm: 06

\- Dự án: EduSecure

\- Nhánh phát triển: thuan-docs-config



\## 2. Công cụ AI sử dụng



\- ChatGPT của OpenAI.



\## 3. Nội dung được AI hỗ trợ



\- Hướng dẫn cài đặt Git và Python 3.12 trên Windows.

\- Hướng dẫn sử dụng Git, Branch, Commit và Pull Request.

\- Hỗ trợ xây dựng mã nguồn kiểm thử PostgreSQL và bảo mật TLS.

\- Hỗ trợ hoàn thiện tài liệu README.md.

\- Hỗ trợ rà soát .gitignore.

\- Hỗ trợ bổ sung hướng dẫn trong .env.example.

\- Hỗ trợ soạn nội dung khai báo sử dụng AI.



\## 4. Kiểm tra và xác minh của thành viên



Phan Thanh Thuận trực tiếp thực hiện các thao tác trên máy tính cá nhân, bao gồm:



\- Cài đặt Git và Python 3.12.10.

\- Clone repository EduSecure.

\- Cấu hình danh tính Git cá nhân.

\- Tạo nhánh thuan-docs-config.

\- Tạo môi trường Python và cài đặt thư viện.

\- Chạy lại 6 bài kiểm thử mã hóa của nhóm: 6/6 PASS.

\- Tạo và chạy 10 bài kiểm thử PostgreSQL và TLS: 10/10 PASS.

\- Chỉnh sửa README.md và kiểm tra bằng git diff --check.

\- Kiểm tra các quy tắc loại trừ bằng git check-ignore.

\- Tạo các commit bằng danh tính Git cá nhân.



\## 5. Kết quả kiểm thử



\- Python: 3.12.10.

\- Pytest: 9.2.0.

\- Kiểm thử mã hóa: 6 passed trong 4,23 giây.

\- Kiểm thử PostgreSQL và TLS: 10 passed trong 4,70 giây.



Các bài kiểm thử PostgreSQL sử dụng Mock để kiểm tra

tham số kết nối và khả năng từ chối cấu hình không an toàn.



Không kết nối đến Supabase thật và không sử dụng

mật khẩu hoặc token của môi trường production.



\## 6. Trách nhiệm của thành viên



Thành viên có trách nhiệm đọc, hiểu, kiểm tra và xác minh

nội dung do AI hỗ trợ trước khi đưa vào repository.



AI hỗ trợ xây dựng mã nguồn và tài liệu.

Các kết quả kiểm thử được xác nhận bằng việc chạy thực tế

trên máy tính cá nhân của thành viên.
