# Relay Messaging Providers

| Provider ID | Target | Text | Image | Video | Document | Media Group | Caption | Template |
|---|---|---|---|---|---|---|---|---|
| `whatsapp_web` | `PHONE_TARGET` | Yes | Yes | Yes | Yes | No | Yes | No |
| `telegram_bot` | `CHAT_ID_TARGET` | Yes | Yes | Yes | Yes | Yes | Yes | No |
| `whatsapp_cloud` | `PHONE_TARGET` | Yes | Yes | Yes | Yes | No | Yes | Yes |

## Telegram Bot API Constraints
- `telegram_bot` **cannot** initiate conversations with arbitrary imported phone numbers. A known `telegram_chat_id` is required.
- Albums (`MEDIA_GROUP`) cannot mix `document` with `photo`/`video`.
