# Quy trình 21:00 — Kiểm tra video còn tồn / đăng dở

Lịch: **21:00 mỗi ngày** (giờ Việt Nam, Asia/Bangkok, UTC+7).

Mục tiêu: rà sổ ledger sau lượt 17:00, xử lý video còn tồn, thử lại lỗi, rồi gọi + nhắn WhatsApp + nhắn chat báo cáo. Không chọn thêm lượt mới vượt quá 3 video/ngày.

## Các bước

1. Xem sổ:
   ```bash
   /home/box/hermes-tools/scan_group_videos.py status
   ```

2. Lọc việc còn tồn của hôm nay (`assigned_date` = hôm nay):
   - `assigned` nhưng chưa `posted` — hỏi/nhắc bot đăng bài, hoặc tự kiểm tra Page/Reels.
   - `failed` — tìm nguyên nhân, thử lại (kể cả fallback Meta Business Suite). Nhớ video 16:9 không kín khung Reels 9:16, đây không phải lỗi đăng nếu Reel đã lên.
   - Thiếu so với hạn mức 3 mà ledger vẫn còn `pending` — chỉ xảy ra nếu lượt 17:00 chưa chọn đủ (ví dụ lúc đó chưa list được folder). Có thể chạy `pick 3` (script sẽ không chọn vượt quá phần còn thiếu của hôm nay).

3. Cập nhật ledger bằng `mark ... posted|failed|pending` kèm ghi chú / link Reel.

4. Nếu **không còn video pending** và hôm nay không còn việc tồn: nhắn + gọi xin chủ gửi thêm link Drive vào nhóm.

5. **Luôn báo cáo** (kể cả khi mọi thứ đã xong từ 17:00, hoặc khi không có gì để làm):
   - `wa_send.sh` nội dung đủ
   - `call_queued.sh` tóm tắt ngắn (chạy nền)
   - nhắn chat với chủ

Không dùng vòng `pgrep -f call_until_answered.sh`.
