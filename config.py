import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")
    model_name = os.getenv("MODEL_NAME", "gemini-2.5-flash")
    team_name = os.getenv("TEAM_NAME", "Vera Assistant")
    team_member = os.getenv("TEAM_MEMBER", "Vera Team")
    contact_email = os.getenv("CONTACT_EMAIL", "")
    submitted_at = os.getenv("SUBMITTED_AT", "")


settings = Settings()
