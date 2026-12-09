import os
from pathlib import Path

from dotenv import load_dotenv

# Poza projektem, żeby OneDrive nie synchronizował klucza i pamięci podręcznej.
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "asystent-kulinarny"
load_dotenv(DATA_DIR / ".env")
