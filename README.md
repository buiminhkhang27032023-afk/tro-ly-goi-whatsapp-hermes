# Trợ lý gọi WhatsApp (Hermes)

Gói skill tái sử dụng để dựng **trợ lý thoại hai chiều trên WhatsApp**: chủ gọi số bot để giao việc, bot nhắn tin và gọi lại để hỏi rõ hoặc báo cáo kết quả.

Não hệ thống là [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT, Nous Research). Phần thoại là plugin [hermes-whatsapp-voice](https://github.com/ashwanthbalakrishnan5/Hermes-whatsapp-voice) (MIT, Ashwanth Balakrishnan; sidecar dựa trên [whatsapp-rust](https://github.com/oxidezap/whatsapp-rust)). **Không vendor** mã nguồn các repo đó — cài từ URL chính thức.

Tài liệu và `SKILL.md` viết bằng tiếng Việt. Comment trong script có thể bằng tiếng Anh.

Đã kiểm tra với Hermes Agent v0.23.6 và plugin hermes-whatsapp-voice v0.2.2. Xem phiên bản mới hơn trên repo gốc trước khi cài.

## Skill bao gồm gì

- Chạy gateway (`tmux hgw`) và sidecar thoại (`tmux wvserve`), kể cả sau khi box bị thay.
- Gọi lại đến khi chủ nghe (tối đa 6 lần, cách 60 giây), xếp hàng bằng `flock`.
- Giao việc từ cuộc gọi cho bot khác, hỏi lại nếu chưa rõ, bỏ qua `[TEST]`.
- Quy trình 17:00 quét nhóm lấy link Drive, chọn 3 video/ngày, đăng Reels, kiểm tra 21:00.
- Nhận báo cáo trực nhật và cảnh báo `[LỖI QC FACEBOOK]`.

Bắt đầu từ [SKILL.md](SKILL.md). Mẫu prompt quy trình: [routines/](routines/).

## Cảnh báo

Plugin thoại dùng **giao thức WhatsApp không chính thức** (thiết bị liên kết). WhatsApp có thể hạn chế hoặc khóa số. Hãy dùng số bot có thể chấp nhận mất. Giới hạn 6 lần gọi lại chính là để giảm rủi ro này.

## Cấu trúc repo

```
SKILL.md                          # Công thức vận hành cho agent
README.md
LICENSE                           # MIT cho phần gốc của gói này
docs/THIRD_PARTY.md               # Giấy phép / URL upstream
.env.example                      # Mẫu ~/.hermes/.env (không có giá trị thật)
config/
  config.example.yaml             # Đoạn cần merge vào ~/.hermes/config.yaml
  tools.env.example               # Mẫu /home/box/hermes-tools/.env
  voice_instructions.example.txt
  fb_ads_accounts.example.json
install/
  install-tools.sh
  apply-config.py
  start-services.sh
  stop-services.sh
  restart-services.sh
scripts/
  wa_send.sh
  call_until_answered.sh
  call_queued.sh
  scan_group_videos.py
  fb_ads_task.py
  fb_ads_status.py
  lib_env.sh
  check-sanitize.sh
routines/                         # Mẫu prompt quy trình
```

## Cài đặt

### 1. Hermes Agent

Làm theo tài liệu chính thức: <https://github.com/NousResearch/hermes-agent>. Bản cài đặt chuẩn đưa `hermes` vào `~/.local/bin`.

Điền khóa Gemini vào `~/.hermes/.env` (`chmod 600`). Đặt **cùng một giá trị** cho `GOOGLE_API_KEY` và `GEMINI_API_KEY`. Bật API server cục bộ:

```
API_SERVER_ENABLED=true
API_SERVER_KEY=<chuỗi bí mật dài>
WHATSAPP_ENABLED=true
WHATSAPP_MODE=bot
WHATSAPP_ALLOWED_USERS=<OWNER_NUMBER>
```

Mẫu: [.env.example](.env.example). Chọn model Gemini còn hỗ trợ, có tool calling (`hermes doctor`, `hermes model`). Không in khóa ra chat hay log.

### 2. Plugin thoại

```bash
hermes plugins install ashwanthbalakrishnan5/hermes-whatsapp-voice --enable
```

Repo: <https://github.com/ashwanthbalakrishnan5/Hermes-whatsapp-voice>. Sidecar prebuilt được tải khi `pair` / `serve` / `install`. Cần Linux hoặc macOS.

### 3. Merge cấu hình

Copy [config/config.example.yaml](config/config.example.yaml) vào `~/.hermes/config.yaml` (merge, **không** ghi đè cả file). Hai điểm bắt buộc:

- `whatsapp.group_policy: allowlist` và `group_allow_from: ["<GROUP_JID>"]` — **phải nằm trong yaml**. Chỉ đặt biến môi trường thì Hermes **không** đọc nhóm.
- `security.fake_ip_ranges: ["198.18.0.0/15"]` — tránh bị chặn link Drive vì DNS proxy trả IP giả.

Có thể chạy `python3 install/apply-config.py` sau khi đã điền `HERMES_OWNER_NUMBER` và `HERMES_GROUP_JID`. Script tạo bản sao `.bak-...` rồi ghi lại yaml (**mất comment** trong file gốc).

`owner_number` phải là **số tài khoản WhatsApp** của chủ (có dấu +). Nếu khác số SIM thoại, cuộc gọi đi sẽ thất bại (không tìm được LID) và tin nhắn bị coi là unauthorized.

### 4. Script hỗ trợ

```bash
bash install/install-tools.sh
# sửa /home/box/hermes-tools/.env (chmod 600)
```

### 5. Số bot và pair

1. Chuẩn bị SIM / máy phụ, cài WhatsApp, đăng ký số bot `<BOT_NUMBER>`.
2. Liên kết nhắn tin: `hermes whatsapp` (QR trên terminal nhìn thấy được, quét từ máy bot).
3. Liên kết thoại (khe thiết bị **thứ hai**, không bỏ):  
   `hermes whatsapp-voice pair --phone <BOT_NUMBER>` (mã 8 ký tự hoặc QR).
4. Start dịch vụ:

```bash
bash install/start-services.sh
```

Gateway có thể yêu cầu cài cầu Baileys (`@whiskeysockets/baileys`, `protobufjs`) — chỉ duyệt trên máy của bạn, không nhúng vào git.

5. Thử: chủ gọi số bot; chiều đi: `hermes whatsapp-voice call "test"`.

### 6. Sau khi thay box

Home `~/.hermes` có thể còn session, nhưng **tmux không tự chạy lại**. Chạy `bash install/restart-services.sh`. Nếu mất session/pair thì pair lại hai bước ở trên.

## Dùng hàng ngày

Xem [SKILL.md](SKILL.md). Tóm tắt lệnh:

```bash
# Nhắn cho chủ
/home/box/hermes-tools/wa_send.sh "Nội dung"

# Gọi báo cáo / hỏi (xếp hàng an toàn, tối đa 6 lần)
/home/box/hermes-tools/call_queued.sh "Tóm tắt ngắn bằng tiếng Việt" &

# Sổ video
/home/box/hermes-tools/scan_group_videos.py scan
/home/box/hermes-tools/scan_group_videos.py pick 3
/home/box/hermes-tools/scan_group_videos.py status
```

**Không bao giờ** chờ cuộc gọi trước bằng `while pgrep -f call_until_answered.sh` — vòng này khớp chính nó và treo vô hạn.

Tạo routine trên nền tảng agent từ các file trong [routines/](routines/), điền placeholder `<ADS_BOT_ID>`, `<POSTING_BOT_ID>`, `<DUTY_BOT_ID>`.

## Đẩy lên GitHub

Gói này đã `git init` sẵn để đẩy, nhưng **không tự push**. Trước khi thêm remote:

```bash
bash scripts/check-sanitize.sh
```

Không commit `.env`, ledger, QR, log, `state.db`, hay file đã điền số/id thật.

## Giấy phép

Phần gốc (script, mẫu cấu hình, tài liệu) — MIT, xem [LICENSE](LICENSE). Thành phần bên thứ ba — [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).
