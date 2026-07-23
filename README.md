# Airi — Discord AI Companion

AI tham gia voice channel Discord như một người chơi bình thường: không wake
word, lắng nghe cuộc hội thoại, thỉnh thoảng chen vào khi phù hợp.

Xem chi tiết vision/kiến trúc/roadmap trong [`project_memory.md`](./project_memory.md).

## Trạng thái hiện tại

- **P0 — Architecture:** ✅ Xong (Python-only, asyncio, event-based modules, config.json, faster-whisper)
- **P1 — Discord Voice:** ✅ Xong (join/leave voice, nhận audio per-speaker, cắt utterance bằng VAD)
- **P2 — Speech To Text:** ✅ Xong (faster-whisper, CPU-only, model configurable qua config.json)
- **P3 — Gemini:** ✅ Xong (google-genai SDK, gọi Gemini cho mọi transcript không rỗng — verify roundtrip, CHƯA có Decision Engine)
- **P4 — Voice Output:** ✅ Xong (edge-tts tổng hợp giọng nữ tiếng Việt, phát ra voice channel qua FFmpegPCMAudio)
- **P5 — Conversation Manager:** ✅ Xong (buffer hội thoại ngắn hạn + Decision Engine rule-based — Airi không còn trả lời mọi câu nữa)
- P6–P9: chưa bắt đầu

## Setup

```bash
uv sync
cp config/config.example.json config/config.json
# điền bot_token + api_key (Gemini) vào config/config.json
```

Model STT ("base" mặc định) sẽ tự tải về từ Hugging Face ở lần chạy đầu tiên
— cần có mạng lúc đó. Đổi model STT (small/medium/...), device, model
Gemini, giọng TTS, hoặc tần suất Airi chen vào hội thoại bằng cách sửa
block `"stt"` / `"llm"` / `"tts"` / `"conversation"` trong `config/config.json`,
không cần sửa code.

**FFmpeg bắt buộc phải cài sẵn trên máy** (không phải pip package) —
`discord.FFmpegPCMAudio` (P4, phát TTS ra voice) gọi tới binary `ffmpeg`
qua PATH để decode mp3 và encode thành PCM Discord cần.

edge-tts không cần API key (free, gọi tới server Microsoft), nhưng
**cần có mạng ra ngoài** lúc phát mỗi câu trả lời.

Bot Discord cần:
- Intent: `Server Members` không bắt buộc, nhưng `Voice States` và `Message Content` phải bật trong Developer Portal
- Permissions: Connect, Speak, Use Voice Activity

## Chạy

```bash
uv run main.py
```

Vào 1 voice channel trên Discord, gõ lệnh slash `/join`. Nói chuyện thử —
mỗi "lượt nói" sau khi VAD phát hiện im lặng sẽ được STT transcribe, đưa
qua Conversation Manager: nếu gọi tên "Airi" (cấu hình qua `bot_name`)
hoặc trúng xác suất chime-in ngẫu nhiên (`chime_in_probability`, mặc định
thấp) — và đã qua `cooldown_seconds` kể từ lần trả lời trước — Airi mới
gọi Gemini (kèm vài lượt hội thoại gần nhất làm context), tổng hợp giọng
bằng edge-tts rồi tự nói câu trả lời trong voice channel. Các câu không
được chọn trả lời vẫn được lưu vào buffer hội thoại để giữ context, chỉ
là không gọi LLM. Tuần tự — đợi Airi nói xong mới xử lý câu tiếp theo,
chưa ngắt lời được. Log ra console, và (nếu `debug_utterances_enabled` /
`debug_responses_enabled` / `debug_audio_enabled: true` trong config)
ghi ra `debug_utterances/<speaker_id>_<timestamp>.wav` + `.txt`
(transcript) + `.response.txt` (response Gemini) + `.tts.mp3` (audio đã
tổng hợp) — chỉ cho những câu Airi có trả lời.

Gõ `/leave` để bot rời voice.

## Cấu trúc

```
main.py                 entrypoint
config/                 config.json (JSON, không dùng UI cấu hình)
core/                   Discord bot + voice connection management
audio/                  nhận audio, VAD, resample -> AudioChunkEvent
stt/                    faster-whisper -> TranscriptEvent (P2)
llm/                    google-genai (Gemini) -> LLMResponseEvent (P3)
tts/                    edge-tts -> SpeechEvent, phát qua VoiceManager.speak() (P4)
conversation/           buffer hội thoại + Decision Engine -> ConversationManager (P5)
personality/             system prompt Airi (P6)
memory/                  SQLite (P7)
gui/                     desktop launcher (P8)
```

## Nguyên tắc dự án

- Human-like > Smart
- Speak less, speak better
- Cost thấp, local-first, modular
- Không phải trợ lý kiểu Siri — mục tiêu là "trong voice có thêm một người"
