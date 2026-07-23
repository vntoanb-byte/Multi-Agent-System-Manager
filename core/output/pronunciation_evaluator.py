# pronunciation_evaluator.py

import sounddevice as sd
import soundfile as sf
import speech_recognition as sr
import Levenshtein
import os
import numpy as np
import time

# --- Configuration ---
SAMPLE_RATE = 16000  # Hz, common for speech recognition
RECORD_DURATION = 5  # seconds
AUDIO_FILE_PATH = "user_pronunciation.wav"
LANGUAGE_CODE = "zh-CN" # Chinese (Mandarin, Simplified) for Google Speech Recognition

# --- Helper Functions ---

def record_audio(filename: str, duration: int, samplerate: int):
    """
    Records audio from the default microphone and saves it to a WAV file.

    Args:
        filename (str): The path to save the recorded audio file.
        duration (int): The duration of the recording in seconds.
        samplerate (int): The sample rate for the recording (e.g., 16000 Hz).
    """
    print(f"Bắt đầu ghi âm trong {duration} giây. Hãy phát âm câu tiếng Trung...")
    try:
        # Record audio
        recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1, dtype='int16')
        sd.wait()  # Wait until recording is finished
        
        # Normalize to float and save
        # soundfile expects float data, so convert int16 to float and normalize
        max_val = np.iinfo(recording.dtype).max
        normalized_recording = recording.astype(np.float32) / max_val
        sf.write(filename, normalized_recording, samplerate)
        print(f"Đã ghi âm và lưu vào: {filename}")
    except Exception as e:
        print(f"Lỗi khi ghi âm: {e}")
        print("Đảm bảo microphone được kết nối và cấp quyền truy cập.")
        # Clean up any partially created file
        if os.path.exists(filename):
            os.remove(filename)
        raise

def transcribe_audio(filename: str, language: str) -> str:
    """
    Transcribes audio from a WAV file using Google Web Speech API.

    Args:
        filename (str): The path to the audio file.
        language (str): The language code for transcription (e.g., 'zh-CN').

    Returns:
        str: The transcribed text, or an empty string if transcription fails.
    """
    r = sr.Recognizer()
    try:
        with sr.AudioFile(filename) as source:
            audio = r.record(source)  # Read the entire audio file
        
        print("Đang nhận diện giọng nói...")
        # Use Google Web Speech API for transcription
        # This uses the free API, which has usage limits.
        # For production, consider Google Cloud Speech-to-Text API with an API key.
        text = r.recognize_google(audio, language=language)
        print(f"Văn bản được nhận diện: '{text}'")
        return text
    except sr.UnknownValueError:
        print("Google Speech Recognition không thể hiểu âm thanh.")
        return ""
    except sr.RequestError as e:
        print(f"Không thể yêu cầu dịch vụ từ Google Speech Recognition; {e}")
        return ""
    except FileNotFoundError:
        print(f"Lỗi: Không tìm thấy file âm thanh tại '{filename}'")
        return ""
    except Exception as e:
        print(f"Lỗi không xác định khi nhận diện giọng nói: {e}")
        return ""

def evaluate_pronunciation(reference_text: str, transcribed_text: str) -> dict:
    """
    Compares the transcribed text with the reference text and provides feedback.

    Args:
        reference_text (str): The correct standard text.
        transcribed_text (str): The text transcribed from user's speech.

    Returns:
        dict: A dictionary containing accuracy score and feedback message.
    """
    if not transcribed_text:
        return {
            "accuracy_score": 0.0,
            "feedback": "Không thể nhận diện giọng nói của bạn. Hãy thử lại."
        }

    # Convert both to lowercase for case-insensitive comparison (if applicable, less relevant for Chinese)
    # For Chinese, we focus on character matching.
    
    # Calculate Levenshtein distance (edit distance)
    # This measures the minimum number of single-character edits (insertions, deletions, substitutions)
    # required to change one word into the other.
    distance = Levenshtein.distance(reference_text, transcribed_text)
    
    # Calculate similarity ratio
    # A higher ratio means higher similarity.
    max_len = max(len(reference_text), len(transcribed_text))
    if max_len == 0: # Handle empty strings
        accuracy_score = 1.0 if not reference_text and not transcribed_text else 0.0
    else:
        accuracy_score = (max_len - distance) / max_len
    
    feedback = ""
    if accuracy_score >= 0.9:
        feedback = "Tuyệt vời! Phát âm của bạn rất chính xác."
    elif accuracy_score >= 0.7:
        feedback = "Khá tốt! Phát âm của bạn tương đối chính xác."
    elif accuracy_score >= 0.5:
        feedback = "Cần luyện tập thêm. Có một số lỗi phát âm."
    else:
        feedback = "Hãy cố gắng hơn nữa. Phát âm của bạn còn nhiều sai sót."

    return {
        "accuracy_score": round(accuracy_score * 100, 2), # Percentage
        "feedback": feedback,
        "reference_text": reference_text,
        "transcribed_text": transcribed_text,
        "levenshtein_distance": distance
    }

# --- Main Execution ---

if __name__ == "__main__":
    # Example Chinese phrase to evaluate
    # Reference: "你好，世界" (Nǐ hǎo, shìjiè - Hello, world)
    REFERENCE_PHRASE = "你好世界" # Simplified for direct character comparison without punctuation

    print("--- Module Đánh giá Phát âm Tiếng Trung ---")
    print(f"Câu cần phát âm: '{REFERENCE_PHRASE}'")
    print("Chuẩn bị ghi âm...")
    time.sleep(1) # Give user a moment to prepare

    try:
        # 1. Record user's voice
        record_audio(AUDIO_FILE_PATH, RECORD_DURATION, SAMPLE_RATE)

        # 2. Transcribe the recorded audio
        user_transcription = transcribe_audio(AUDIO_FILE_PATH, LANGUAGE_CODE)

        # 3. Evaluate pronunciation and provide feedback
        evaluation_results = evaluate_pronunciation(REFERENCE_PHRASE, user_transcription)

        print("\n--- Kết quả Đánh giá ---")
        print(f"Câu chuẩn:      '{evaluation_results['reference_text']}'")
        print(f"Bạn đã nói:     '{evaluation_results['transcribed_text']}'")
        print(f"Độ chính xác:   {evaluation_results['accuracy_score']}%")
        print(f"Phản hồi:       {evaluation_results['feedback']}")

    except Exception as e:
        print(f"\nĐã xảy ra lỗi nghiêm trọng trong quá trình: {e}")
    finally:
        # Clean up the audio file
        if os.path.exists(AUDIO_FILE_PATH):
            os.remove(AUDIO_FILE_PATH)
            print(f"Đã xóa file âm thanh tạm thời: {AUDIO_FILE_PATH}")