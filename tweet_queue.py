"""ツイートキュー管理（JSONファイルベース）"""

import json
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime

QUEUE_FILE = Path("tweet_queue.json")


@dataclass
class QueuedTweet:
    text: str
    topic: str
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


class TweetQueue:
    def __init__(self, path: Path = QUEUE_FILE):
        self._path = path

    def _load(self) -> list[dict]:
        if not self._path.exists():
            return []
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _save(self, items: list[dict]) -> None:
        self._path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add(self, tweets: list[QueuedTweet]) -> None:
        """ツイートをキューに追加する"""
        items = self._load()
        items.extend(asdict(t) for t in tweets)
        self._save(items)

    def pop(self) -> QueuedTweet | None:
        """先頭のツイートを取り出して削除する"""
        items = self._load()
        if not items:
            return None
        tweet = QueuedTweet(**items.pop(0))
        self._save(items)
        return tweet

    def peek(self) -> QueuedTweet | None:
        """先頭のツイートを削除せず確認する"""
        items = self._load()
        return QueuedTweet(**items[0]) if items else None

    def size(self) -> int:
        return len(self._load())

    def all(self) -> list[QueuedTweet]:
        return [QueuedTweet(**item) for item in self._load()]

    def clear(self) -> None:
        self._save([])
