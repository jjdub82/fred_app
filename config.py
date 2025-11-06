# config.py
import os
from dotenv import load_dotenv

load_dotenv()  # loads .env if present

FRED_API_KEY = os.getenv("FRED_API_KEY", "e935a1e42e22ab72d87c190f6ec0a0ed")  # fallback to your key
FRED_BASE = "https://api.stlouisfed.org/fred"
