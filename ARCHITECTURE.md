# Voice Agent Architecture Record

Trợ lý học vụ VinUni — voice agent hỏi đáp tiếng Việt về quy chế học vụ đại học chính quy.
Tài liệu này ghi quyết định kiểm chứng được (số liệu, file, lệnh), không ghi API key.

## 1. System overview

```text
Mic ─► WebRTC (SmallWebRTC, localhost:7860/client)
        │
        ▼
   Silero VAD ─► Deepgram STT (nova-2, vi) ─► user aggregator ─► LLM gpt-4.1-mini (OpenRouter)
                                              (smart-turn)          │        ▲
                                                                    │        └── search_knowledge
                                                                    ▼             (knowledge/faq.md)
Loa ◄── WebRTC ◄────────────────────────── Cartesia TTS (giọng vi "Linh") ◄──┘
                                                 │
                     assistant aggregator ◄──────┘
                     transcript: logs/transcript-<session>.jsonl  (user, assistant, latency)
                     LatencyObserver (pipeline observer) ─► dòng "latency" mỗi lượt
```

- **Domain:** quy chế học vụ đại học chính quy VinUni, tóm tắt từ văn bản VU_HT03.EN v8.1
  (Office of University Registrar, 30/10/2024).
- **Người dùng mục tiêu:** sinh viên đại học VinUni (và phụ huynh, sinh viên tương lai) cần tra
  nhanh quy định: tín chỉ, đăng ký môn, điểm số, cảnh báo học vụ, thi bù, bảo lưu, tốt nghiệp.
- **Phạm vi:** chỉ 29 mục trong `knowledge/faq.md`. Ngoài phạm vi (học phí, học bổng, ký túc
  xá, lịch nghỉ, thông tin cá nhân của sinh viên) agent từ chối và gợi ý hỏi phòng Đào tạo.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Deepgram `nova-2` | `AGENT_LANGUAGE=vi`, streaming | Không dùng OpenAI; Deepgram có tiếng Việt và streaming, TTFB đo được ~0.5s |
| LLM | `openai/gpt-4.1-mini` qua OpenRouter (`LLM_BASE_URL=https://openrouter.ai/api/v1`) | `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300` | Function calling ổn định, tiếng Việt tốt; dùng key OpenRouter, không cần sửa code |
| TTS | Cartesia (model mặc định của Pipecat), voice `935a9060-373c-49e4-b078-f4ea6326987a` ("Linh - Soft Presence", vi) | language `vi` | Giọng tiếng Việt tự nhiên, TTFB đo được ~0.18s. `TTS_SPEED`/`TTS_INSTRUCTIONS` không áp dụng cho Cartesia trong `services.py` |
| VAD / turn-taking | Silero VAD + smart-turn analyzer của Pipecat | `VAD_STOP_SECS`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Giá trị chốt chọn từ thí nghiệm mục 4 |
| Knowledge base | 29 mục, nguồn VU_HT03.EN v8.1 (30/10/2024) | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Retrieval offline 95% (19/20) trên `eval/questions.json`; 5/5 câu ngoài phạm vi trả về rỗng |

## 3. Grounding và an toàn

- **System prompt** (`src/voice_agent/prompts.py`) bắt buộc: trả lời tiếng Việt, tối đa 3 câu,
  không markdown hay ký hiệu (vì sẽ được đọc thành tiếng); **mọi câu hỏi kiến thức phải gọi
  `search_knowledge` trước** và chỉ dùng thông tin tool trả về; không nghe rõ thì hỏi lại.
  Persona (`AGENT_PERSONA`) thêm: nêu đúng con số trong quy chế, khuyên liên hệ phòng Đào tạo
  khi cần quyết định chính thức.
- **Tool `search_knowledge`** (`src/voice_agent/tools.py`) trả `found`, `results` (top 3 mục
  có điểm ≥ `KB_MIN_SCORE`). Tìm kiếm bỏ dấu tiếng Việt, khớp unigram + bigram có trọng số IDF,
  heading nặng hơn câu trả lời (`src/voice_agent/knowledge.py`).
- **`found=false`**: tool không trả nội dung nào, nên LLM không có dữ liệu để bịa; prompt yêu cầu
  nói "Xin lỗi, mình chưa có thông tin này trong tài liệu" và gợi ý chủ đề khác.
- **Tránh trả lời ngoài tài liệu:** KB chỉ chứa nội dung tóm tắt từ văn bản gốc; heading được
  viết kèm từ đồng nghĩa sinh viên hay dùng ("rớt môn", "đuổi học", "ra trường") để câu hỏi trong
  phạm vi không bị từ chối nhầm; 5 câu eval ngoài phạm vi gần domain để kiểm tra từ chối.
- **Log:** transcript chỉ ghi văn bản STT, câu trả lời và số latency; không ghi audio, không ghi
  API key (`TranscriptLogger`). `logs/*.jsonl` không được commit; chỉ trích đoạn vào
  `docs/EVALUATION.md`, bỏ thông tin cá nhân.

## 4. Thí nghiệm tuning

Latency đo tự động bằng `LatencyObserver` (bài nâng cao C) và lệnh `voice-agent latency`:
`seconds` = `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame`. Mỗi cấu hình hỏi cùng 5 câu
(4 trong phạm vi, 1 ngoài phạm vi), cùng người nói, cùng mic, cùng mạng.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`.env.example` + OpenRouter/Deepgram/Cartesia) | TODO | TODO | TODO | TODO |
| 1 | `VAD_STOP_SECS=0.6` | TODO | TODO | TODO | TODO |
| 2 | `LLM_MAX_TOKENS=150` | TODO | TODO | TODO | TODO |
| 3 | `LLM_MODEL=openai/gpt-4.1-nano` | TODO | TODO | TODO | TODO |

Kết luận cấu hình chốt và trade-off: TODO

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Tool trả `found=false` → "Xin lỗi, mình chưa có thông tin này trong tài liệu", gợi ý chủ đề khác | Có — CP1 "giá vàng hôm nay" bị từ chối (nhưng LLM bỏ qua bước gọi tool, xem `docs/EVALUATION.md`) |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn (quy tắc 6 của prompt) | Có — CP1: STT nghe "Voice Action" → bot hỏi "Bạn có thể nói lại câu hỏi…" |
| Người dùng ngắt lời | Bot dừng phát ngay (`ALLOW_INTERRUPTIONS=true`), câu trả lời dở được ghi `interrupted=true`, bot nghe câu mới | Có — CP1: 4 lượt bị ngắt, đều có `interrupted=true` trong transcript |
| Provider lỗi 401/429/timeout | Trước khi chạy: `voice-agent check --online` báo key bị từ chối (401/403) hoặc hết quota (429). Trong phiên: Pipecat log lỗi, lượt đó không có tiếng trả lời | Một phần — mới kiểm tra đường `check --online` với key hợp lệ; chưa giả lập lỗi giữa phiên |
| Người dùng im lặng lâu | Bot im lặng chờ, không tự nói (chưa cài nhắc nhở; xem bài nâng cao D) | Có — giữa các câu hỏi CP1 bot không tự phát biểu |

## 6. Reproducibility

- **Môi trường:** Windows 11 Pro, Python 3.13.17, `pipecat-ai` 1.18.0, `deepgram-sdk` 7.23.0,
  `openai` 3.68.0; trình duyệt Chrome/Edge, kết nối `localhost:7860/client`.
- **Model:** LLM `openai/gpt-4.1-mini` (OpenRouter), STT Deepgram `nova-2`, TTS Cartesia
  (model mặc định Pipecat 1.18.0) với voice id ở mục 2.
- **Lệnh:**

  ```powershell
  python -m pip install -e ".[dev]"
  voice-agent check --online
  voice-agent eval            # retrieval 95% (19/20)
  voice-agent run             # http://localhost:7860/client
  voice-agent latency         # mean / p90 từ logs/transcript-*.jsonl
  ```

- **Đo latency:** máy cá nhân, tai nghe có mic, mạng: TODO
