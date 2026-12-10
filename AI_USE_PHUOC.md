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