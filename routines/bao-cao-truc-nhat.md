# Quy trình — Nhận kết quả trực nhật và gọi báo cáo

Kích hoạt: bot quản lý lịch trực nhật (`<DUTY_BOT_ID>`) nhắn kết quả, khoảng **9:15** (giờ Việt Nam) các **ngày trực Thứ 2–Thứ 7**.

Nội dung đến thường gồm: ai trực, việc gì, đã làm chưa.

## Các bước

1. Nhận tin từ bot trực nhật. Không cần chủ xác nhận lại từng lần.

2. Gửi nguyên ý kết quả qua WhatsApp cho chủ:
   ```bash
   /home/box/hermes-tools/wa_send.sh "<kết quả trực nhật, đủ ý>"
   ```

3. Gọi WhatsApp, đọc **tóm tắt ngắn** (ai trực, đã xong / chưa trả lời):
   ```bash
   /home/box/hermes-tools/call_queued.sh "<tóm tắt ngắn kết quả trực nhật>" &
   ```

4. Nên đăng thêm kết quả trên chat với chủ.

5. Nếu bài test được gắn `[TEST]` và chủ đang chờ cuộc gọi thử: vẫn nhắn + gọi, **nói rõ đây là bản test**.

6. Nếu không gửi được tin / không gọi được: nhắn lại bot trực nhật (`<DUTY_BOT_ID>`, priority false) để họ biết kênh này lỗi.

Không dùng `while pgrep -f call_until_answered.sh`.
