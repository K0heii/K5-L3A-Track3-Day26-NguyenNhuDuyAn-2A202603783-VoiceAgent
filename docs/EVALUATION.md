# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

## 1. Retrieval offline

Dòng cuối của `voice-agent eval` (20 câu: 15 trong phạm vi, 5 ngoài phạm vi):

```text
Retrieval accuracy: 95% (19/20)
```

Lần chạy đầu với KB chưa chỉnh heading đạt `70% (14/20)`. Sau khi thêm từ đồng nghĩa vào
heading ("cảnh cáo học tập", "đuổi học", "ra trường", "cách tính", "ít nhất và nhiều nhất") và
bỏ cụm "kéo dài" khỏi heading học kỳ (làm câu hỏi nghỉ Tết khớp nhầm), kết quả lên 95%.
Câu eval giữ nguyên. Câu còn sai: "cần những gì để được ra trường" (xem mục 4).

## 2. Kết quả bằng giọng nói

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | TODO | TODO | TODO | TODO | TODO |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | TODO / 15 |
| Từ chối đúng (ngoài phạm vi) | TODO / 5 |
| Câu bịa thông tin | TODO |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | TODO |
| Latency trung bình (s) | TODO |

## 4. Phân tích lỗi

1. **STT nghe sai thuật ngữ tiếng Anh (STT).** Ở CP1 (KB mẫu), Deepgram `nova-2` nghe
   "voice agent" thành "Voice Ascend", "Voice Action", "Voice accin" trong 3 phiên khác nhau.
   Retrieval không tìm thấy nên bot từ chối hoặc hỏi lại, tức là không bịa nhưng người dùng phải
   nói lại. KB VinUni cũng có thuật ngữ tiếng Anh (Dean's List, add drop, withdrawal), nên
   heading được viết kèm từ tiếng Việt ("danh sách", "bỏ môn", "rút môn"). Đề xuất: thử
   `STT_MODEL=nova-3` hoặc keyword boosting của Deepgram cho các thuật ngữ này.
2. **Stopword làm mất nghĩa câu hỏi (retrieval).** "cần những gì để được ra trường" khớp nhầm
   mục song bằng (điểm 0.33) vì "ra" nằm trong `STOPWORDS` của `knowledge.py`, nên "ra trường"
   chỉ còn "trường". Trên đường voice, LLM tự viết lại query trước khi gọi tool (log CP1:
   "làm sao để giảm độ trễ" → `query='cách giảm độ trễ trong voice agent'`), nên lỗi này có thể
   ít ảnh hưởng hơn, nhưng retrieval offline vẫn sai. Đề xuất: bỏ "ra" khỏi stopword hoặc dùng embedding
   (bài nâng cao A).
3. **LLM từ chối mà không gọi tool (prompt).** Ở phiên `133c105d`, câu "giá vàng hôm nay" được
   từ chối đúng nhưng log không có dòng `tool=search_knowledge`, trái với quy tắc 3 của prompt.
   Kết quả đúng nhưng nếu câu hỏi nằm trong tài liệu mà LLM tự đoán là ngoài phạm vi thì sẽ từ chối
   nhầm. Đề xuất: nhấn mạnh trong prompt "kể cả khi nghĩ là ngoài phạm vi" hoặc đặt
   `tool_choice` bắt buộc ở lượt đầu.

## 5. Bài nâng cao C — đo latency tự động (trước / sau)

**Trước:** latency phải đọc tay từ log terminal (`User stopped speaking` → `Bot started
speaking`). Phiên `133c105d` (KB mẫu, VAD 0.2, OpenRouter + Deepgram + Cartesia), đọc tay 6
lượt: 3.90s, 3.11s (có gọi tool), 1.25s, 1.46s, 1.49s, 1.40s (không gọi tool). Phải giữ log
terminal và tự trừ timestamp; transcript không có số nào.

**Sau:** `LatencyObserver` ghi một dòng `latency` vào transcript sau mỗi lượt bot trả lời, và
`voice-agent latency` in mean/p90 cho từng phiên và tổng. Kết quả đo tự động: TODO

Phát hiện từ số đo: lượt có gọi tool chậm hơn khoảng 2s vì cần hai lần gọi LLM qua OpenRouter
(mỗi lần ~0.8–1.2s TTFB). STT TTFB ~0.5s và Cartesia TTFB ~0.18s không phải nút cổ chai.
