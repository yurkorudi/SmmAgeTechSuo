from dataclasses import dataclass
import os

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    bot_token: str
    tech_group_id: int
    database_url: str
    flask_secret_key: str


def get_settings() -> Settings:
    bot_token = os.getenv("BOT_TOKEN", "")
    tech_group_id = os.getenv("TECH_GROUP_ID", "")
    database_url = os.getenv("DATABASE_URL", "")
    flask_secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret")

    if not database_url:
        database_url = "mysql+pymysql://root:password@127.0.0.1:3306/smmage_support?charset=utf8mb4"

    return Settings(
        bot_token=bot_token,
        tech_group_id=int(tech_group_id or "0"),
        database_url=database_url,
        flask_secret_key=flask_secret_key,
    )
