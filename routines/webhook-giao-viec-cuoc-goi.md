# Quy trình webhook — Nhận việc giao qua cuộc gọi WhatsApp

Kích hoạt: webhook nhận việc từ cuộc gọi thoại (Hermes voice / `ask_hermes` / `fb_ads_task.py`), hoặc routine tương đương khi có payload việc mới.

Mục tiêu: chuyển đúng việc cho bot phụ trách (mặc định bot quảng cáo Facebook), rồi báo cáo lại cho chủ bằng tin WhatsApp, cuộc gọi và chat.

## Các bước

1. Đọc nguyên văn nội dung việc (và `call_id` nếu có). Không diễn giải lại khi chuyển giao.

2. **Bỏ qua việc gắn nhãn `[TEST]`** — không chuyển cho bot quảng cáo, không gọi báo cáo (trừ khi chủ đang yêu cầu một bài test tường minh ở kênh khác).

3. **Nếu việc chưa rõ** (làm gì, chiến dịch nào, tài khoản nào, bao nhiêu tiền / ngân sách):
   - **Không** chuyển cho bot khác.
   - Gọi lại chủ để hỏi cho rõ:
     ```bash
     /home/box/hermes-tools/call_queued.sh "<câu hỏi ngắn, tiếng Việt>" &
     ```
   - Có thể gửi thêm tin WhatsApp với câu hỏi.

4. **Nếu việc đã rõ:** chuyển nguyên văn cho bot đúng việc, ví dụ bot quảng cáo `<ADS_BOT_ID>` (priority phù hợp để bot đó xử lý). Mở đầu có thể giữ tiền tố "Giao bot quảng cáo" nếu voice đã thêm.

5. **Khi bot đó trả kết quả:**
   - Gửi tin WhatsApp: `/home/box/hermes-tools/wa_send.sh "<kết quả>"`
   - Gọi đọc tóm tắt: `/home/box/hermes-tools/call_queued.sh "<tóm tắt kết quả>" &`
   - Nhắn kết quả trên chat với chủ.

## Cấm

- Không tự ý bỏ qua bước gọi lại khi việc mơ hồ.
- Không dùng `while pgrep -f call_until_answered.sh`.
- Không chuyển việc sang bot khác nếu chưa rõ yêu cầu.
