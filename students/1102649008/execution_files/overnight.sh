#!/usr/bin/env bash
# Overnight pipeline: validator fix -> pilot -> check -> full run (retries until done) -> report -> docs + draft slides.
# Put this file in execution_files/ and start it from the project folder (guided-fc-adk-submission/):
#   pkill -f gst.run_eval; tmux new -s night 'bash execution_files/overnight.sh 2>&1 | tee overnight.log'
# Detach: Ctrl+B then D.   Look again: tmux attach -t night   Progress: tail -f overnight.log

STUDENT_ID="1102649008"
RPM="${RPM:-12}"                          # model calls per minute; raise if your API quota allows
STOP_AT="08:00"                           # stop retrying after this time tomorrow

set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/src" || exit 1
export PATH="$HOME/.local/bin:$PATH"
source .venv/bin/activate
mkdir -p "$ROOT/others"
LOG="$ROOT/others/RUN_LOG.md"
DEADLINE=$(date -d "tomorrow $STOP_AT" +%s)
log() { echo "- $(date '+%F %T') $*" | tee -a "$LOG"; }

# Headless Claude Code: file edits are auto-approved; shell commands only from this list.
# Anything else (rm, git, curl, sudo, ...) is refused automatically, so nothing waits for approval.
CLAUDE=(claude -p --permission-mode acceptEdits --max-turns 80 --allowedTools
  "Read" "Edit" "Write" "Glob" "Grep"
  "Bash(python *)" "Bash(.venv/bin/python *)" "Bash(uv pip *)" "Bash(cd *)"
  "Bash(ls *)" "Bash(cat *)" "Bash(head *)" "Bash(tail *)" "Bash(wc *)" "Bash(grep *)"
  "Bash(mkdir *)" "Bash(cp *)" "Bash(which *)" "Bash(soffice *)" "Bash(libreoffice *)" --)

RULES="Quy tắc bắt buộc: (1) Không sửa gst/prompts.py và gst/checker.py. (2) Không bao giờ bịa số liệu: mọi con số phải lấy từ file trong src/results/ hoặc src/results_pilot/; thiếu số thì ghi TBD. (3) Không chạy git, không xóa file kết quả .jsonl. (4) Ghi ngắn gọn những gì bạn đã làm vào others/RUN_LOG.md (nối thêm vào cuối file). Làm việc trong thư mục $ROOT/src."

count_done() {  # number of distinct case ids finished for a condition
  [ -f "results/$1.jsonl" ] || { echo 0; return; }
  python -c "import json;print(len({json.loads(l)['id'] for l in open('results/$1.jsonl') if l.strip()}))"
}

log "== START overnight run (student $STUDENT_ID, rpm $RPM)"

# ---------------------------------------------------------------- A. validator fix (idempotent)
log "A. validator fix / audit"
"${CLAUDE[@]}" "Kiểm tra xem 3 việc sau đã làm chưa; việc nào chưa thì làm:
1. gst/validator.py, trong validate_calls: nếu giá trị tham số là None VÀ tham số không nằm trong required thì bỏ qua (không kiểm tra kiểu). Không sửa gì khác trong validator. Thêm test vào tests/test_core.py: None ở tham số optional được chấp nhận, None ở tham số required vẫn bị báo lỗi.
2. gst/report.py, cost_table: thêm cột 'Broken by retry %' = trong các case validator báo lỗi, tỷ lệ case có first_strict_correct True nhưng strict_correct cuối cùng False.
3. gst/validator_audit.py: đưa đáp án gold (gst.checker.gold_calls) của toàn bộ subset data/subset_n40_seed42.json (data dir data/bfcl) qua validator, in số case bị báo lỗi kèm id và lỗi; chạy được bằng python -m gst.validator_audit.
Sau đó chạy python -m pytest -q (phải pass hết) và python -m gst.validator_audit, lưu output audit vào $ROOT/others/validator_audit.md. $RULES" \
  || log "A. claude step failed (continuing)"
python -m pytest -q | tail -1 | while read -r l; do log "pytest: $l"; done

# ---------------------------------------------------------------- B. pilot + check
log "B. pilot (5 per category)"
python -m gst.run_eval --backend adk --n 5 --subset-file data/subset_pilot.json --out results_pilot --rpm "$RPM"
python -m gst.report --results results_pilot > /dev/null 2>&1
"${CLAUDE[@]}" "Pilot với Gemini vừa chạy xong, kết quả ở results_pilot/ (đọc summary.md và các file .jsonl; nếu thiếu thì chạy python -m gst.report --results results_pilot).
- Nếu có lỗi code (exception trong gst/runner.py, sai API google-adk/google-genai, không đọc được usage token...) thì chỉ sửa gst/runner.py, rồi chạy python -m pytest -q, rồi chạy lại đúng lệnh: python -m gst.run_eval --backend adk --n 5 --subset-file data/subset_pilot.json --out results_pilot --rpm $RPM.
- Nếu không có lỗi code thì KHÔNG sửa gì. Tỷ lệ parse_error cao hay accuracy thấp là kết quả, không phải lỗi; chỉ ghi nhận.
- Ghi vào others/RUN_LOG.md: bảng accuracy strict/lenient của pilot, các lỗi gặp, và 1 final_reply mẫu của điều kiện template. $RULES" \
  || log "B. claude step failed (continuing)"

# ---------------------------------------------------------------- C. full run, retried until complete or deadline
EXPECTED=$(python -c "import json;print(sum(len(v) for v in json.load(open('data/subset_n40_seed42.json')).values()))")
log "C. full run: $EXPECTED cases x 5 conditions"
while true; do
  python -m gst.run_eval --backend adk --n 40 --out results --rpm "$RPM"
  missing=0
  for c in none cot template template_reval none_reval; do
    d=$(count_done "$c"); log "   $c: $d/$EXPECTED"
    [ "$d" -lt "$EXPECTED" ] && missing=1
  done
  [ "$missing" -eq 0 ] && { log "C. full run complete"; break; }
  [ "$(date +%s)" -gt "$DEADLINE" ] && { log "C. deadline reached, some cases missing (likely API quota)"; break; }
  log "   incomplete (quota or errors), retry in 15 min"; sleep 900
done
python -m gst.report --results results > /dev/null 2>&1 && log "report written to src/results/summary.md"

# ---------------------------------------------------------------- D. docs, README, draft slides
if [ "$missing" -ne 0 ]; then
  log "D. skipped: results incomplete"
  exit 0
fi
log "D. docs + draft slides"
"${CLAUDE[@]}" "Bản chạy full đã xong (có thể thiếu một số case nếu hết quota; số case từng điều kiện nằm ở cột N trong results/summary.md). Làm các việc sau:
1. Copy src/results/ sang $ROOT/others/results/ (cp -r).
2. README-EN.md ở $ROOT: thay '<student-id>' bằng $STUDENT_ID; điền bảng Results bằng số thật từ results/summary.md (bảng strict: cột Non-Live, Live, Relevancy, Average) và cost.csv (Output tokens). Thêm 2-3 câu tóm tắt phát hiện chính, kèm p-value McNemar của các cặp CoT vs Template và Template vs Template+Revalidation. Nếu điều kiện nào thiếu case, ghi rõ N.
3. Viết $ROOT/docs/results.md: toàn bộ bảng trong summary.md, giải thích ngắn từng bảng, phân tích lỗi theo loại, 2-3 ví dụ trích từ results/examples.md (cắt ngắn), kết quả validator audit (others/validator_audit.md), và mục Limitations (1 model, subset 40/category, prompt wrapper do mình viết vì paper không công bố, checker tự viết theo luật BFCL, thinking chỉ đặt minimal, validator báo nhầm do schema BFCL mâu thuẫn, không làm ToolGT fine-tuning).
4. Cài python-pptx (uv pip install python-pptx) và tạo bản NHÁP $ROOT/presentation/${STUDENT_ID}_final.pptx, 16:9, chữ dễ đọc, khoảng 22 slide: Title (paper: Dang et al., EMNLP 2025, 'Improving LLM Function Calling and Interpretability via Guided-Structured Templates'; môn Agentic AI, Prof. 정선태, Soongsil, sinh viên HUYNH NHAT QUANG $STUDENT_ID) / Function calling và các lỗi thường gặp / Vì sao CoT tự do chưa đủ / Phương pháp: 7 bước template Detail / Prompting vs ToolGT fine-tuning (chỉ giải thích, không reimplement) / Kết quả của paper (Table 1: lấy từ paper, ghi rõ nguồn; nếu không chắc số thì chỉ mô tả xu hướng 3-12%) / Phạm vi reimplementation / Kiến trúc pipeline trên Google ADK / 5 điều kiện / Dataset BFCL 7 category × 40 / Checker strict & lenient, McNemar / Extension: Revalidation Loop / Kết quả accuracy / Kết quả theo category / Phân loại lỗi / Chi phí token & latency / McNemar / Extension: validator triggered, fixed, broken / Ví dụ Template vs CoT / Demo adk web (các câu demo trong docs/run.md) / Limitations / Conclusion. Mọi số trên slide phải lấy từ file kết quả. Nếu có soffice/libreoffice thì xuất thêm ${STUDENT_ID}_final.pdf bằng soffice --headless --convert-to pdf.
5. Cuối others/RUN_LOG.md, viết mục 'Việc còn lại cho người dùng' (ví dụ: kiểm tra slide, quay video demo, push lên repo). $RULES" \
  || log "D. claude step failed"

log "== DONE. Read others/RUN_LOG.md, src/results/summary.md, presentation/"
