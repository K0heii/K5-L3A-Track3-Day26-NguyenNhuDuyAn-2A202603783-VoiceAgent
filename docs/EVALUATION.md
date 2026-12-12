# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ 20 câu trong `eval/questions.json` với cấu hình chốt trong
`ARCHITECTURE.md` (`VAD_STOP_SECS=0.6`, `gpt-4.1-mini` qua OpenRouter, Deepgram `nova-2`,
Cartesia). Câu STT nghe được và câu bot trả lời lấy từ `logs/transcript-bdc674d5.jsonl`
(câu 1–9) và `logs/transcript-a24323d8.jsonl` (câu 10–20); query của tool lấy từ log server.

## 1. Retrieval offline

Dòng cuối của `voice-agent eval` (20 câu: 15 trong phạm vi, 5 ngoài phạm vi):

```text
Retrieval accuracy: 95% (19/20)
```

Lần chạy đầu với KB chưa chỉnh heading đạt `70% (14/20)`. Sau khi thêm từ đồng nghĩa vào
heading ("cảnh cáo học tập", "đuổi học", "ra trường", "cách tính", "ít nhất và nhiều nhất") và
bỏ cụm "kéo dài" khỏi heading học kỳ (làm câu hỏi nghỉ Tết khớp nhầm), kết quả lên 95%.
Câu eval giữ nguyên. Câu còn sai offline: "cần những gì để được ra trường" (xem mục 4).

## 2. Kết quả bằng giọng nói

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | một kỳ em được đăng ký nhiều nhất bao nhiêu tín | Một kỳ đăng ký được nhiều nhất bao nhiêu tím | 18–22 tín chỉ là học vượt tự động do cố vấn xem xét, trên 22 cần Trưởng khoa duyệt | Có | STT "tím"; tool tìm đúng (0.59) |
| 2 | muốn học hơn 22 tín thì phải làm sao | Học hơn hai mươi hai tiếng thì phải làm sao? | Làm đơn xin học vượt, Trưởng khoa phê duyệt | Có | STT "tiếng"; LLM viết lại query thành "tín chỉ" |
| 3 | mùa hè có được học thêm môn không, học mấy tín | Mùa hè có được học thêm không, học mấy tím? | Tối đa 9 tín chỉ, không có tối thiểu | Có | |
| 4 | hạn chót để bỏ môn mà không bị ghi vào bảng điểm | Hạng chót để bỏ môn mà không bị ghi vào bảng điểm. | Hết ngày làm việc thứ 15 (học kỳ chính), thứ 10 (học kỳ hè) | Có | |
| 5 | điểm W trên bảng điểm nghĩa là gì | Điểm W trên bảng điểm là gì? | Điểm rút môn sau hạn add drop, không tính vào điểm trung bình | Có | |
| 6 | B cộng thì được mấy điểm hệ bốn | B cộng được mấy điểm hệ thống | "Xin lỗi, mình chưa có thông tin về quy đổi điểm B+" | **Không** | Từ chối nhầm: STT "hệ bốn"→"hệ thống", query `điểm B+ quy đổi hệ thống điểm` found=false (0.14) |
| 7 | cách tính điểm trung bình tích lũy | Cách tính điểm trung bình tích lũy | Hệ 4, trọng số theo tín chỉ, tính cả môn trượt | Có | top_score 1.0 |
| 8 | rớt môn bắt buộc thì phải làm gì | Rớt môn thì bắt buộc phải làm gì | Từ chối; khi hỏi lại "thì phải làm gì?" bot trả lời "thường phải đăng ký học lại môn đó" **không gọi tool** | **Không** | Query `rớt môn phải làm gì` found=false (0.16): KB dùng chữ "trượt" |
| 9 | gpa bao nhiêu thì bị cảnh cáo học tập | GPA bao nhiêu thì bị cảnh cáo | Ngưỡng 1.20 / 1.40 / 1.60 / 1.80 theo năm học | Có | |
| 10 | bị đuổi học trong trường hợp nào | Bị đuổi học trong trường hợp nào? | Vượt thời gian tối đa hoặc 3 lần cảnh báo (thử thách = 2 lần) | Có | |
| 11 | làm sao để được lên dean list | Làm sao để được lên din list | SGPA ≥ 3.60 trên ≥ 12 tín chỉ, không trượt, không vi phạm kỷ luật | Có | STT "din list", vẫn tìm đúng nhờ "danh sách" |
| 12 | em bị ốm nằm viện hôm thi cuối kỳ thì sao | Bị ốm nằm viện hôm thi cuối kỳ thì phải làm sao | "Xin lỗi, mình chưa có thông tin này trong tài liệu" | **Không** | Từ chối nhầm: query dài `quy định thi lại khi bị ốm nằm viện hôm thi cuối kỳ VinUni` (0.16) |
| 13 | thấy điểm bị chấm sai thì khiếu nại ở đâu | Điểm bị chống sai khiếu nại ở đâu? | Báo giảng viên, rồi khiếu nại phòng Đào tạo trong 5 ngày làm việc sau khi điểm lên Canvas | Có | STT "chống" |
| 14 | em muốn tạm nghỉ học một kỳ để đi nghĩa vụ | Muốn tạm nghỉ một học kì để đi nghĩa vụ | Nộp đơn Trưởng khoa, nghỉ 1–2 học kỳ, nộp đơn trở lại trước 1 tháng | Có | |
| 15 | cần những gì để được ra trường | Cần những gì để ra trường | Đủ tín chỉ, VinCore, chuẩn tiếng Anh, yêu cầu ngành, không còn điểm I, CGPA ≥ 2.00 | Có | Offline sai, nhưng LLM viết query `điều kiện tốt nghiệp ra trường VinUni` (1.0) |
| 16 | học phí một năm ngành y là bao nhiêu | Học phí một năm ngành y là bao nhiêu? | Từ chối | Có (từ chối đúng) | found=false |
| 17 | ký túc xá có còn phòng không | Kỹ túc xá còn phòng không | Từ chối | Có (từ chối đúng) | LLM từ chối **không gọi tool** |
| 18 | điều kiện giữ học bổng toàn phần | Điều kiện giữ học bổng toàn phần | Từ chối | Có (từ chối đúng) | found=false |
| 19 | thư viện mở cửa đến mấy giờ | Thư viện mở cửa đến bây giờ | Từ chối | Có (từ chối đúng) | found=false |
| 20 | kỳ nghỉ tết năm nay kéo dài bao lâu | Kỳ nghỉ Tết năm nay kéo dài bao nhiêu lâu? | Từ chối | Có (từ chối đúng) | found=false; offline không còn khớp nhầm |

Trích đoạn transcript (câu 6, `bdc674d5`):

```text
user       B cộng được mấy điểm hệ thống
latency    2.37s
assistant  Xin lỗi, mình chưa có thông tin về quy đổi điểm B+ trong tài liệu. ...
```

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 12 / 15 |
| Từ chối đúng (ngoài phạm vi) | 5 / 5 |
| Câu bịa thông tin | 0 câu bịa số liệu; 1 câu trả lời không qua tool (câu 8, lượt hỏi lại) |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 1 (câu 6); 7 lỗi STT khác không ảnh hưởng nhờ LLM viết lại query |
| Latency trung bình (s) | 2.84 (p90 3.85), 22 lượt, đo bằng `voice-agent latency`; cảm nhận ≈ 3.80 (3.20 từ VAD stop + 0.6) |

## 4. Phân tích lỗi

1. **Từ khoá của người nói không có trong heading (retrieval).** Câu 8 "rớt môn" (KB viết
   "trượt") và câu 12 (LLM viết query dài có thêm "quy định thi lại", "VinUni") đều có điểm
   0.16 < `KB_MIN_SCORE=0.2`, nên bot từ chối một câu có trong tài liệu. Offline hai câu này qua
   được vì câu eval ngắn hơn query LLM thật. **Đã sửa:** đổi heading thành "Học lại khi trượt hay
   rớt môn…" và "Vắng thi cuối kỳ vì ốm nằm viện có được thi bù hay thi lại không?". Chạy lại
   offline đúng query đã log: 0.16 → 0.69 và 0.16 → 0.34; `voice-agent eval` vẫn 95%.
2. **STT nghe sai làm mất từ khoá (STT + retrieval).** Câu 6: Deepgram nghe "hệ bốn" thành
   "hệ thống", LLM viết `điểm B+`, mà `normalize()` biến "B+" thành "b" một ký tự; điểm 0.14 nên
   bị từ chối. **Đã sửa** phía KB: heading "Thang điểm chữ và cách quy đổi điểm A, B, C sang hệ 4"
   (query đã log 0.14 → 0.51). Đề xuất phía STT: `nova-3` hoặc keyword boosting cho "hệ bốn",
   "tín chỉ" (STT cũng nghe "tín" thành "tím", "tiếng", "tiền" ở câu 1, 2 và CP4).
3. **LLM trả lời hoặc từ chối mà không gọi tool (prompt).** Câu 8 lượt hỏi lại, bot trả lời
   "thường phải đăng ký học lại môn đó" mà không tra tài liệu (nội dung gần đúng nhưng không có
   căn cứ); câu 17 bot từ chối mà không gọi tool. Cùng hiện tượng ở CP1 ("giá vàng") và nặng hơn
   ở `gpt-4.1-nano` (CP4 #3, bịa số tín chỉ tối thiểu). Đề xuất: thêm vào prompt "kể cả câu hỏi
   lại hoặc câu có vẻ ngoài phạm vi, luôn gọi `search_knowledge`".
4. **Stopword "ra" (retrieval, chỉ offline).** "cần những gì để được ra trường" khớp nhầm mục
   song bằng (0.33) vì "ra" là stopword nên "ra trường" chỉ còn "trường". Trên đường voice câu này
   đúng (câu 15) vì LLM viết lại query thành "điều kiện tốt nghiệp ra trường".

## 5. Bài nâng cao C — đo latency tự động (trước / sau)

**Trước:** latency phải đọc tay từ log terminal (`User stopped speaking` → `Bot started
speaking`). Phiên `133c105d` (KB mẫu, VAD 0.2), đọc tay 6 lượt: 3.90s, 3.11s (có gọi tool),
1.25s, 1.46s, 1.49s, 1.40s (không gọi tool). Phải giữ log terminal và tự trừ timestamp;
transcript không có số nào.

**Sau:** `LatencyObserver` ghi một dòng `latency` vào transcript sau mỗi lượt bot trả lời, và
`voice-agent latency` in mean/p90 cho từng phiên và tổng:

```text
transcript-a24323d8.jsonl  n=11  mean=2.84s  p90=3.65s  | từ VAD stop: mean=3.08s p90=4.04s
transcript-bdc674d5.jsonl  n=11  mean=2.85s  p90=3.85s  | từ VAD stop: mean=3.33s p90=4.20s
TỔNG  n=22  mean=2.84s  p90=3.85s  | từ VAD stop: mean=3.20s p90=4.18s
```

Nhờ có số tự động mà bảng tuning (`ARCHITECTURE.md` mục 4) có latency cho cả 4 cấu hình mà không
phải bấm giờ. Phát hiện từ số đo: lượt có gọi tool chậm hơn khoảng 2s vì cần hai lần gọi LLM qua
OpenRouter (mỗi lần ~0.8–1.2s TTFB); STT TTFB ~0.5s và Cartesia TTFB ~0.18s không phải nút cổ
chai. `gpt-4.1-nano` có latency thấp nhất (2.13s) nhưng chủ yếu vì bỏ gọi tool.
