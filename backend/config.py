import os
from dotenv import load_dotenv

load_dotenv(override=True)

def get_env_variable(name: str) -> str:
    value = os.getenv(name)
    if value is None:
        raise ValueError(f"Environment variable '{name}' is not set.")
    return value

SECRET_KEY = get_env_variable("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
PINECONE_API_KEY = get_env_variable("PINECONE_API_KEY")
GEMINI_API_KEY = get_env_variable("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
DATABASE_URL = get_env_variable("DATABASE_URL")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")]

ACCESS_TOKEN_EXPIRE_MINUTES = 120
REFRESH_TOKEN_DAYS = 7
MAX_UPLOAD_SIZE_MB = 50