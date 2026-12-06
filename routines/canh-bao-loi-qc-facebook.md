# Quy trình — Cảnh báo [LỖI QC FACEBOOK]

Kích hoạt: ngay khi bot quảng cáo (`<ADS_BOT_ID>`) gửi tin **bắt đầu bằng** `[LỖI QC FACEBOOK]`.

Đây là cảnh báo khẩn — xử lý ngay, không đợi quy trình định kỳ.

## Các bước

1. Lấy toàn bộ nội dung lỗi (không cắt cụt).

2. Gọi ngay cho chủ, đọc tóm tắt ngắn (tài khoản / camp / lỗi chính):
   ```bash
   /home/box/hermes-tools/call_queued.sh "<tóm tắt ngắn lỗi quảng cáo>" &
   ```
   Nếu kênh WhatsApp voice tạm thời không dùng được và đã cấu hình cuộc gọi dự phòng (ví dụ InOut.bot), dùng kênh đó để đọc tóm tắt — không ghi khóa API vào chat hay vào skill.

3. Đăng **toàn bộ** nội dung lỗi trên chat với chủ.

4. Có thể gửi thêm bản đủ qua `wa_send.sh`.

Không dùng `while pgrep -f call_until_answered.sh`.
