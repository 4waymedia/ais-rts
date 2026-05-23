"""Application configuration loaded from environment."""

import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./app.db")
API_KEY = os.environ.get("API_KEY", "")
DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
MAX_USERS_PER_PAGE = int(os.environ.get("MAX_USERS_PER_PAGE", "50"))