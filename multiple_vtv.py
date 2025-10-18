import gradio as gr
# openai không cần cho dịch thuật nữa, nhưng có thể giữ nếu dùng cho việc khác
# import openai 
import assemblyai as aai
import os
import uuid
# import zipfile # <-- Không cần tạo zip nữa
import logging

from gtts import gTTS, lang
from langdetect import detect, LangDetectException
from deep_translator import GoogleTranslator
from dotenv import load_dotenv

load_dotenv(override=True)

# --- Cấu hình ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY")
if not ASSEMBLYAI_API_KEY:
    raise ValueError("Vui lòng thiết lập biến môi trường ASSEMBLYAI_API_KEY")
aai.settings.api_key = ASSEMBLYAI_API_KEY

if not os.path.exists("temp_outputs"):
    os.makedirs("temp_outputs")

supported_languages = lang.tts_langs()
language_choices = {f"{name.capitalize()} ({code})": code for code, name in supported_languages.items()}

# === THAY ĐỔI: Đặt số lượng output tối đa ===
MAX_OUTPUTS = 5 # Giới hạn số lượng ngôn ngữ dịch cùng lúc

# --- Các hàm xử lý cốt lõi ---

def transcribe_audio(audio_path):
    """
    Bước 1: Dùng AssemblyAI để chuyển âm thanh thành văn bản.
    Bước 2: Dùng langdetect để phát hiện ngôn ngữ từ văn bản đó.
    """
    try:
        logging.info(f"Bắt đầu chuyển đổi giọng nói bằng AssemblyAI cho file: {audio_path}")
        transcriber = aai.Transcriber()
        transcript = transcriber.transcribe(audio_path)

        if transcript.status == aai.TranscriptStatus.error:
            raise RuntimeError(f"Lỗi AssemblyAI: {transcript.error}")
        if not transcript.text or transcript.text.strip() == "":
            raise ValueError("AssemblyAI không nhận dạng được văn bản từ âm thanh.")
        
        text = transcript.text
        logging.info(f"AssemblyAI đã nhận dạng văn bản: '{text}'")

        lang_code = detect(text)
        logging.info(f"Langdetect đã phát hiện ngôn ngữ: {lang_code}")
        
        detected_lang_name = supported_languages.get(lang_code, lang_code)
        return text, lang_code, detected_lang_name.capitalize()
    except Exception as e:
        logging.error(f"Lỗi trong quá trình transcribe: {e}")
        return None, None, str(e)


def translate_text(text, source_lang, target_langs):
    """
    Dịch văn bản bằng Google Translate (miễn phí) thông qua deep-translator.
    """
    try:
        translations = {}
        logging.info(f"Bắt đầu dịch văn bản bằng Google Translate sang: {', '.join(target_langs)}")
        
        for lang_code in target_langs:
            translator = GoogleTranslator(source=source_lang, target=lang_code)
            translated_text = translator.translate(text)
            
            lang_name = supported_languages.get(lang_code, lang_code).capitalize()
            translations[lang_code] = translated_text
            logging.info(f"Đã dịch sang '{lang_name}': {translated_text}")
            
        return translations
    except Exception as e:
        logging.error(f"Lỗi trong quá trình dịch thuật với Google Translate: {e}")
        return {"error": str(e)}


def text_to_speech(text, lang_code):
    """Chuyển văn bản đã dịch thành file âm thanh."""
    try:
        tts = gTTS(text=text, lang=lang_code)
        file_path = os.path.join("temp_outputs", f"output_{lang_code}_{uuid.uuid4()}.mp3")
        tts.save(file_path)
        return file_path
    except Exception as e:
        return None

# === HÀM HỖ TRỢ CHO VIỆC TẠO OUTPUT ĐỘNG ===
def create_empty_return_state(transcription_message=None, error=False):
    """
    Helper to create a full-length return list in a hidden state.
    Điều này rất quan trọng để reset giao diện và ẩn tất cả các khối output.
    """
    if error:
        transcription_message = f"**Lỗi:** {transcription_message}"
    
    # 1 (transcription_out) + 1 (main_output_group) + (MAX_OUTPUTS * 4 components)
    return_list = [transcription_message]
    return_list.append(gr.Group(visible=False)) # Ẩn group chính
    
    # Ẩn tất cả các khối con
    for _ in range(MAX_OUTPUTS):
        return_list.append(gr.Group(visible=False)) # group_i
        return_list.append(None) # lang_label_i
        return_list.append(None) # audio_player_i
        return_list.append(None) # file_download_i
    
    return tuple(return_list)

# === HÀM CHÍNH ĐÃ ĐƯỢC CẬP NHẬT ===
def voice_to_voice_translator(audio_input, target_languages):
    """
    Quy trình hoàn chỉnh: Ghi âm -> Dịch -> Chuyển thành giọng nói.
    Hàm này giờ sẽ trả về một tuple dài để cập nhật tất cả component
    """
    if audio_input is None:
        return create_empty_return_state("Vui lòng cung cấp file âm thanh đầu vào.", error=True)
    if not target_languages:
        return create_empty_return_state("Vui lòng chọn ít nhất một ngôn ngữ đầu ra.", error=True)
    if len(target_languages) > MAX_OUTPUTS:
         return create_empty_return_state(f"Chỉ hỗ trợ tối đa {MAX_OUTPUTS} ngôn ngữ cùng lúc.", error=True)

    # 1. Chuyển giọng nói thành văn bản
    transcribed_text, source_lang_code, source_lang_name = transcribe_audio(audio_input)
    if not transcribed_text:
        return create_empty_return_state(f"Không thể xử lý âm thanh. Chi tiết: {source_lang_name}", error=True)

    transcription_output = f"Phát hiện ngôn ngữ: **{source_lang_name}**\n\nNội dung: \"_{transcribed_text}_\""

    # 2. Dịch văn bản
    translations = translate_text(transcribed_text, source_lang_code, target_languages)
    if "error" in translations:
        # Cập nhật thông báo lỗi vào ô transcription và ẩn các output khác
        return create_empty_return_state(f"Lỗi khi dịch: {translations['error']}", error=True)
    
    # 3. Chuẩn bị đầu ra
    # Danh sách trả về sẽ chứa [transcription_output, main_group_visibility, group1, label1, audio1, file1, ...]
    return_list = [transcription_output]
    return_list.append(gr.Group(visible=True)) # Hiển thị group output chính

    num_translations = len(translations)
    
    for i in range(MAX_OUTPUTS):
        if i < num_translations:
            # Lấy thông tin cho ngôn ngữ thứ i
            lang_code = list(translations.keys())[i]
            text = list(translations.values())[i]
            lang_name = supported_languages.get(lang_code, lang_code).capitalize()
            
            # Tạo file âm thanh
            speech_file = text_to_speech(text, lang_code)
            
            if speech_file:
                # Nếu thành công, chuẩn bị component để hiển thị
                lang_label_md = f"#### {lang_name} ({lang_code})"
                return_list.append(gr.Group(visible=True))   # Hiển thị group_i
                return_list.append(lang_label_md)            # Cập nhật nhãn ngôn ngữ
                return_list.append(speech_file)              # Cập nhật đường dẫn cho audio player
                return_list.append(speech_file)              # Cập nhật đường dẫn cho nút download
            else:
                # Nếu lỗi, hiển thị thông báo lỗi
                lang_label_md = f"#### Lỗi tạo file cho {lang_name} ({lang_code})"
                return_list.append(gr.Group(visible=True))
                return_list.append(lang_label_md)
                return_list.append(None) # Không có audio
                return_list.append(None) # Không có file download
        else:
            # Nếu không có thêm ngôn ngữ nào, ẩn các khối còn lại
            return_list.append(gr.Group(visible=False))
            return_list.append(None)
            return_list.append(None)
            return_list.append(None)

    return tuple(return_list)


# === GIAO DIỆN ĐÃ ĐƯỢC CẬP NHẬT HOÀN TOÀN ===
with gr.Blocks(theme=gr.themes.Soft(primary_hue="blue", secondary_hue="sky")) as demo:
    gr.Markdown(
        """
        # 🎙️ Dịch Giọng Nói Đa Ngôn Ngữ
        Tải lên hoặc ghi âm giọng nói. Ứng dụng sẽ dịch và hiển thị trình phát âm thanh trực tiếp cho mỗi ngôn ngữ.
        """
    )
    with gr.Row(variant="panel"):
        # Cột Input 
        with gr.Column(scale=1):
            audio_in = gr.Audio(
                sources=["microphone", "upload"],
                type="filepath",
                label="Âm thanh đầu vào (Ghi âm hoặc Tải lên)"
            )
            lang_out = gr.CheckboxGroup(
                choices=list(language_choices.keys()),
                label=f"Chọn Ngôn ngữ Đầu ra (Tối đa {MAX_OUTPUTS})"
            )
            lang_out_values = gr.State([])
            def update_lang_values(selected_keys):
                return [language_choices[key] for key in selected_keys]
            lang_out.change(fn=update_lang_values, inputs=lang_out, outputs=lang_out_values)
            
            translate_btn = gr.Button("Dịch ngay", variant="primary")

        # Cột Output
        with gr.Column(scale=2):
            transcription_out = gr.Markdown(label="Kết quả nhận dạng giọng nói")
            
            # --- Vùng output động ---
            output_components = []
            
            # Tạo một group chính để chứa tất cả kết quả, ẩn nó đi
            with gr.Group(visible=False) as main_output_group:
                gr.Markdown("--- \n ### 🎵 Kết Quả Dịch")
                
                # Tạo trước MAX_OUTPUTS khối kết quả và ẩn chúng
                for i in range(MAX_OUTPUTS):
                    with gr.Group(visible=False) as group_i:
                        lang_label_i = gr.Markdown() # Nhãn ngôn ngữ
                        with gr.Row():
                            # Trình phát audio
                            audio_player_i = gr.Audio(label="Nghe", interactive=False, scale=2)
                            # Nút tải file
                            file_download_i = gr.File(label="Tải về", interactive=False, scale=1)
                    
                    # Thêm các component vào danh sách theo đúng thứ tự
                    output_components.append(group_i)
                    output_components.append(lang_label_i)
                    output_components.append(audio_player_i)
                    output_components.append(file_download_i)
            
            # Thêm group chính vào *đầu* danh sách output
            output_components.insert(0, main_output_group)
            # --- Hết vùng output động ---

    # Cập nhật click event để trỏ đến TẤT CẢ các component output
    translate_btn.click(
        fn=voice_to_voice_translator,
        inputs=[audio_in, lang_out_values],
        # Dùng toán tử * để "giải nén" danh sách,
        # trỏ [transcription_out, main_output_group, group_1, label_1, audio_1, file_1, group_2, ...]
        outputs=[transcription_out, *output_components]
    )

if __name__ == "__main__":
    demo.launch(debug=True)