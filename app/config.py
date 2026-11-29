import os


class Config:
    TRACCAR_URL = os.getenv("TRACCAR_URL", "http://traccar:8082").rstrip("/")
    TRACCAR_EMAIL = os.getenv("TRACCAR_EMAIL", "")
    TRACCAR_PASSWORD = os.getenv("TRACCAR_PASSWORD", "")
    TRACCAR_PUBLIC_URL = os.getenv("TRACCAR_PUBLIC_URL", "").rstrip("/")
    SHARE_MANAGER_PASSWORD = os.getenv("SHARE_MANAGER_PASSWORD", "")
    DATABASE_PATH = os.getenv("DATABASE_PATH", "/data/shares.sqlite3")
    DEFAULT_HOURS = float(os.getenv("DEFAULT_HOURS", "1"))
    MAX_HOURS = float(os.getenv("MAX_HOURS", "168"))
