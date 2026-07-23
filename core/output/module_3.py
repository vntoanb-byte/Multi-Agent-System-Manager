# backend/app/services/stt_service.py

import os
from google.cloud import speech_v1p1beta1 as speech
from google.cloud.speech_v1p1beta1 import types as speech_types
import io
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class STTService:
    """
    Service for performing Speech-to-Text transcription using Google Cloud Speech-to-Text API.
    """

    def __init__(self):
        """
        Initializes the STTService.
        Expects GOOGLE_APPLICATION_CREDENTIALS to be set in the environment,
        pointing to a service account key file.
        Alternatively, if running on Google Cloud infrastructure (e.g., GKE, Cloud Run, Compute Engine),
        it will automatically pick up credentials from the environment.
        """
        try:
            self.client = speech.SpeechClient()
            logger.info("Google Cloud Speech-to-Text client initialized.")
        except Exception as e:
            logger.error(f"Failed to initialize Google Cloud Speech-to-Text client: {e}")
            raise

    def transcribe_audio(self, audio_content: bytes, sample_rate_hertz: int, language_code: str = "zh-CN") -> dict:
        """
        Transcribes audio content using Google Cloud Speech-to-Text API.
        This method uses long_running_recognize, suitable for audio longer than 60 seconds.

        Args:
            audio_content: The audio content as bytes.
            sample_rate_hertz: The sample rate of the audio in Hertz (e.g., 16000, 44100).
            language_code: The language of the supplied audio. Defaults to Mandarin Chinese (zh-CN).
                           For other languages, refer to Google Cloud Speech-to-Text documentation.

        Returns:
            A dictionary containing the full transcript and a list of word-level timestamps.
            Example:
            {
                "full_transcript": "你好世界 学习英语很有趣",
                "word_timestamps": [
                    {"word": "你好", "start_time": 0.0, "end_time": 0.5},
                    {"word": "世界", "start_time": 0.5, "end_time": 1.0},
                    ...
                ]
            }
        Raises:
            Exception: If the transcription fails or times out.
        """
        audio = speech_types.RecognitionAudio(content=audio_content)

        config = speech_types.RecognitionConfig(
            encoding=speech_types.RecognitionConfig.AudioEncoding.LINEAR16, # Assuming audio is converted to LINEAR16 (e.g., 16-bit PCM WAV)
            sample_rate_hertz=sample_rate_hertz,
            language_code=language_code,
            enable_word_time_offsets=True,  # Enable word-level timestamps
            model="default", # Use "default" for general speech, or "video" for video-specific audio
            # punctuation_tagging=True # Uncomment to enable automatic punctuation
        )

        logger.info(f"Sending audio for long-running transcription (language: {language_code}, sample_rate: {sample_rate_hertz})...")
        try:
            # The long_running_recognize method returns an Operation object.
            # We need to wait for the operation to complete.
            operation = self.client.long_running_recognize(config=config, audio=audio)
            logger.info("Waiting for transcription to complete (this may take a while for long audio)...")
            
            # The .result() method blocks until the operation is complete or a timeout occurs.
            response = operation.result(timeout=600)  # Wait for up to 10 minutes (600 seconds)

            full_transcript_parts = []
            word_timestamps = []

            for result in response.results:
                # Each result might have multiple alternatives, usually the first one is the most accurate.
                if result.alternatives:
                    alternative = result.alternatives[0]
                    full_transcript_parts.append(alternative.transcript)

                    for word_info in alternative.words:
                        # Convert protobuf Duration objects to float seconds
                        start_s = word_info.start_time.seconds + word_info.start_time.nanos * 1e-9
                        end_s = word_info.end_time.seconds + word_info.end_time.nanos * 1e-9
                        word_timestamps.append({
                            "word": word_info.word,
                            "start_time": start_s,
                            "end_time": end_s
                        })

            logger.info("Transcription completed successfully.")
            return {
                "full_transcript": " ".join(full_transcript_parts),
                "word_timestamps": word_timestamps
            }

        except Exception as e:
            logger.error(f"Error during Google Cloud Speech-to-Text transcription: {e}")
            raise

# Example usage (for local testing purposes)
if __name__ == "__main__":
    # --- IMPORTANT SETUP FOR LOCAL TESTING ---
    # 1. Install Google Cloud Speech-to-Text client library:
    #    pip install google-cloud-speech
    # 2. Authenticate to Google Cloud:
    #    a) Create a Google Cloud project and enable the Speech-to-Text API.
    #    b) Create a service account key file (JSON) and download it.
    #    c) Set the GOOGLE_APPLICATION_CREDENTIALS environment variable:
    #       export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account-key.json"
    #       (On Windows: set GOOGLE_APPLICATION_CREDENTIALS="C:\path\to\your\service-account-key.json")
    # 3. Prepare an audio file:
    #    You need a WAV or FLAC audio file containing Chinese speech.
    #    You can extract audio from a video using `ffmpeg`:
    #    ffmpeg -i input_video.mp4 -ar 16000 -ac 1 -c:a pcm_s16le output_audio.wav
    #    - `input_video.mp4`: Your video file.
    #    - `-ar 16000`: Resample to 16kHz (common for speech recognition).
    #    - `-ac 1`: Convert to mono audio.
    #    - `-c:a pcm_s16le`: Encode as 16-bit signed little-endian PCM (LINEAR16).
    #    Replace `output_audio.wav` with the path to your actual audio file.

    # --- Configuration for the example ---
    # Replace with the actual path to your Chinese audio file
    audio_file_path = "path/to/your/chinese_audio.wav" 
    
    # Ensure this matches the sample rate of your audio file (e.g., 16000, 44100)
    # If using ffmpeg command above, it will be 16000.
    test_sample_rate = 16000 
    test_language_code = "zh-CN" # Mandarin Chinese

    if not os.path.exists(audio_file_path):
        logger.error(f"Audio file not found at: {audio_file_path}")
        logger.error("Please update 'audio_file_path' in the example usage to point to a real Chinese audio file.")
        logger.error("Refer to the 'IMPORTANT SETUP FOR LOCAL TESTING' section above.")
        exit(1)

    try:
        stt_service = STTService()

        with open(audio_file_path, "rb") as f:
            test_audio_content = f.read()

        transcription_result = stt_service.transcribe_audio(
            audio_content=test_audio_content,
            sample_rate_hertz=test_sample_rate,
            language_code=test_language_code
        )

        print("\n--- Transcription Result ---")
        print(f"Full Transcript: {transcription_result['full_transcript']}")
        print("Word Timestamps:")
        for word_data in transcription_result['word_timestamps']:
            print(f"  - Word: '{word_data['word']}', Start: {word_data['start_time']:.3f}s, End: {word_data['end_time']:.3f}s")

    except Exception as e:
        print(f"\nAn error occurred during STT process: {e}")
        print("Please ensure Google Cloud credentials are set up correctly and a valid audio file is provided.")