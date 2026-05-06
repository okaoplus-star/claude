"""自動投稿スケジューラー

キューからツイートを読み込んで投稿する。
Claude APIはキューが空になったときのみ呼び出す（トークン節約）。
"""

import time
import signal
import schedule
from datetime import datetime
from rich.console import Console
from tweet_queue import TweetQueue
from x_poster import XPoster
from config import Config

console = Console()


class AutoPostScheduler:
    def __init__(
        self,
        topics: list[str],
        language: str = "ja",
        auto_refill: bool = True,
        refill_count: int = 10,
    ):
        """
        Args:
            topics: キューが空になったとき補充に使うトピック
            language: 言語
            auto_refill: キューが空のとき自動補充するか
            refill_count: 補充時に生成するツイート数（トピック数 × この数）
        """
        self._topics = topics
        self._language = language
        self._auto_refill = auto_refill
        self._refill_count = refill_count
        self._queue = TweetQueue()
        self._poster = XPoster()
        self._running = False
        self._post_count = 0

        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame) -> None:
        console.print("\n[yellow]シャットダウン中...[/yellow]")
        self._running = False

    def _refill_queue(self) -> None:
        """キューが空のときのみClaudeを呼び出して補充する"""
        from content_generator import ContentGenerator

        console.print(
            f"[cyan]キューが空です。ツイートを生成中... "
            f"(トピック×{self._refill_count}件)[/cyan]"
        )
        try:
            generator = ContentGenerator()
            tweets = generator.generate_batch(
                topics=self._topics,
                count_per_topic=self._refill_count,
                language=self._language,
            )
            self._queue.add(tweets)
            console.print(f"[green]{len(tweets)}件をキューに追加しました[/green]")
        except Exception as e:
            console.print(f"[red]生成エラー: {e}[/red]")

    def _post_job(self) -> None:
        if self._queue.size() == 0:
            if self._auto_refill:
                self._refill_queue()
            else:
                console.print("[yellow]キューが空です。`generate-batch`でツイートを追加してください[/yellow]")
                return

        tweet = self._queue.pop()
        if tweet is None:
            return

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        console.print(f"\n[cyan][{now}] 投稿中... (残り: {self._queue.size()}件)[/cyan]")
        console.print(f"トピック: [bold]{tweet.topic}[/bold]")
        console.print(f"[dim]{tweet.text}[/dim]")

        result = self._poster.post(tweet.text)

        if result.success:
            self._post_count += 1
            prefix = "(DRY RUN) " if Config.DRY_RUN else ""
            console.print(f"[bold green]✓ {prefix}投稿成功! (累計: {self._post_count}件)[/bold green]")
            if result.tweet_url and not Config.DRY_RUN:
                console.print(f"  {result.tweet_url}")
        else:
            console.print(f"[bold red]✗ 投稿失敗: {result.error}[/bold red]")

    def start(self, interval_minutes: int | None = None) -> None:
        interval = interval_minutes or Config.POST_INTERVAL_MINUTES
        self._running = True

        console.print(f"[bold]X 自動投稿スケジューラーを開始します[/bold]")
        console.print(f"投稿間隔: {interval}分 | キュー残り: {self._queue.size()}件 | DRY RUN: {'有効' if Config.DRY_RUN else '無効'}")
        console.print("停止するには Ctrl+C を押してください\n")

        self._post_job()
        schedule.every(interval).minutes.do(self._post_job)

        while self._running:
            schedule.run_pending()
            time.sleep(10)

        console.print(f"[bold]停止しました。今回の投稿数: {self._post_count}件[/bold]")
