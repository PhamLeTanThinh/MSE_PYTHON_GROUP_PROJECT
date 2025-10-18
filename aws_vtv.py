import os
import uuid
import time
import boto3
import requests
import gradio as gr
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime  # <-- THÊM MỚI

# Tải biến môi trường (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY,...)
load_dotenv(override=True, dotenv_path=".env.aws")

# Lấy các biến cấu hình
AWS_REGION = os.getenv("AWS_REGION")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME")

if not AWS_REGION or not S3_BUCKET_NAME:
    raise RuntimeError(
        "Thiếu AWS_REGION hoặc S3_BUCKET_NAME trong file .env"
    )
print(S3_BUCKET_NAME)
# ====== Khởi tạo AWS Clients ======
s3_client = boto3.client("s3", region_name=AWS_REGION)
transcribe_client = boto3.client("transcribe", region_name=AWS_REGION)
translate_client = boto3.client("translate", region_name=AWS_REGION)
polly_client = boto3.client("polly", region_name=AWS_REGION)


# ====== Core functions (AWS Version) ======

def aws_audio_transcription(audio_file_path: str):
    """
    Phiên âm audio sử dụng Amazon Transcribe.
    (Giữ nguyên như code trước)
    """
    job_name = f"transcribe-job-{uuid.uuid4()}"
    file_key = f"uploads/{os.path.basename(audio_file_path)}"
    s3_uri = f"s3://{S3_BUCKET_NAME}/{file_key}"
    
    print(f"Uploading {audio_file_path} to {s3_uri}...")
    try:
        s3_client.upload_file(audio_file_path, S3_BUCKET_NAME, file_key)
    except Exception as e:
        raise gr.Error(f"Lỗi khi upload S3: {e}")

    print(f"Starting Transcribe job: {job_name}...")
    try:
        transcribe_client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={'MediaFileUri': s3_uri},
            MediaFormat=Path(audio_file_path).suffix.lstrip('.'),
            LanguageCode='en-US'
        )
    except Exception as e:
        s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=file_key)
        raise gr.Error(f"Lỗi khi bắt đầu Transcribe job: {e}")

    while True:
        try:
            status_response = transcribe_client.get_transcription_job(
                TranscriptionJobName=job_name
            )
            status = status_response['TranscriptionJob']['TranscriptionJobStatus']
            
            if status == 'COMPLETED':
                print("Transcribe job hoàn tất.")
                break
            elif status == 'FAILED':
                reason = status_response['TranscriptionJob']['FailureReason']
                raise gr.Error(f"Transcribe job thất bại: {reason}")
                
            print("Đang chờ Transcribe job (5 giây)...")
            time.sleep(5)
        except Exception as e:
            raise gr.Error(f"Lỗi khi kiểm tra trạng thái job: {e}")

    try:
        result_uri = status_response['TranscriptionJob']['Transcript']['TranscriptFileUri']
        result_json = requests.get(result_uri).json()
        transcript_text = result_json['results']['transcripts'][0]['transcript']
    except Exception as e:
        raise gr.Error(f"Lỗi khi lấy kết quả phiên âm: {e}")
        
    try:
        print("Đang dọn dẹp tài nguyên AWS...")
        transcribe_client.delete_transcription_job(TranscriptionJobName=job_name)
        s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=file_key)
    except Exception as e:
        print(f"Cảnh báo: Lỗi khi dọn dẹp tài nguyên (Job: {job_name}): {e}")

    return transcript_text


def aws_text_translation(text: str, target_lang: str):
    """
    Dịch văn bản sử dụng Amazon Translate.
    (Giữ nguyên như code trước)
    """
    try:
        response = translate_client.translate_text(
            Text=text,
            SourceLanguageCode="en",
            TargetLanguageCode=target_lang
        )
        return response['TranslatedText']
    except Exception as e:
        raise gr.Error(f"Lỗi Amazon Translate ({target_lang}): {e}")


def aws_text_to_speech(text: str, voice_id: str, target_lang: str):
    """
    Tổng hợp giọng nói và TẢI TRỰC TIẾP LÊN S3.
    Trả về một pre-signed URL để Gradio có thể phát.
    """
    try:
        # 1. Gọi API Polly để lấy AudioStream
        response = polly_client.synthesize_speech(
            Text=text,
            OutputFormat="mp3",
            VoiceId=voice_id,
            Engine="neural"
        )
    except Exception as e:
        raise gr.Error(f"Lỗi Amazon Polly (Voice: {voice_id}): {e}")

    # 2. Tạo tên file S3 theo format yêu cầu
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_key = f"outputs/{target_lang}_{timestamp}.mp3" # Thêm thư mục 'outputs' cho gọn gàng

    # 3. Tải stream trực tiếp lên S3 (thay vì ghi ra file)
    try:
        # Đọc toàn bộ stream audio
        audio_data = response['AudioStream'].read()
        
        # Tải lên S3
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=file_key,
            Body=audio_data,
            ContentType="audio/mpeg" # Chỉ định content type
        )
        print(f"Đã tải file audio lên S3: s://{S3_BUCKET_NAME}/{file_key}")

    except Exception as e:
        raise gr.Error(f"Lỗi khi tải file audio lên S3: {e}")

    # 4. Tạo Pre-signed URL để Gradio có thể truy cập
    try:
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': S3_BUCKET_NAME, 'Key': file_key},
            ExpiresIn=3600  # URL có hiệu lực trong 1 giờ (3600 giây)
        )
        return presigned_url
        
    except Exception as e:
        raise gr.Error(f"Lỗi khi tạo pre-signed URL: {e}")


def voice_to_voice_aws(audio_file):
    
    # 1. Phiên âm (Audio -> Text)
    try:
        text = aws_audio_transcription(audio_file)
        if not text:
            raise gr.Error("Phiên âm thất bại, trả về text rỗng.")
    except gr.Error as e:
        raise e
    except Exception as e:
        raise gr.Error(f"Lỗi phiên âm không xác định: {e}")

    # 2. Dịch (Text -> Translated Texts)
    es_translation = aws_text_translation(text, "es")
    ja_translation = aws_text_translation(text, "ja")
    fr_translation = aws_text_translation(text, "fr")

    # 3. Tổng hợp giọng nói (Translated Texts -> Audio S3 URLs)
    # Cập nhật các lời gọi hàm để truyền thêm 'target_lang'
    
    es_audio_url = aws_text_to_speech(es_translation, "Mia", "es")
    ja_audio_url = aws_text_to_speech(ja_translation, "Kazuha", "ja")
    fr_audio_url = aws_text_to_speech(fr_translation, "Lea", "fr")

    # Trả về trực tiếp các URL (không cần dùng Path() nữa)
    return es_audio_url, ja_audio_url, fr_audio_url


# ====== Gradio UI ======
audio_input = gr.Audio(sources=["microphone", "upload"], type="filepath")

demo = gr.Interface(
    fn=voice_to_voice_aws,
    inputs=audio_input,
    outputs=[
        gr.Audio(label="Spanish (Tiếng Tây Ban Nha)", type="filepath"), # Gradio tự nhận diện URL
        gr.Audio(label="Japanese (Tiếng Nhật)", type="filepath"),
        gr.Audio(label="French (Tiếng Pháp)", type="filepath"),
    ],
    title="Voice → Text → Translate → Voice (AWS S3 Version)",
    description="Sử dụng Amazon Transcribe, Translate, và Polly. Audio được lưu trực tiếp lên S3.",
)

if __name__ == "__main__":
    demo.launch()