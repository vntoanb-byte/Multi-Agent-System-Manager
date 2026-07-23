# core/engines/crewai/config.py
# ============================================================
#  Load API keys theo thứ tự ưu tiên:
#  1. File .env  (ưu tiên nhất)
#  2. Biến môi trường hệ thống
#  3. tab/config.py cũ (fallback cuối)
# ============================================================

import os

# Load .env nếu có python-dotenv
try:
    from dotenv import load_dotenv
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.dirname(os.path.abspath(__file__)))))
    env_path = os.path.join(base_dir, ".env")
    if os.path.exists(env_path):
        load_dotenv(env_path)
    else:
        load_dotenv()
except ImportError:
    pass

# Lấy keys
GEMINI_KEY     = os.getenv("GEMINI_API_KEY", "")
GROQ_KEY       = os.getenv("GROQ_API_KEY", "")
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Fallback: đọc từ tab/config.py cũ
if not GEMINI_KEY:
    try:
        from tab.config import GEMINI_API_KEY
        GEMINI_KEY = GEMINI_API_KEY
        os.environ["GEMINI_API_KEY"] = GEMINI_KEY
    except ImportError:
        pass

# Set vào environment để CrewAI tự tìm
if GEMINI_KEY:     os.environ["GEMINI_API_KEY"]     = GEMINI_KEY
if GROQ_KEY:       os.environ["GROQ_API_KEY"]       = GROQ_KEY
if OPENROUTER_KEY: os.environ["OPENROUTER_API_KEY"] = OPENROUTER_KEY


def get_available() -> list:
    return [p for p, k in {
        "gemini": GEMINI_KEY,
        "groq": GROQ_KEY,
        "openrouter": OPENROUTER_KEY
    }.items() if k]