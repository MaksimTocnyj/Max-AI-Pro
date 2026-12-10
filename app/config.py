import os

MODEL_BASE_URL = os.getenv("MODEL_BASE_URL", "http://localhost:11434/v1")
MODEL_API_KEY = os.getenv("MODEL_API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "qwen2.5:0.5b")
MAX_API_KEYS = [x.strip() for x in os.getenv("MAX_API_KEYS", "").split(",") if x.strip()]
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
OWNER_TELEGRAM_ID = os.getenv("OWNER_TELEGRAM_ID", "8348697051").strip()
API_BASE_URL = os.getenv("API_BASE_URL", "http://max-ai-api.railway.internal:8000").rstrip("/")
DATABASE_PATH = os.getenv("DATABASE_PATH", "/data/max_ai.sqlite3")
SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "Ты — Max AI. Отвечай полезно и честно.")
MAX_HISTORY = int(os.getenv("MAX_HISTORY", "20"))
MCP_SERVERS_JSON = os.getenv("MCP_SERVERS_JSON", "[]")
# Optional mapping: {"max-chat":"qwen2.5:7b","max-code":"qwen2.5-coder:7b",...}
MAX_MODELS_JSON = os.getenv("MAX_MODELS_JSON", "{}")
MEDIA_BASE_URL = os.getenv("MEDIA_BASE_URL", "").rstrip("/")
MEDIA_API_KEY = os.getenv("MEDIA_API_KEY", "")

VK_APP_ID = os.getenv('VK_APP_ID', '').strip()
VK_APP_SECRET = os.getenv('VK_APP_SECRET', '').strip()
VK_LAUNCH_TTL_SECONDS = int(os.getenv('VK_LAUNCH_TTL_SECONDS', '900'))

MAX_OUTPUT_TOKENS = int(os.getenv('MAX_OUTPUT_TOKENS', '1024'))

SEARXNG_URL = os.getenv("SEARXNG_URL", "").rstrip("/")
MAX_ADMIN_API_KEYS = [x.strip() for x in os.getenv("MAX_ADMIN_API_KEYS", "").split(",") if x.strip()]

OWNER_VK_PROFILE_URL = os.getenv("OWNER_VK_PROFILE_URL", "https://vk.com/maksimkakhmelev").strip()
TELEGRAM_WEBAPP_URL = os.getenv("TELEGRAM_WEBAPP_URL", "").rstrip("/")
TELEGRAM_WEBAPP_INIT_TTL = int(os.getenv("TELEGRAM_WEBAPP_INIT_TTL", "86400"))
SELF_IMPROVEMENT_INTERVAL_SECONDS = int(os.getenv("SELF_IMPROVEMENT_INTERVAL_SECONDS", "21600"))

AUTH_SECRET = os.getenv("AUTH_SECRET", "").strip()
AUTH_TOKEN_TTL_SECONDS = int(os.getenv("AUTH_TOKEN_TTL_SECONDS", "2592000"))

SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "").strip()
APP_PUBLIC_URL = os.getenv("APP_PUBLIC_URL", "https://max-ai-api-production.up.railway.app").rstrip("/")
MODEL_TIMEOUT = float(os.getenv("MODEL_TIMEOUT", "90"))

MAX_INTEGRATION_API_KEYS = [x.strip() for x in os.getenv("MAX_INTEGRATION_API_KEYS", "").split(",") if x.strip()]

# Dedicated server-to-server credential for the AI Blogger integration.
MAX_AI_BLOGGER_API_KEY = os.getenv("MAX_AI_BLOGGER_API_KEY", "").strip()
