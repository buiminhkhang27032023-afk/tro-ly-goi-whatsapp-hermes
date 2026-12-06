# Thành phần bên thứ ba

Gói skill này **không chứa** mã nguồn các dự án dưới đây. Cài từ repo chính thức.

## Hermes Agent

- URL: https://github.com/NousResearch/hermes-agent
- Giấy phép: MIT
- Bản đã kiểm tra cùng skill: v0.23.6
- Vai trò: agent, gateway nhắn tin, API server cục bộ, cron

Trình cài đặt chính thức nằm trong repo đó. Không sao chép `install.sh` của Hermes vào gói này.

## hermes-whatsapp-voice

- URL: https://github.com/ashwanthbalakrishnan5/Hermes-whatsapp-voice
- Giấy phép: MIT
- Copyright: Ashwanth Balakrishnan
- Bản đã kiểm tra cùng skill: v0.2.2 (commit công bố trên GitHub Releases)
- Cài: `hermes plugins install ashwanthbalakrishnan5/hermes-whatsapp-voice --enable`
- Vai trò: cuộc gọi WhatsApp hai chiều (sidecar Rust, Gemini Live)

Plugin này dùng giao thức WhatsApp không chính thức. Đọc README và SECURITY của repo gốc trước khi dùng.

## whatsapp-rust

- URL: https://github.com/oxidezap/whatsapp-rust
- Giấy phép: MIT
- Vai trò: thư viện giao thức mà sidecar của plugin thoại dựa trên. Không cần clone trừ khi tự build sidecar từ source.
