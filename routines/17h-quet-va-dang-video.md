# Quy trình 17:00 — Quét nhóm, chọn 3 video, đăng Reels

Lịch: **17:00 mỗi ngày** (giờ Việt Nam, Asia/Bangkok, UTC+7).

Mục tiêu: lấy link Google Drive từ nhóm WhatsApp đã cho phép, chọn tối đa 3 video chưa đăng trong ngày, giao bot đăng bài đăng Reels lên tất cả Page đang chạy, viết caption theo nội dung từng video, rồi gọi + nhắn WhatsApp + nhắn chat báo cáo kết quả.

## Chuẩn bị

- Gateway `hgw` và sidecar `wvserve` đang chạy.
- Đã đặt `HERMES_GROUP_JID` trong `/home/box/hermes-tools/.env`.
- Có kết nối Google Drive (connector) để liệt kê file trong thư mục.
- Biết id bot đăng bài: `<POSTING_BOT_ID>`.
- Script: `/home/box/hermes-tools/scan_group_videos.py`, `wa_send.sh`, `call_queued.sh`.

## Các bước

1. **Quét link Drive trong nhóm**
   ```bash
   /home/box/hermes-tools/scan_group_videos.py scan
   ```
   Nguồn chính: `~/.hermes/state.db` (tin nhắn nhóm Hermes đã nhận). Bổ sung từ log gateway nếu cần.

2. **Thêm file từ thư mục mới**
   - Với mỗi folder Drive mới (chưa có trong ledger): dùng connector Google Drive `list_folder` (hoặc tương đương) để lấy danh sách file video.
   - Không bịa file id. Chỉ thêm file thật từ Drive.
   ```bash
   /home/box/hermes-tools/scan_group_videos.py add @/tmp/drive-files.json \
     --folder-id '<DRIVE_FOLDER_ID>' \
     --folder-url 'https://drive.google.com/drive/folders/<DRIVE_FOLDER_ID>'
   ```

3. **Chọn video trong ngày**
   ```bash
   /home/box/hermes-tools/scan_group_videos.py pick 3
   ```
   Script đếm mọi video có `assigned_date` = hôm nay (**mọi trạng thái**: pending đã gán, assigned, posted, failed) rồi chỉ chọn thêm cho đủ 3. Không chọn trùng lần 2 trong cùng ngày. Nếu hôm nay đã đủ 3, `picked` = 0 và `today_videos` liệt kê các video đã gán.

4. **Nếu không còn video pending và hôm nay chưa có việc để đăng**
   - Nhắn WhatsApp, gọi (`call_queued.sh`) và nhắn chat: xin chủ gửi thêm link Drive vào nhóm.

5. **Giao bot đăng bài**
   - Gửi nguyên link Drive (và tên file) của các video trong `today_videos` chưa `posted` cho bot `<POSTING_BOT_ID>`.
   - Yêu cầu: đăng thành Reels trên **tất cả Page đang chạy**, viết caption theo nội dung từng video (xem video trước khi viết).
   - Nhắc bot:
     - **Khung hình:** nhiều file nguồn là **16:9 ngang**, Reels chuẩn là **9:16 dọc**. Video ngang sẽ không kín màn hình điện thoại — ghi rõ trong báo cáo, không tự crop trừ khi chủ đã yêu cầu.
     - **Fallback:** nếu đăng bằng công cụ/API hay composer Page bị lỗi, chuyển sang **Meta Business Suite** (trình duyệt đã đăng nhập) để đăng nốt, rồi trả lại link Reel.
     - Kiểm tra trùng trên Page trước khi đăng (không đăng lại video đã có).

6. **Khi bot đăng bài trả kết quả**
   - Đánh dấu ledger:
     ```bash
     /home/box/hermes-tools/scan_group_videos.py mark '<FILE_ID>' posted 'Reel: <URL_PAGE_1>; <URL_PAGE_2>; ...'
     /home/box/hermes-tools/scan_group_videos.py mark '<FILE_ID>' failed '<lý do>'
     ```
   - Tự sửa / thử lại các bản failed (gồm fallback Business Suite). Vẫn đánh dấu kết quả cuối.

7. **Luôn báo cáo cho chủ** — đã đăng hay lỗi đều phải báo:
   - Tin WhatsApp: `/home/box/hermes-tools/wa_send.sh "<báo cáo đủ link>"`
   - Gọi đọc tóm tắt ngắn: chạy nền
     ```bash
     /home/box/hermes-tools/call_queued.sh "<tóm tắt ngắn, tiếng Việt>" &
     ```
   - Và nhắn kết quả trên chat với chủ.

## Cấm

- Không dùng vòng `while pgrep -f call_until_answered.sh` để xếp hàng cuộc gọi (lệnh này khớp chính nó và treo vô hạn). Chỉ dùng `call_queued.sh` (flock).
- Không đẩy khóa API, số điện thoại hay JID vào chat công khai / log commit.
