import os
from pathlib import Path
import re

import gradio as gr
import assemblyai as aai
from translate import Translator
from dotenv import load_dotenv

from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings

# (Âm lượng) xử lý file sau TTS
from pydub import AudioSegment

# ====== Load API keys từ .env ======
# luôn ưu tiên .env, kể cả khi env hệ thống đã đặt
load_dotenv(override=True)

def _get_keys():
    aai_key = os.getenv("ASSEMBLYAI_API_KEY")
    el_key  = os.getenv("ELEVENLABS_API_KEY")
    if not aai_key or not el_key:
        raise RuntimeError("Thiếu ASSEMBLYAI_API_KEY hoặc ELEVENLABS_API_KEY trong .env")
    return aai_key, el_key

def _init_clients():
    aai_key, el_key = _get_keys()
    aai.settings.api_key = aai_key
    return ElevenLabs(api_key=el_key)

el_client = _init_clients()  # tạo client mỗi lần khởi động file

# ====== Voice map cho từng ngôn ngữ (điền voice_id có hỗ trợ ngôn ngữ tương ứng) ======
# Gợi ý: chọn giọng tiếng Việt trong tài khoản ElevenLabs (marketplace hoặc voice cá nhân)
VOICE_MAP = {
    "es": "21m00Tcm4TlvDq8ikWAM",  # ví dụ: Rachel (ok cho ES/EN, tuỳ m thay)
    "vi": "JDbnZf9C4zfUzF0EuIch",  # <-- thay bằng voice_id tiếng Việt thật sự trong account
    "ja": "ErXwobaYiN019PkySvjV",  # ví dụ: Antoni (chỉ là mẫu, m nên chọn voice hợp JA)
}

# ====== Utils ======
def _soft_punctuate(text: str) -> str:
    """
    Heuristic nhẹ để thêm dấu câu nếu thiếu,
    giúp TTS đọc mạch lạc hơn (đặc biệt tiếng Việt).
    """
    t = text.strip()

    # Thêm dấu phẩy sau các từ nối dài (rất đơn giản, không phải NLP)
    t = re.sub(r"\b(và|nhưng|tuy nhiên|sau đó|tiếp theo)\b", r", \1", t, flags=re.IGNORECASE)

    # Nếu chưa có dấu kết câu, thêm dấu chấm.
    if not re.search(r"[\.!?…]$", t):
        t = t + "."

    # Viết hoa chữ đầu nếu chưa
    t = t[0].upper() + t[1:] if t else t
    return t

def _boost_volume(mp3_path: str, gain_db: float = 6.0) -> str:
    audio = AudioSegment.from_file(mp3_path)
    louder = audio.apply_gain(gain_db)
    louder.export(mp3_path, format="mp3")
    return mp3_path

# ====== Core functions ======
def audio_transcription(audio_file_path: str):
    transcriber = aai.Transcriber()
    # API mới của assemblyai trả về object có .text và .error
    return transcriber.transcribe(audio_file_path)

def text_translation(text: str):
    # Ở đây giả sử input là EN (do m đang dịch từ EN -> ES/VI/JA).
    # Nếu input là VN/KR/... thì nên auto-detect ngôn ngữ trước rồi chuyển hướng pipeline.
    es_text = Translator(from_lang="en", to_lang="es").translate(text)
    vi_text = Translator(from_lang="en", to_lang="vi").translate(text)
    ja_text = Translator(from_lang="en", to_lang="ja").translate(text)
    # Thêm dấu câu nhẹ
    return _soft_punctuate(es_text), _soft_punctuate(vi_text), _soft_punctuate(ja_text)

def text_to_speech(text: str, out_path: str, voice_id: str):
    stream = el_client.text_to_speech.convert(
        voice_id=voice_id,
        model_id="eleven_multilingual_v2",   # model đa ngôn ngữ mới
        output_format="mp3_44100_128",
        text=text,
        voice_settings=VoiceSettings(
            stability=0.55,           # giảm nhẹ để nói linh hoạt hơn
            similarity_boost=0.6,    # giữ đặc trưng voice
            style=0.55,               # tăng diễn cảm một chút
            use_speaker_boost=False,  # tăng hiện diện/độ to
        ),
    )
    with open(out_path, "wb") as f:
        for chunk in stream:
            if chunk:
                f.write(chunk)

    # Boost thêm âm lượng đầu ra (3 dB). Có thể giảm nếu bị clip.
    _boost_volume(out_path, gain_db=3.0)
    return out_path

def voice_to_voice(audio_file):
    # 1) STT
    transcription = audio_transcription(audio_file)
    if transcription.error:
        raise gr.Error(transcription.error)

    text = transcription.text or ""
    if not text:
        raise gr.Error("Không nhận được nội dung từ audio.")

    # 2) Translate + nhẹ nhàng thêm dấu câu
    es_translation, vi_translation, ja_translation = text_translation(text)

    print('vi_translation: ', vi_translation)  # debug

    # 3) TTS - dùng voice phù hợp từng ngôn ngữ
    es_path = text_to_speech(es_translation, "es_translation.mp3", VOICE_MAP["es"])
    vi_path = text_to_speech(vi_translation, "vi_translation.mp3", VOICE_MAP["vi"])
    ja_path = text_to_speech(ja_translation, "ja_translation.mp3", VOICE_MAP["ja"])

    return es_path, vi_path, ja_path

# ====== Gradio UI ======
audio_input = gr.Audio(sources=["microphone", "upload"], type="filepath")

demo = gr.Interface(
    fn=voice_to_voice,
    inputs=audio_input,
    outputs=[
        gr.Audio(label="Spanish", type="filepath"),
        gr.Audio(label="Vietnamese", type="filepath"),
        gr.Audio(label="Japanese", type="filepath"),
    ],
    title="Voice → Text → Translate → Voice",
    description="Chọn voice_id tiếng Việt phù hợp sẽ tự nhiên hơn hẳn.",
)

if __name__ == "__main__":
    demo.launch()
