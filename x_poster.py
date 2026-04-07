"""X (Twitter) API v2 投稿モジュール"""

import tweepy
from dataclasses import dataclass
from datetime import datetime
from config import Config


@dataclass
class PostResult:
    success: bool
    tweet_id: str | None = None
    tweet_url: str | None = None
    text: str = ""
    posted_at: datetime | None = None
    error: str | None = None


class XPoster:
    def __init__(self):
        Config.validate_x_credentials()
        self._client = tweepy.Client(
            bearer_token=Config.X_BEARER_TOKEN,
            consumer_key=Config.X_API_KEY,
            consumer_secret=Config.X_API_SECRET,
            access_token=Config.X_ACCESS_TOKEN,
            access_token_secret=Config.X_ACCESS_TOKEN_SECRET,
        )

    def post(self, text: str) -> PostResult:
        """ツイートを投稿する"""
        text = text[: Config.MAX_TWEET_LENGTH]

        if Config.DRY_RUN:
            return PostResult(
                success=True,
                tweet_id="dry_run",
                tweet_url="https://x.com (dry run)",
                text=text,
                posted_at=datetime.now(),
            )

        try:
            response = self._client.create_tweet(text=text)
            tweet_id = str(response.data["id"])
            return PostResult(
                success=True,
                tweet_id=tweet_id,
                tweet_url=f"https://x.com/i/web/status/{tweet_id}",
                text=text,
                posted_at=datetime.now(),
            )
        except tweepy.TweepyException as e:
            return PostResult(success=False, text=text, error=str(e))

    def post_thread(self, texts: list[str]) -> list[PostResult]:
        """スレッド（連続ツイート）を投稿する"""
        results: list[PostResult] = []
        reply_to_id: str | None = None

        for text in texts:
            text = text[: Config.MAX_TWEET_LENGTH]

            if Config.DRY_RUN:
                result = PostResult(
                    success=True,
                    tweet_id=f"dry_run_{len(results)}",
                    tweet_url="https://x.com (dry run)",
                    text=text,
                    posted_at=datetime.now(),
                )
                results.append(result)
                continue

            try:
                kwargs: dict = {"text": text}
                if reply_to_id:
                    kwargs["in_reply_to_tweet_id"] = reply_to_id

                response = self._client.create_tweet(**kwargs)
                tweet_id = str(response.data["id"])
                result = PostResult(
                    success=True,
                    tweet_id=tweet_id,
                    tweet_url=f"https://x.com/i/web/status/{tweet_id}",
                    text=text,
                    posted_at=datetime.now(),
                )
                reply_to_id = tweet_id
            except tweepy.TweepyException as e:
                result = PostResult(success=False, text=text, error=str(e))

            results.append(result)
            if not result.success:
                break

        return results

    def get_me(self) -> dict:
        """認証中のユーザー情報を取得する"""
        response = self._client.get_me()
        return response.data
