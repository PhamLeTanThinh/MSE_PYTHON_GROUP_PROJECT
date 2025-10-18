# 🎙️ Dịch Giọng Nói Đa Ngôn Ngữ (Voice-to-Voice Translator)

Đây là một ứng dụng web được xây dựng bằng Python và **Gradio**, cho phép người dùng ghi âm hoặc tải lên một file âm thanh, sau đó nhận lại bản dịch của file đó dưới dạng văn bản và âm thanh ở nhiều ngôn ngữ khác nhau cùng một lúc.

Ứng dụng này tích hợp nhiều API và thư viện khác nhau để tạo ra một quy trình "voice-to-voice" hoàn chỉnh.

## ✨ Tính năng chính

-    **Đầu vào linh hoạt:** Chấp nhận ghi âm trực tiếp từ microphone hoặc tải lên file âm thanh.
-    **Nhận dạng Giọng nói:** Sử dụng **AssemblyAI** để chuyển đổi giọng nói thành văn bản với độ chính xác cao.
-    **Tự động Phát hiện Ngôn ngữ:** Dùng **langdetect** để tự động xác định ngôn ngữ của văn bản gốc.
-    **Dịch Đa Ngôn ngữ:** Dùng **Deep Translator (Google)** để dịch văn bản gốc sang nhiều ngôn ngữ mục tiêu do người dùng chọn.
-    **Tổng hợp Giọng nói:** Dùng **gTTS (Google Text-to-Speech)** để chuyển các văn bản đã dịch thành file âm thanh.
-    **Giao diện Động:** Tự động hiển thị các khối kết quả (âm thanh + nút tải về) tương ứng với số lượng ngôn ngữ được chọn (tối đa 5).

## 🏗️ Kiến trúc Ứng dụng

Kiến trúc của ứng dụng này xoay quanh **Gradio** đóng vai trò là "bộ điều khiển" (Controller) và giao diện người dùng (View), kết nối các dịch vụ bên ngoài (Models/Services) để xử lý logic.

1.   **Gradio (`gr.Blocks`)**: Cung cấp giao diện web. Nó không chỉ nhận đầu vào (âm thanh, lựa chọn ngôn ngữ) mà còn được thiết kế "động". Nó tạo trước một số lượng `MAX_OUTPUTS` (ví dụ: 5) các khối hiển thị kết quả và ẩn tất cả chúng đi. Dựa trên kết quả xử lý, nó sẽ quyết định hiển thị và điền dữ liệu vào `N` khối đầu tiên và giữ các khối còn lại ở trạng thái ẩn.
2.   **AssemblyAI (`aai`)**: Dịch vụ bên ngoài, đóng vai trò là "Công cụ Chuyển đổi Giọng nói thành Văn bản" (Speech-to-Text Engine).
3.   **LangDetect (`detect`)**: Thư viện nội bộ, đóng vai trò là "Công cụ Phát hiện Ngôn ngữ".
4.   **Deep Translator (`GoogleTranslator`)**: Thư viện nội bộ (gọi API Google Translate miễn phí), đóng vai trò là "Công cụ Dịch máy" (Translation Engine).
5.   **Google Text-to-Speech (`gTTS`)**: Thư viện nội bộ, đóng vai trò là "Công cụ Tổng hợp Giọng nói" (Text-to-Speech Engine).
6.   **Thư mục `temp_outputs/`**: Một thư mục trên máy chủ để lưu trữ tạm thời các file `.mp3` được tạo ra trước khi chúng được phục vụ cho người dùng tải về.

## 📊 Sơ đồ Luồng Xử lý (Flow Diagram)

Sơ đồ dưới đây được tạo từ `draw.io` (xuất file `.svg`, là một định dạng XML) và mô tả luồng xử lý dữ liệu của ứng dụng.

(Xem hướng dẫn tạo file sơ đồ ở phần dưới)

![Sơ đồ luồng xử lý](flow_diagram.svg)

## ⚙️ Luồng xử lý chi tiết (Step-by-Step)

Khi người dùng nhấn nút "Dịch ngay", hàm `voice_to_voice_translator` sẽ được kích hoạt và thực hiện các bước sau:

1.   **Kiểm tra đầu vào**: Xác thực rằng người dùng đã cung cấp file âm thanh và đã chọn ít nhất một ngôn ngữ đầu ra (nhưng không quá `MAX_OUTPUTS`).
2.   **Bước 1: Chuyển đổi Giọng nói (STT)**:
     -    Hàm `transcribe_audio` được gọi.
     -    File âm thanh được gửi đến API của **AssemblyAI**.
     -    AssemblyAI trả về nội dung văn bản (transcript).
3.   **Bước 2: Phát hiện Ngôn ngữ**:
     -    Văn bản vừa nhận dạng được đưa vào thư viện `langdetect`.
     -    `langdetect` trả về mã ngôn ngữ của văn bản gốc (ví dụ: `en`, `vi`).
4.   **Bước 3: Dịch thuật (Translate)**:
     -    Hàm `translate_text` được gọi.
     -    Nó lặp qua danh sách các ngôn ngữ mục tiêu do người dùng chọn.
     -    Với mỗi ngôn ngữ, nó sử dụng `GoogleTranslator` (của `deep-translator`) để dịch văn bản gốc sang ngôn ngữ đó.
     -    Kết quả được lưu trong một dictionary, ví dụ: `{'vi': 'Xin chào', 'fr': 'Bonjour'}`.
5.   **Bước 4: Tổng hợp Giọng nói (TTS)**:
     -    Hàm chính lặp qua dictionary các bản dịch.
     -    Với mỗi bản dịch, hàm `text_to_speech` được gọi.
     -    **gTTS** được sử dụng để tạo một đối tượng âm thanh từ văn bản dịch và mã ngôn ngữ tương ứng.
     -    File âm thanh được lưu vào thư mục `temp_outputs` với một tên file `uuid` duy nhất (ví dụ: `output_vi_..._uuid.mp3`).
6.   **Bước 5: Cập nhật Giao diện Động**:
     -    Hàm `voice_to_voice_translator` chuẩn bị một `tuple` trả về.
     -    `tuple` này có độ dài cố định, tương ứng với _tất cả_ các component output (bao gồm cả các component đang bị ẩn).
     -    Đối với các ngôn ngữ được dịch thành công, nó truyền vào:
          -    `gr.Group(visible=True)` để hiển thị khối.
          -    Markdown cho tên ngôn ngữ.
          -    Đường dẫn file `.mp3` cho trình phát âm thanh.
          -    Đường dẫn file `.mp3` cho nút tải về.
     -    Đối với các "khe" (slot) còn trống (từ số ngôn ngữ đã dịch đến `MAX_OUTPUTS`), nó truyền vào `gr.Group(visible=False)` để đảm bảo chúng vẫn bị ẩn.
     -    Gradio nhận `tuple` này và cập nhật toàn bộ giao diện chỉ trong một lần.

## 🔧 Cài đặt (Setup)

1.   Clone repository này về máy.

2.   Tạo một file `.env` ở thư mục gốc của dự án. Lấy API key của bạn từ [AssemblyAI](https://www.assemblyai.com/) và thêm vào file:

     ```
     ASSEMBLYAI_API_KEY="YOUR_API_KEY_HERE"
     ```

3.   (Khuyến nghị) Tạo và kích hoạt một môi trường ảo (virtual environment):

     ```bash
     python -m venv venv
     # Trên Windows
     .\venv\Scripts\activate
     # Trên macOS/Linux
     source venv/bin/activate
     ```

4.   Tạo file `requirements.txt` và cài đặt các thư viện (chạy các lệnh này trong terminal):

     ```bash
     # Tạo file requirements.txt
     echo "gradio" > requirements.txt
     echo "assemblyai" >> requirements.txt
     echo "gTTS" >> requirements.txt
     echo "langdetect" >> requirements.txt
     echo "deep-translator" >> requirements.txt
     echo "python-dotenv" >> requirements.txt

     # Cài đặt từ file vừa tạo
     pip install -r requirements.txt
     ```

## 🚀 Cách sử dụng (Usage)

Chạy ứng dụng bằng lệnh:

```bash
python advanced_vtv.py
```
