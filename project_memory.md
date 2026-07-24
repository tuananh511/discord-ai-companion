# PROJECT_MEMORY.md

# Project

Tên tạm:
Discord AI Companion

Status:
P5 code done. Test máy thật (2026-07-24) phát hiện BLOCKER ở tầng thư viện:
audio input từ Discord không nhận được (xem mục "Real-Machine Testing
Findings" bên dưới). Đang tạm dừng phần voice receive, chờ py-cord fix
hoặc quay lại xử lý sau. Có thể làm P6 (Personality)/P7 (Memory) song song
vì không phụ thuộc audio thật.

Vision:
Tạo một AI có thể tham gia voice channel Discord như một người chơi bình thường.

Không phải trợ lý kiểu Siri.

Không cần wake word.

AI sẽ ngồi trong voice cùng mọi người, lắng nghe cuộc hội thoại và chỉ thỉnh thoảng tham gia khi thấy phù hợp.

Mục tiêu là tạo cảm giác:
"Trong voice có thêm một người."

---

# Core Principles

- Human-like > Smart
- Natural conversation > Fast answer
- Speak less, speak better
- Cost must stay low
- Local-first architecture
- Modular
- Easy to replace AI provider

---

# Non Goals

Không làm:

- AI streamer
- AI VTuber
- AI gọi điện
- AI assistant desktop
- AI tự điều khiển PC
- AI luôn luôn trả lời
- AI tranh quyền nói

---

# User Experience

Người dùng:

Mở app

↓

Nhấn Join Discord

↓

AI tham gia voice

↓

Mọi người nói chuyện bình thường

↓

AI lắng nghe

↓

Thỉnh thoảng chen vào rất tự nhiên

↓

Leave khi muốn

Không cần gọi tên.

Không cần hỏi liên tục.

---

# Personality

Tên:
Airi (temporary)

Giọng:

- nữ
- anime
- tiếng Việt

Phong cách:

- thân thiện
- hơi tinh nghịch
- biết đùa
- không nói nhiều
- không spam

Không:

- nói dài
- độc thoại
- trả lời mọi câu

---

# Technical Goals

Pipeline:

Discord Voice

↓

Audio Capture

↓

Speech Recognition

↓

Conversation Manager

↓

Decision Engine

↓

LLM

↓

TTS

↓

Discord Voice

---

# Architecture

Modules

/core

Discord connection (Pycord Bot, VoiceManager)

/audio

Voice receive/send — DONE (P1)

/stt

Speech to text — DONE (P2)

/llm

Gemini — DONE (P3)

/memory

SQLite

/tts

Vietnamese voice — DONE (P4)

/conversation

Conversation manager — DONE (P5)

/personality

System prompt

/config

Configuration (config.json)

/gui

Desktop launcher

---

# P0 Decisions (finalized)

Language/stack:
Python only, toàn bộ project. Không mix C#.
GUI dùng PySide6. Package manager: uv.

Threading/async model:
asyncio xuyên suốt.
Việc nặng CPU (STT, TTS) chạy qua run_in_executor (thread pool),
không block event loop.

Module interfaces:
Event-based, không gọi thẳng nhau.
STT emit TranscriptEvent(text, speaker_id, timestamp) vào queue
→ Conversation Manager consume, giữ buffer hội thoại, gọi Decision Engine
→ Decision Engine trả True/False (có nên nói không)
→ Nếu True: Conversation Manager gọi LLM với context buffer
→ LLM trả text response → TTS → audio bytes → core phát vào voice channel

Config format:
config.json (lean tooling, không dùng UI cấu hình).

STT library:
faster-whisper (CTranslate2 backend), KHÔNG dùng openai-whisper/torch
— để tránh dependency nặng (torch full ~2-3GB).

---

# P1 Decisions (finalized) — Discord Voice

Library:
py-cord (Pycord), KHÔNG dùng discord.py mainstream
— vì discord.py không hỗ trợ nhận audio (chỉ gửi).
Pycord có Sinks API cho phép nhận audio per-speaker.

Audio pipeline đã code xong:

Discord voice (48kHz stereo PCM)

↓ AiriSink (discord.sinks.Sink, per-user)

↓ VADSegmenter (webrtcvad, cắt theo khoảng lặng)

↓ resample_pcm (48kHz stereo → 16kHz mono, dùng scipy.signal.resample_poly,
không dùng audioop vì bị deprecate ở Python 3.13)

↓ AudioChunkEvent(speaker_id, pcm_bytes, sample_rate, start_ts, end_ts)

→ input trực tiếp cho /stt ở P2

Slash commands: /join, /leave.

Multi-guild đồng thời: chưa hỗ trợ (để P9 polish). VoiceManager P1
chỉ quản lý 1 voice connection tại 1 thời điểm.

---

# P2 Decisions (finalized) — Speech To Text

STT engine:
faster-whisper. Model mặc định "base", đổi qua small/medium bằng
config.json (không cần sửa code).

Device:
CPU-only cho MVP (device="cpu", compute_type="int8"). Kiến trúc để
device-agnostic — chuyển GPU sau chỉ cần đổi config, không sửa code.

TranscriptEvent:
speaker_id, speaker_name, text, start_time, end_time, confidence.
Confidence tính từ avg_logprob của whisper segment, exp() ra khoảng 0-1.

Pipeline đã code xong:

AudioChunkEvent (từ /audio, P1)

↓ STTService.transcribe() — chạy qua run_in_executor (CPU-bound,
không block event loop, đúng threading model P0)

↓ WhisperTranscriber.transcribe_pcm() — nhận PCM 16kHz mono, validate
sai sample rate sẽ raise lỗi rõ; vad_filter=False vì VAD đã cắt utterance
ở P1 rồi, không cần VAD lần 2 trong Whisper

↓ TranscriptEvent

→ đẩy vào bot.transcript_queue, sẵn cho Conversation Manager ở P5 consume

Speaker name resolution:
STTService không phụ thuộc trực tiếp discord.py — nhận callback
get_speaker_name(speaker_id) từ core/bot.py (bot mới có cache Member/User).

Debug:
debug_utterances/ giữ bật (theo config.stt.debug_utterances_enabled),
ghi cả .wav (audio/wav_writer.py) và .txt transcript (stt/debug.py) cùng
tên file để đối chiếu. Quyết định tắt ở production để sau.

Đã test trong sandbox: code compile sạch, convert PCM16→float32 đúng
khoảng [-1, 1]. CHƯA test được transcribe thật với model thật vì sandbox
dev không có mạng ra huggingface.co — cần tự chạy `uv sync && uv run main.py`
ở máy thật để xác nhận (model "base" tự tải lần đầu chạy).

---

# P3 Decisions (finalized) — Gemini

SDK:
google-genai (SDK mới, thống nhất, thay cho google-generativeai cũ).
Gọi qua client.aio (async native) — đây là I/O-bound (network call),
KHÁC với STT (CPU-bound), nên KHÔNG cần run_in_executor.

Model:
gemini-2.0-flash mặc định (theo Cost Strategy đã chốt ở P0), đổi qua
config.json giống STT — không cần sửa code.

LLMResponseEvent:
transcript (TranscriptEvent gốc) + text. Giữ transcript gốc để P4
(TTS)/P5 (Conversation Manager) biết response này trả lời câu nào, của ai.

Pipeline đã code xong (nối tiếp P2):

TranscriptEvent (từ /stt, P2)

↓ LLMService.process() — gọi GeminiClient.generate() bất đồng bộ

↓ LLMResponseEvent

→ đẩy vào bot.llm_response_queue, sẵn cho TTS ở P4 consume

QUAN TRỌNG — P3 CHƯA có Decision Engine (đó là P5):
bot.py hiện gọi Gemini cho MỌI transcript không rỗng, chỉ để verify
roundtrip gọi API hoạt động đúng. Chưa có logic "có nên trả lời không".
Lỗi gọi API (network, quota...) được catch và log, không crash cả pipeline.

Debug:
debug_utterances/ có thêm *.response.txt (prompt + response Gemini),
cùng cơ chế bật/tắt qua config.llm.debug_responses_enabled.

Đã test trong sandbox: code compile sạch, GeminiClient khởi tạo đúng
cấu trúc SDK (client.aio.models.generate_content tồn tại), debug write
hoạt động đúng. CHƯA test gọi API Gemini thật vì sandbox dev không có
mạng ra generativelanguage.googleapis.com — cần tự điền api_key vào
config.json và chạy `uv sync && uv run main.py` ở máy thật để xác nhận.

---

# P4 Decisions (finalized) — Voice Output

TTS engine:
edge-tts (Microsoft Edge neural TTS, unofficial nhưng free, không cần
API key). Chọn thay vì local model (Coqui/VITS...) vì giọng tiếng Việt
neural sẵn có chất lượng tốt (vi-VN-HoaiMyNeural nữ mặc định), và free
đúng Cost Strategy đã chốt ở P0. I/O-bound (network call), gọi async
native giống Gemini P3, không cần run_in_executor.

Phát ra Discord:
discord.FFmpegPCMAudio — KHÔNG tự resample bằng scipy như chiều thu (P1).
FFmpeg tự decode mp3 -> 48kHz stereo PCM. Yêu cầu binary `ffmpeg` cài sẵn
trên máy (không phải pip package).

VoiceManager.speak(audio_path):
await tới khi phát xong (asyncio.Event, set threadsafe trong callback
`after` của discord voice player). Chưa có barge-in — phát tuần tự.

Kiến trúc:
bot.py tách 2 task consumer độc lập qua queue (đúng event-based đã chốt
P0): _consume_utterances (STT+LLM) và _consume_llm_responses mới (TTS +
speak), KHÔNG gọi thẳng nhau.

TTSConfig: voice, rate, pitch, debug_audio_enabled (giữ *.tts.mp3 trong
debug_utterances/ để nghe lại lúc dev, tắt thì tự xoá sau khi phát ở
production).

Đã test trong sandbox: code compile sạch, wiring TTSService/naming file
đúng (test bằng fake client). CHƯA test edge-tts thật vì sandbox dev
không có mạng ra speech.platform.bing.com — cần chạy `uv sync && uv run
main.py` ở máy thật có cài ffmpeg để xác nhận.

---

# P5 Decisions (finalized) — Conversation Manager

Kiến trúc:
ConversationManager (conversation/manager.py) thay thế hoàn toàn việc
bot.py gọi thẳng LLMService như P3/P4 ("verify roundtrip, gọi Gemini cho
mọi transcript không rỗng"). Từ P5, mỗi TranscriptEvent đi qua:

TranscriptEvent -> ConversationBuffer.add_user_turn()
-> DecisionEngine.should_respond() -> True/False
-> nếu True: LLMService.process(transcript, context=buffer.render_context())
-> ConversationBuffer.add_bot_turn(response.text)

ConversationBuffer (conversation/buffer.py):
Deque max_turns (config: buffer_max_turns, default 20) giữ CẢ lượt user
lẫn lượt bot (is_bot flag), format thành text đơn giản "tên: câu nói" nối
theo thời gian để nhét vào prompt Gemini — cho LLM context vài lượt hội
thoại gần nhất, không chỉ câu nói cuối cùng như P3. Đây vẫn là Memory
Phase 1 (short buffer trong RAM) đã chốt — CHƯA phải SQLite (Phase 2, P7).

DecisionEngine (conversation/decision_engine.py):
Rule-based đơn giản, KHÔNG gọi LLM để quyết định (giữ Cost Strategy P0 —
chỉ gọi LLM khi thật cần). 2 rule, cả 2 đều phải qua cooldown_seconds kể
từ lần trả lời trước (default 15s, tránh trả lời dồn dập / tranh quyền
nói):
1. Transcript chứa tên bot (bot_name, mặc định "Airi", so khớp
   case-insensitive) -> trả lời.
2. Nếu không được gọi tên: xác suất ngẫu nhiên chime_in_probability
   (default 0.05) -> thỉnh thoảng tự nhiên chen vào, đúng Vision "Trong
   voice có thêm một người".
P5 CHƯA có personality-aware timing (hiểu ngữ cảnh để quyết định thời
điểm chen vào "tự nhiên" thật sự) — đó là P6 (Personality) + P9 (Polish).

LLMService.process() (llm/service.py):
Thêm tham số context: str = "" — nếu có, dùng context (đã render sẵn từ
buffer, kết thúc bằng chính dòng transcript hiện tại) làm prompt thay vì
chỉ transcript.text trần như P3.

ConversationConfig: bot_name, buffer_max_turns, cooldown_seconds,
chime_in_probability — tất cả đổi qua config.json, không cần sửa code.

Đã test trong sandbox (không cần mạng, không như P2-P4): logic
buffer/decision/manager verify đầy đủ bằng fake LLM service — mention
trigger đúng, cooldown chặn đúng, chime_in_probability=0 không trả lời,
buffer giữ đúng cả lượt user lẫn bot theo thứ tự, context gửi LLM đúng
định dạng.

Phase 1

No long-term memory.

Only short conversation buffer.

Phase 2

SQLite

Remember:

nickname

favorite game

inside jokes

simple facts

No vector database.

No RAG.

---

# Real-Machine Testing Findings (2026-07-24)

Lần đầu chạy P4+P5 trên máy Windows thật (trước đó mọi thứ chỉ chạy được
trong sandbox, không có mạng ra ngoài). Phát hiện + đã fix:

1. `webrtcvad` gốc không có wheel Windows sẵn, cần MSVC build tools để
   compile. Đã đổi sang `webrtcvad-wheels` (fork có sẵn wheel, cùng API
   `import webrtcvad`) trong pyproject.toml — không cần sửa code.

2. `/join` báo "The application did not respond": `channel.connect()`
   (voice websocket + UDP handshake) mất >3s, vượt quá thời gian Discord
   cho ack 1 interaction. Đã fix bằng `await ctx.defer()` ngay đầu lệnh
   `join`/`leave` trong core/bot.py.

3. BUG NGHIÊM TRỌNG: `AiriBot.setup_hook()` KHÔNG BAO GIỜ được gọi —
   py-cord (khác discord.py) không có hook này, dù bot vẫn login/on_ready
   bình thường. Hệ quả: voice_manager/stt_service/llm_service/... luôn là
   None, mọi lệnh dùng chúng crash AssertionError. Đã fix: override
   `async def start()` để tự gọi init (đổi tên `setup_hook` thành
   `_airi_setup`, gọi nó từ `start()` trước khi login+connect).

4. BLOCKER CHƯA FIX — không phải lỗi code, mà là bug/thiếu tính năng ở
   tầng thư viện py-cord: kể từ khi Discord bắt buộc DAVE (End-to-End
   Encryption) cho voice toàn cầu từ 2/3/2026, tính năng NHẬN audio
   (voice reception / Sinks) của py-cord bị hỏng trên diện rộng — team
   maintainer xác nhận trong issue #3139 (github.com/Pycord-Development/
   pycord/issues/3139), chưa có ETA fix chính thức (họ là nhóm volunteer,
   không phải công ty). Lỗi cụ thể gặp phải: RuntimeWarning "Voice
   reception is currently broken due to Discord's DAVE" + sau đó
   AttributeError: 'AiriSink' object has no attribute '__sink_listeners__'
   (API Sink của py-cord cũng đã đổi cấu trúc so với lúc AiriSink được
   viết ở P1, cần viết lại nếu vá xong DAVE).
   - Voice SEND (bot tự nói, TTS) KHÔNG bị ảnh hưởng — đã test OK, bot
     join/leave voice bình thường, chỉ riêng chiều NHẬN audio từ người
     dùng bị chặn.
   - Có 1 branch dev đang phát triển (`fix/voice-rec-2`, nhắc tới trong
     issue #3139) test khá ổn (>98% packet giải mã đúng qua DAVE) nhưng
     CHƯA merge, chưa có trên PyPI, phải cài qua git — người dùng dự án
     này chủ động quyết định KHÔNG cài (lo ngại an toàn khi cài code
     chưa review từ git branch), chọn hướng chờ bản chính thức thay vì
     dùng bản dev.
   - Hướng đi đã chọn: tạm dừng phát triển/test phần audio-receive,
     chuyển sang làm P6 (Personality)/P7 (Memory) — không phụ thuộc audio
     thật, test được bằng input giả lập — quay lại phần voice receive khi
     py-cord ra bản chính thức fix DAVE (kiểm tra lại issue #3139 định kỳ).

---

# AI

Default:

Gemini Flash

Future:

Claude

GPT

OpenRouter

Ollama

Everything behind one interface.

---

# Conversation Rules

AI should NOT:

Reply every sentence.

Interrupt users.

Repeat information.

Answer instantly.

AI SHOULD:

Wait.

Observe.

Choose timing.

Speak shortly.

Have opinions.

---

# Cost Strategy

Minimize API usage.

Never send continuous audio.

Pipeline:

Voice

↓

STT

↓

Conversation Buffer

↓

Decision Engine

↓

Only if needed

↓

LLM

---

# MVP

Requirements

Join voice — DONE (P1)

Receive audio — DONE (P1)

STT — DONE (P2)

Gemini — DONE (P3)

TTS — DONE (P4)

Play voice — DONE (P4)

Leave voice — DONE (P1)

Everything else later.

---

# Roadmap

P0 — Architecture — DONE

P1 — Discord Voice — DONE

P2 — Speech To Text — DONE

P3 — Gemini — DONE

P4

Voice Output — DONE

P5

Conversation Manager — DONE

P6

Personality — NEXT

P7

SQLite Memory

P8

Desktop UI

P9

Polish

---

# Success Criteria

People forget it is a bot.

People naturally talk with it.

People laugh because its timing is good.

Not because it is "smart."

---

# Workflow

Làm theo roadmap P0→P9 tuần tự.
Cuối mỗi P: cập nhật file này, rồi mở thread mới cho P tiếp theo.
Repo chỉ export dưới dạng thư mục đầy đủ (kèm .gitignore, README.md)
khi được xác nhận "chốt" — không tự động export sau mỗi bước code.

File project_memory.md này để đọc lại khi mở thread mới — TỪ 2026-07-24
đã bỏ khỏi .gitignore, được push lên GitHub cùng repo (trước đó bị
gitignore, chỉ giữ local) để dễ đồng bộ khi quay lại dự án sau.

---

# Notes

Priority is conversation quality.

Not benchmark scores.

Not model size.

Not fancy AI.

Feeling > Intelligence.
