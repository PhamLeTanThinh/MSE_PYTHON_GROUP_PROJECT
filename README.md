# MSE_PYTHON_GROUP_PROJECT
This project builds an end-to-end AI pipeline that converts input speech in one language into spoken output in multiple target languages, maintaining speaker tone, emotion, and rhythm as much as possible.

# 🎙️ Voice → Text → Translate → Voice (ES/VI/JA)

Ứng dụng Gradio nhận **audio** đầu vào (mic hoặc upload), **nhận diện lời nói** (AssemblyAI), **dịch** sang 3 ngôn ngữ (Tây Ban Nha / Việt / Nhật), rồi **tổng hợp tiếng nói** (ElevenLabs) cho mỗi bản dịch. Có bước **làm mượt dấu câu** và **tăng âm lượng** nhẹ đầu ra.

---

## ✨ Tính năng
- Nhận giọng nói → văn bản (ASR) với **AssemblyAI**
- Dịch EN → **es/vi/ja** bằng `translate`
- TTS đa ngôn ngữ qua **ElevenLabs** (`eleven_multilingual_v2`)
- Tăng âm lượng đầu ra với **pydub**
- Giao diện **Gradio** thân thiện (mic / upload)

---

## 🧰 Yêu cầu hệ thống
- Python 3.10+ (khuyến nghị 3.10 hoặc 3.11)
- **ffmpeg** đã cài đặt trong hệ điều hành (pydub cần)
  - **Windows (chọn 64-bit):** tải từ https://www.gyan.dev/ffmpeg/builds/ → giải nén, thêm `.../ffmpeg/bin` vào `PATH`
  - **macOS:** `brew install ffmpeg`
  - **Ubuntu/Debian:** `sudo apt-get update && sudo apt-get install -y ffmpeg`

---

## ⚙️ Chuẩn bị môi trường

```bash
# 1) Clone repo
git clone <https://github.com/PhamLeTanThinh/MSE_PYTHON_GROUP_PROJECT.git>
cd MSE_PYTHON_GROUP_PROJECT

# 2) Tạo virtual env
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

# 3) Cài dependencies
pip install -r requirements.txt
