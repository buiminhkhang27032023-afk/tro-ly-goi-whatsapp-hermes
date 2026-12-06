---
name: tro-ly-goi-whatsapp-hermes
description: Dùng khi cài đặt, vận hành, sửa hoặc tái triển khai trợ lý gọi WhatsApp hai chiều trên Hermes (plugin hermes-whatsapp-voice): chạy gateway/sidecar bằng tmux, gọi lại đến khi nghe, giao việc qua cuộc gọi, quét nhóm 17h đăng Reels, kiểm tra 21h, báo trực nhật, và cảnh báo lỗi quảng cáo.
---

# Trợ lý gọi WhatsApp (Hermes)

Skill này mô tả hệ thống trợ lý thoại hai chiều: chủ gọi số bot trên WhatsApp để giao việc, bot gọi lại để hỏi rõ hoặc báo cáo. Não là [Hermes Agent](https://github.com/NousResearch/hermes-agent); thoại là plugin [hermes-whatsapp-voice](https://github.com/ashwanthbalakrishnan5/Hermes-whatsapp-voice) (không vendor mã nguồn plugin trong repo này).

Giờ mặc định: **Asia/Bangkok (ICT, UTC+7)**. Nói chuyện với chủ bằng **tiếng Việt**, xưng hô theo `voice_instructions`.

Đọc [README.md](README.md) để cài đặt. Mẫu quy trình nằm ở [routines/](routines/). Script đã khử dữ liệu nhạy cảm: mọi số điện thoại, JID, id bot, id thư mục Drive lấy từ biến môi trường.

## Khi nào dùng skill này

- Cài mới hoặc dựng lại sau khi box được thay.
- Khởi động / restart `hgw` và `wvserve`.
- Gọi hoặc nhắn báo cáo cho chủ.
- Chạy hoặc sửa các quy trình 17h, 21h, webhook giao việc, trực nhật, lỗi QC.
- Chủ nói về trợ lý gọi WhatsApp, Hermes voice, hoặc "gọi lại đến khi nghe".

## Kiến trúc ngắn

| Thành phần | Cách chạy | Vai trò |
|---|---|---|
| Hermes gateway | tmux `hgw`: `hermes gateway run`, log tee vào `$HERMES_VOICE_LOG_DIR/gateway.log` | Nhắn tin WhatsApp (cầu Baileys), API server, cron |
| Sidecar thoại | tmux `wvserve`: `RUST_LOG=info hermes whatsapp-voice serve`, log tee vào `serve.log` | Cuộc gọi vào/ra, Gemini Live |
| Script hỗ trợ | `/home/box/hermes-tools/` | Gửi tin, gọi xếp hàng, sổ video, webhook việc QC |

Hai tiến trình **không có systemd** trên box kiểu này. Sau mỗi lần **box được thay**, phải start lại tmux (và pair lại nếu mất session trong `~/.hermes`).

## Cấu hình bắt buộc (dễ sai)

1. **Allowlist nhóm phải ghi trong `~/.hermes/config.yaml`**, không chỉ đặt biến môi trường:
   ```yaml
   whatsapp:
     unauthorized_dm_behavior: ignore
     group_policy: allowlist
     group_allow_from:
       - "<GROUP_JID>"
   ```
   `require_mention` mặc định là false — bot có thể trả lời trong nhóm được phép.

2. **`security.fake_ip_ranges: ["198.18.0.0/15"]`** — DNS proxy trên một số box trả IP giả trong dải này; thiếu dòng này thì Hermes chặn `drive.google.com` như URL nội bộ.

3. **`owner_number` phải là số tài khoản WhatsApp của chủ**, không phải một SIM thoại khác. Nếu hai số khác nhau, sidecar sẽ lỗi kiểu "no known LID" và gateway sẽ bỏ tin nhắn vì unauthorized. Có thể liệt kê cả hai trong `WHATSAPP_ALLOWED_USERS`, nhưng `owner_number` chỉ được là số WhatsApp.

4. Plugin thoại cần `GOOGLE_API_KEY` và `GEMINI_API_KEY` (cùng giá trị), cộng `API_SERVER_ENABLED=true` và `API_SERVER_KEY` để `ask_hermes` chạy trong cuộc gọi.

Mẫu: [config/config.example.yaml](config/config.example.yaml), [.env.example](.env.example), [config/tools.env.example](config/tools.env.example).

## Khởi động và restart

```bash
# Start
bash install/start-services.sh

# Restart (sau khi sửa config/.env, hoặc sau khi thay box)
bash install/restart-services.sh
```

Restart = `tmux kill-session` với `hgw` và `wvserve`, rồi `pkill -f whatsapp-bridge/bridge.js`, chờ vài giây, start lại.

Pair **hai** thiết bị liên kết trên số bot (đừng bỏ bước thoại):

1. Nhắn tin: `hermes whatsapp` — quét QR từ điện thoại bot.
2. Thoại: `hermes whatsapp-voice pair --phone <BOT_NUMBER>` — mã 8 ký tự hoặc QR.

Không commit QR, `auth.json`, `state.db`, hay log.

## Quy tắc gọi lại

Mọi cuộc gọi báo cáo hoặc hỏi rõ đều đi qua:

```bash
/home/box/hermes-tools/call_queued.sh "<lý do / tóm tắt ngắn bằng tiếng Việt>" &
```

`call_queued.sh` dùng `flock` rồi gọi `call_until_answered.sh`: gọi, chờ trạng thái, nếu `no_answer` / `rejected` / `failed` thì gọi lại sau 60 giây, tối đa **6 lần** (hạn chế nguy cơ bị WhatsApp hạn chế số).

**Cấm** xếp hàng bằng:

```bash
while pgrep -f call_until_answered.sh; do sleep 20; done
```

Mẫu này khớp chính tiến trình chờ, treo vô hạn, và từng làm mất nhiều cuộc gọi báo cáo.

Tin nhắn văn bản: `/home/box/hermes-tools/wa_send.sh "<nội dung>"`. Báo cáo đầy đủ thường gồm cả tin WhatsApp, cuộc gọi, và chat với chủ.

## Luồng giao việc qua cuộc gọi

1. Chủ gọi số bot, nói việc bằng tiếng Việt.
2. Voice (theo `voice_instructions`) ghi nguyên văn, hoặc webhook `fb_ads_task.py` đưa việc vào routine.
3. Routine [routines/webhook-giao-viec-cuoc-goi.md](routines/webhook-giao-viec-cuoc-goi.md):
   - Bỏ qua việc gắn `[TEST]`.
   - Việc chưa rõ (làm gì, camp nào, tài khoản nào, bao nhiêu tiền) → **gọi lại hỏi**, không chuyển bot khác.
   - Việc đã rõ → chuyển **nguyên văn** cho bot đúng (mặc định bot quảng cáo `<ADS_BOT_ID>`).
   - Khi bot đó trả lời → `wa_send.sh` + `call_queued.sh` + chat.

## Quy trình 17:00 và 21:00 (video)

Chi tiết: [routines/17h-quet-va-dang-video.md](routines/17h-quet-va-dang-video.md), [routines/21h-kiem-tra-video-con-lai.md](routines/21h-kiem-tra-video-con-lai.md).

Tóm tắt 17:00:

1. `scan_group_videos.py scan` — lấy link Drive từ `~/.hermes/state.db`.
2. Folder mới: liệt kê bằng Google Drive connector, `scan_group_videos.py add ...`.
3. `scan_group_videos.py pick 3` — đếm mọi video có `assigned_date` = hôm nay (**mọi trạng thái**) để không chọn trùng.
4. Giao link cho bot đăng bài `<POSTING_BOT_ID>`: Reels trên tất cả Page đang chạy, caption theo nội dung video.
5. **16:9 so với 9:16:** nguồn thường là ngang 16:9; Reels chuẩn dọc 9:16, video ngang không kín màn hình — nêu trong báo cáo, không tự crop trừ khi được yêu cầu.
6. **Fallback Meta Business Suite** nếu đăng bằng API/composer Page thất bại.
7. `mark <id> posted|failed` (kèm URL Reel hoặc lý do). Tự thử lại lỗi.
8. Luôn gọi + WhatsApp + chat, đăng được hay lỗi đều báo. Hết video pending thì xin chủ thêm link.

21:00: kiểm tra việc còn tồn (`assigned` chưa posted, `failed`), thử lại, không vượt hạn mức 3 video/ngày, rồi báo cáo.

Lệnh sổ cái:

```bash
scan_group_videos.py scan
scan_group_videos.py add '<json>' [--folder-id --folder-url]
scan_group_videos.py pick 3
scan_group_videos.py mark <file_id> posted|failed|pending [ghi chú]
scan_group_videos.py status
```

## Trực nhật và lỗi quảng cáo

- Bot trực nhật `<DUTY_BOT_ID>` nhắn kết quả khoảng 9:15 Thứ 2–Thứ 7 → `wa_send.sh` + gọi tóm tắt. Mẫu: [routines/bao-cao-truc-nhat.md](routines/bao-cao-truc-nhat.md).
- Tin bắt đầu bằng `[LỖI QC FACEBOOK]` → gọi ngay (tóm tắt) và đăng **toàn bộ** lỗi trên chat. Mẫu: [routines/canh-bao-loi-qc-facebook.md](routines/canh-bao-loi-qc-facebook.md).

## An toàn khi đóng gói / đẩy git

Không đưa vào git: khóa API, token, số điện thoại thật, JID nhóm, id Drive, id bot/agent, `state.db`, QR, log, ledger đã điền, nội dung `.env`. Chạy `scripts/check-sanitize.sh` trước khi đẩy remote. Skill này **không tự đẩy** lên GitHub.
