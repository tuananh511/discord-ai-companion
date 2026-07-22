# Airi — Discord AI Companion

AI tham gia voice channel Discord như một người chơi bình thường: không wake
word, lắng nghe cuộc hội thoại, thỉnh thoảng chen vào khi phù hợp.

Xem chi tiết vision/kiến trúc/roadmap trong [`project_memory.md`](./project_memory.md).

## Trạng thái hiện tại

- **P0 — Architecture:** ✅ Xong (Python-only, asyncio, event-based modules, config.json, faster-whisper)
- **P1 — Discord Voice:** ✅ Xong (join/leave voice, nhận audio per-speaker, cắt utterance bằng VAD)
- **P2 — Speech To Text:** ✅ Xong (faster-whisper, CPU-only, model configurable qua config.json)
- P3–P9: chưa bắt đầu

## Setup

```bash
uv sync
cp config/config.example.json config/config.json
# điền bot_token vào config/config.json
```

Model STT ("base" mặc định) sẽ tự tải về từ Hugging Face ở lần chạy đầu tiên
— cần có mạng lúc đó. Đổi model (small/medium/...) hoặc device bằng cách sửa
block `"stt"` trong `config/config.json`, không cần sửa code.

Bot Discord cần:
- Intent: `Server Members` không bắt buộc, nhưng `Voice States` và `Message Content` phải bật trong Developer Portal
- Permissions: Connect, Speak, Use Voice Activity

## Chạy

```bash
uv run main.py
```

Vào 1 voice channel trên Discord, gõ lệnh slash `/join`. Nói chuyện thử —
mỗi "lượt nói" sau khi VAD phát hiện im lặng sẽ được STT transcribe, log ra
console, và (nếu `debug_utterances_enabled: true` trong config) ghi ra
`debug_utterances/<speaker_id>_<timestamp>.wav` + `.txt` tương ứng để đối
chiếu transcribe có đúng không.

Gõ `/leave` để bot rời voice.

## Cấu trúc

```
main.py                 entrypoint
config/                 config.json (JSON, không dùng UI cấu hình)
core/                   Discord bot + voice connection management
audio/                  nhận audio, VAD, resample -> AudioChunkEvent
stt/                    faster-whisper -> TranscriptEvent (P2)
llm/  tts/               (P3-P4, chưa code)
conversation/            Conversation Manager (P5)
personality/             system prompt Airi (P6)
memory/                  SQLite (P7)
gui/                     desktop launcher (P8)
```

## Nguyên tắc dự án

- Human-like > Smart
- Speak less, speak better
- Cost thấp, local-first, modular
- Không phải trợ lý kiểu Siri — mục tiêu là "trong voice có thêm một người"
