"""自動投稿スケジューラー"""

import time
import signal
import schedule
from datetime import datetime
from rich.console import Console
from content_generator import ContentGenerator
from x_poster import XPoster
from config import Config

console = Console()


class AutoPostScheduler:
    def __init__(self, topics: list[str], tone: str = "informative", language: str = "ja"):
        """
        Args:
            topics: 投稿するトピックのリスト（ランダムにローテーション）
            tone: 投稿のトーン
            language: 言語
        """
        self._topics = topics
        self._tone = tone
        self._language = language
        self._topic_index = 0
        self._generator = ContentGenerator()
        self._poster = XPoster()
        self._running = False
        self._post_count = 0

        # Ctrl+C でのグレースフルシャットダウン
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame) -> None:
        console.print("\n[yellow]シャットダウン中...[/yellow]")
        self._running = False

    def _next_topic(self) -> str:
        topic = self._topics[self._topic_index % len(self._topics)]
        self._topic_index += 1
        return topic

    def _post_job(self) -> None:
        topic = self._next_topic()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        console.print(f"\n[cyan][{now}] 投稿を生成中...[/cyan]")
        console.print(f"トピック: [bold]{topic}[/bold]")

        try:
            text = self._generator.generate_tweet(
                topic=topic,
                tone=self._tone,
                language=self._language,
            )
            console.print(f"生成されたツイート:\n[green]{text}[/green]")

            result = self._poster.post(text)

            if result.success:
                self._post_count += 1
                status = "(DRY RUN) " if Config.DRY_RUN else ""
                console.print(
                    f"[bold green]✓ {status}投稿成功![/bold green] "
                    f"ID: {result.tweet_id} | 合計投稿数: {self._post_count}"
                )
                if result.tweet_url and not Config.DRY_RUN:
                    console.print(f"URL: {result.tweet_url}")
            else:
                console.print(f"[bold red]✗ 投稿失敗: {result.error}[/bold red]")

        except Exception as e:
            console.print(f"[bold red]エラーが発生しました: {e}[/bold red]")

    def start(self, interval_minutes: int | None = None) -> None:
        """スケジューラーを開始する

        Args:
            interval_minutes: 投稿間隔（分）。省略時は設定ファイルの値を使用
        """
        interval = interval_minutes or Config.POST_INTERVAL_MINUTES
        self._running = True

        console.print(f"[bold]X 自動投稿スケジューラーを開始します[/bold]")
        console.print(f"投稿間隔: {interval}分")
        console.print(f"トピック数: {len(self._topics)}")
        console.print(f"DRY RUN: {'有効' if Config.DRY_RUN else '無効'}")
        console.print("停止するには Ctrl+C を押してください\n")

        # 起動直後に1回実行
        self._post_job()

        # 以降は指定間隔で実行
        schedule.every(interval).minutes.do(self._post_job)

        while self._running:
            schedule.run_pending()
            time.sleep(10)

        console.print(f"[bold]スケジューラーを停止しました。合計投稿数: {self._post_count}[/bold]")

    def run_once(self, topic: str | None = None) -> None:
        """即座に1回だけ投稿する"""
        if topic:
            self._topics.insert(0, topic)
            self._topic_index = 0
        self._post_job()
