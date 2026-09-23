from dataclasses import dataclass
from pathlib import Path
import os
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
@dataclass(frozen=True)
class Settings:
    api_key: str = os.getenv('OPENAI_API_KEY', '')
    model: str = os.getenv('OPENAI_MODEL', 'gpt-5.6-luna')
    timeout: float = float(os.getenv('OPENAI_TIMEOUT', '35'))
    max_tokens: int = int(os.getenv('OPENAI_MAX_OUTPUT_TOKENS', '3500'))
    writing_tokens: int = int(os.getenv('WRITING_MAX_OUTPUT_TOKENS', '8000'))
    daily_limit: int = int(os.getenv('AI_DAILY_LIMIT', '60'))
    global_limit: int = int(os.getenv('AI_GLOBAL_DAILY_LIMIT', '1000'))
    rpm: int = int(os.getenv('REQUESTS_PER_MINUTE', '30'))
    database: str = os.getenv('DATABASE_PATH', 'data/mufassih.sqlite3')
    secure: bool = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
    allowed_hosts: str = os.getenv('ALLOWED_HOSTS', '*')
settings = Settings()
