import os
from pathlib import Path

# ─────────────────────────────────────────────────────────────
# Load .env manually
# ─────────────────────────────────────────────────────────────
def load_dotenv():
    possible_paths = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent / ".env",
        Path(__file__).resolve().parent.parent / ".env"
    ]

    for env_file in possible_paths:
        if env_file.exists():
            try:
                with open(env_file, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()

                        if not line or line.startswith("#"):
                            continue

                        if "=" in line:
                            key, value = line.split("=", 1)
                            os.environ[key.strip()] = value.strip().strip('"').strip("'")

                print(f"Loaded .env from: {env_file}")
                break

            except Exception as e:
                print(f"Error loading {env_file}: {e}")

load_dotenv()

# ─────────────────────────────────────────────────────────────
# Groq Configuration
# ─────────────────────────────────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY not found. Create a .env file with:\n"
        "GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx"
    )

LLM_MODEL = "llama-3.1-8b-instant"  # Changed from 70b to 8b for higher free tier token limit

# ─────────────────────────────────────────────────────────────
# OCR Configuration
# ─────────────────────────────────────────────────────────────
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
OCR_DPI_SCALE = 2

# ─────────────────────────────────────────────────────────────
# Agent Loop
# ─────────────────────────────────────────────────────────────
MAX_ITERATIONS = 15

# ─────────────────────────────────────────────────────────────
# Paths
# ─────────────────────────────────────────────────────────────
PATIENTS_DIR = "patients"
OUTPUT_DIR = "output"