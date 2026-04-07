"""設定管理モジュール"""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # X API credentials
    X_API_KEY: str = os.getenv("X_API_KEY", "")
    X_API_SECRET: str = os.getenv("X_API_SECRET", "")
    X_ACCESS_TOKEN: str = os.getenv("X_ACCESS_TOKEN", "")
    X_ACCESS_TOKEN_SECRET: str = os.getenv("X_ACCESS_TOKEN_SECRET", "")
    X_BEARER_TOKEN: str = os.getenv("X_BEARER_TOKEN", "")

    # Anthropic API
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")

    # 投稿設定
    POST_INTERVAL_MINUTES: int = int(os.getenv("POST_INTERVAL_MINUTES", "60"))
    MAX_TWEET_LENGTH: int = int(os.getenv("MAX_TWEET_LENGTH", "280"))
    DRY_RUN: bool = os.getenv("DRY_RUN", "false").lower() == "true"

    @classmethod
    def validate_x_credentials(cls) -> None:
        required = [
            ("X_API_KEY", cls.X_API_KEY),
            ("X_API_SECRET", cls.X_API_SECRET),
            ("X_ACCESS_TOKEN", cls.X_ACCESS_TOKEN),
            ("X_ACCESS_TOKEN_SECRET", cls.X_ACCESS_TOKEN_SECRET),
        ]
        missing = [name for name, val in required if not val]
        if missing:
            raise ValueError(f"X APIの認証情報が不足しています: {', '.join(missing)}")

    @classmethod
    def validate_anthropic_credentials(cls) -> None:
        if not cls.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY が設定されていません")
