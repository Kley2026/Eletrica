import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "chave-temporaria-apenas-para-desenvolvimento")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///crm_eletrico.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"
    EMPRESA_NOME = os.getenv("EMPRESA_NOME", "PRIMESERV")
    EMPRESA_DOCUMENTO = os.getenv("EMPRESA_DOCUMENTO", "")
    EMPRESA_TELEFONE = os.getenv("EMPRESA_TELEFONE", "")
    EMPRESA_EMAIL = os.getenv("EMPRESA_EMAIL", "")
    EMPRESA_ENDERECO = os.getenv("EMPRESA_ENDERECO", "")
    EMPRESA_SITE = os.getenv("EMPRESA_SITE", "")
