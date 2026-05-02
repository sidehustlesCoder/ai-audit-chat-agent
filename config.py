"""
Configuration module for AI Chat Agent.
Loads environment variables and provides settings.
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application settings loaded from environment variables."""

    # AWS
    AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")

    # Athena
    ATHENA_DATABASE: str = os.getenv("ATHENA_DATABASE", "default")
    ATHENA_S3_OUTPUT: str = os.getenv("ATHENA_S3_OUTPUT", "")
    ATHENA_WORKGROUP: str = os.getenv("ATHENA_WORKGROUP", "primary")

    # Google Gemini (free tier)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")


settings = Settings()
