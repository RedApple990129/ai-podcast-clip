import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings:
    # API settings
    API_TITLE = "AI Podcast Clipper API"
    API_VERSION = "0.1.0"
    
    # Base directories
    BASE_DIR = Path(__file__).parent
    UPLOAD_DIR = BASE_DIR / "uploads"
    OUTPUT_DIR = BASE_DIR / "outputs"
    
    # API keys
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    SIEVE_API_KEY = os.getenv("SIEVE_API_KEY")
    
    # AWS S3 settings
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
    AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
    S3_BUCKET = os.getenv("S3_BUCKET")
    S3_UPLOAD_PREFIX = "uploads/"
    S3_OUTPUT_PREFIX = "outputs/"
    
    # Processing settings
    MIN_CLIP_DURATION = 45  # Minimum clip duration in seconds
    PREFERRED_CLIP_DURATION = 60  # Preferred clip duration in seconds
    MAX_CLIPS_PER_EPISODE = 10  # Maximum number of clips to extract per episode
    
    # Video settings
    OUTPUT_WIDTH = 1080  # Width for vertical video (9:16 aspect ratio)
    OUTPUT_HEIGHT = 1920  # Height for vertical video (9:16 aspect ratio)
    
    # Database settings
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./podcast_clipper.db")
    
    # Celery settings (for future implementation)
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")

# Create settings instance
settings = Settings()

# Create necessary directories
settings.UPLOAD_DIR.mkdir(exist_ok=True)
settings.OUTPUT_DIR.mkdir(exist_ok=True)