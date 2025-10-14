import os
import re
import time
import requests
from dotenv import load_dotenv

import gradio as gr
import assemblyai as aai
from translate import Translator
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings
from pydub import AudioSegment

# ======================
# 1️⃣ Load API keys
# ======================
load_dotenv(override=True)

def _get_keys():
    aai_key = os.getenv("ASSEMBLYAI_API_KEY")
    el_key  = os.getenv("ELEVENLABS_API_KEY")
    zalo_key = os.getenv("ZALO_TTS_KEY")
    if not aai_key or not el_key or not zalo_key:
        raise RuntimeError("Thiếu ASSEMBLYAI_API_KEY hoặc ELEVENLABS_API_KEY hoặc ZALO_TTS_KEY trong .env")
    return aai_key, el_key, zalo_key

def _init_clients():
    aai_key, el_key, _ = _get_keys()
    aai.settings.api_key = aai_key
    return ElevenLabs(api_key=el_key)

el_client = _init_clients()

# ======================
# 2️⃣ Voice map (ElevenLabs)
# ======================
VOICE_MAP = {
    "es": "21m00Tcm4TlvDq8ikWAM",  # Rachel
    "ja": "ErXwobaYiN019PkySvjV",  # Antoni
}

# ======================
# 3️⃣ Utils
# ======================
def _soft_punctuate(text: str) -> str:
    """Thêm dấu câu nhẹ để giúp TTS đọc tự nhiên hơn."""
    t = text.strip()
    t = re.sub(r"\b(và|nhưng|tuy nhiên|sau đó|tiếp theo)\b", r", \1", t, flags=re.IGNORECASE)
    if not re.search(r"[\.!?…]$", t):
        t = t + "."
    t = t[0].upper() + t[1:] if t else t
    return t

def _boost_volume(mp3_path: str, gain_db: float = 6.0) -> str:
    """Tăng âm lượng file đầu ra một chút."""
    audio = AudioSegment.from_file(mp3_path)
    louder = audio.apply_gain(gain_db)
    louder.export(mp3_path, format="mp3")
    return mp3_path

# ======================
# 4️⃣ Speech-to-Text (AssemblyAI)
# ======================
def audio_transcription(audio_file_path: str):
    transcriber = aai.Transcriber()
    return transcriber.transcribe(audio_file_path)

# ======================
# 5️⃣ Translation
# ======================
def text_translation(text: str):
    es_text = Translator(from_lang="en", to_lang="es").translate(text)
    vi_text = Translator(from_lang="en", to_lang="vi").translate(text)
    ja_text = Translator(from_lang="en", to_lang="ja").translate(text)
    return _soft_punctuate(es_text), _soft_punctuate(vi_text), _soft_punctuate(ja_text)

# ======================
# 6️⃣ ElevenLabs TTS (Spanish / Japanese)
# ======================
def text_to_speech(text: str, out_path: str, voice_id: str):
    stream = el_client.text_to_speech.convert(
        voice_id=voice_id,
        model_id="eleven_multilingual_v2",
        output_format="mp3_44100_128",
        text=text,
        voice_settings=VoiceSettings(
            stability=0.55,
            similarity_boost=0.6,
            style=0.55,
            use_speaker_boost=False,
        ),
    )
    with open(out_path, "wb") as f:
        for chunk in stream:
            if chunk:
                f.write(chunk)
    _boost_volume(out_path, gain_db=3.0)
    return out_path

# ======================
# 7️⃣ Zalo TTS (Vietnamese)
# ======================
def text_to_speech_vi_zalo(text: str, out_path: str):
    zalo_key = os.getenv("ZALO_TTS_KEY")
    if not zalo_key:
        raise RuntimeError("Thiếu ZALO_TTS_KEY trong .env")

    url = "https://api.zalo.ai/v1/tts/synthesize"
    headers = {"apikey": zalo_key}
    data = {
        "input": text,
        "speaker_id": "1",  # 1 = Nữ Bắc, 2 = Nam Bắc, 3 = Nữ Nam, 4 = Nam Nam
        "speed": "1.0",
    }

    try:
        resp = requests.post(url, headers=headers, data=data, timeout=10)
        if resp.status_code != 200:
            raise Exception(f"Zalo API lỗi: {resp.text}")
        
        audio_url = resp.json()["data"]["url"]
        if not audio_url:
            raise Exception("Không nhận được url từ Zalo API")

        # Tải file audio
        for i in range(10):
            time.sleep(1)
            r = requests.get(audio_url)
            if len(r.content) > 5000:
                with open(out_path, "wb") as f:
                    f.write(r.content)
                _boost_volume(out_path, gain_db=3.0)
                return out_path
        raise Exception("Zalo TTS timeout sau nhiều lần thử")

    except Exception as e:
        print(f"Zalo TTS lỗi: {e}")
        # fallback ElevenLabs (chỉ khi Zalo chết)
        return text_to_speech(text, out_path, voice_id="A5w1fw5x0uXded1LDvZp")

# ======================
# 8️⃣ Main Pipeline
# ======================
def voice_to_voice(audio_file):
    transcription = audio_transcription(audio_file)
    if transcription.error:
        raise gr.Error(transcription.error)

    text = transcription.text or ""
    if not text:
        raise gr.Error("Không nhận được nội dung từ audio.")

    es_translation, vi_translation, ja_translation = text_translation(text)

    print("vi_translation:", vi_translation)

    # Spanish & Japanese → ElevenLabs
    es_path = text_to_speech(es_translation, "es_translation.mp3", VOICE_MAP["es"])
    ja_path = text_to_speech(ja_translation, "ja_translation.mp3", VOICE_MAP["ja"])

    # Vietnamese → Zalo TTS
    vi_path = text_to_speech_vi_zalo(vi_translation, "vi_translation.mp3")

    return es_path, vi_path, ja_path

# ======================
# 9️⃣ Gradio UI
# ======================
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
    description="Vietnamese voice sử dụng Zalo TTS để đọc tự nhiên, nhanh và ổn định.",
)

if __name__ == "__main__":
    demo.launch()
