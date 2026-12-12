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
| VAD / turn-taking | Silero VAD + smart-turn analyzer của Pipecat | `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | 0.6s hết cắt lời so với 0.2s mà latency cảm nhận không tăng (mục 4) |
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
Năm câu hỏi: "Một kỳ được đăng ký nhiều nhất bao nhiêu tín chỉ?", "GPA bao nhiêu thì bị cảnh báo
học vụ?", "Vắng thi cuối kỳ có được thi bù không?", "Cần những gì để tốt nghiệp?", "Học phí ngành
y một năm bao nhiêu?" (ngoài phạm vi). Sau #1, các cấu hình giữ `VAD_STOP_SECS=0.6` và đổi thêm
một biến (tuning tăng dần). Cột cuối "cảm nhận" = `since_vad_stop` TB + `VAD_STOP_SECS`.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`.env.example` + OpenRouter/Deepgram/Cartesia), phiên `860983dc` | 3.22 (p90 4.39) | 1 | 5/5 | "GPA bao nhiêu thì… cảnh báo" bị tách 2 lượt vì VAD 0.2s quá ngắn; cảm nhận ≈ 3.95s |
| 1 | `VAD_STOP_SECS=0.6`, phiên `f4e8e73f` | 2.72 (p90 3.74) | 0 | 5/5 | Không bị cắt lời; một lượt bot nói câu đệm trước khi gọi tool (1.12s), bỏ lượt đó TB 3.11s; cảm nhận ≈ 3.69s |
| 2 | #1 + `LLM_MAX_TOKENS=150`, phiên `25cc484a` | 3.08 (p90 3.62) | 0 | 5/5 | Không câu nào bị cụt: câu trả lời vốn ngắn (persona ≤ 3 câu) và TTS phát từ câu đầu, nên không có lợi ích; cảm nhận ≈ 4.11s |
| 3 | #1 + `LLM_MODEL=openai/gpt-4.1-nano`, phiên `03490956` | 2.13 (p90 4.04) | 0 | 4/5 | Nhanh hơn chủ yếu vì **bỏ gọi tool** ở 3/5 lượt; lượt 1 bịa "không có số tín chỉ tối thiểu" (tài liệu: 12); cảm nhận ≈ 2.95s |

Kết luận cấu hình chốt và trade-off: chọn **#1** (`VAD_STOP_SECS=0.6`, `gpt-4.1-mini`,
`LLM_MAX_TOKENS=300`). Tăng VAD từ 0.2 lên 0.6 làm người dùng chờ thêm 0.4s ở cuối câu nhưng hết
bị cắt lời khi ngập ngừng giữa câu, và latency cảm nhận không tăng (3.95s → 3.69s, chênh lệch nằm
trong dao động của mạng). `LLM_MAX_TOKENS=150` không đổi gì nên giữ 300 để không cắt câu dài.
`gpt-4.1-nano` nhanh nhất nhưng vi phạm grounding (bỏ tool, bịa số liệu), không chấp nhận được cho
domain quy chế. Nút cổ chai còn lại là hai lần gọi LLM qua OpenRouter cho mỗi lượt có tool
(TTFB mỗi lần ~0.8–1.2s); STT ~0.5s và TTS ~0.18s.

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

- **Đo latency:** máy cá nhân chạy server tại localhost; nói qua tai nghe có mic; mạng Internet tại nhà (không ghi lại Wi-Fi hay cáp), các provider đều gọi qua Internet nên latency phụ thuộc mạng
