"""X 自動投稿システム - CLIエントリーポイント"""

import sys
import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


@click.group()
def cli():
    """X (Twitter) 自動投稿システム\n\nClaude AIでコンテンツを一括生成し、キューから自動投稿します。"""
    pass


# ─── キュー管理 ──────────────────────────────────────────────

@cli.command("generate-batch")
@click.option("--topics", "-t", multiple=True, required=True, help="トピック（複数指定可）")
@click.option("--count", "-n", default=5, type=click.IntRange(1, 20), help="トピックごとの件数 (デフォルト: 5)")
@click.option("--language", "-l", default="ja", type=click.Choice(["ja", "en"]), help="言語")
def generate_batch(topics: tuple, count: int, language: str):
    """ツイートを一括生成してキューに追加する（Claude API呼び出しは1回のみ）"""
    from content_generator import ContentGenerator
    from tweet_queue import TweetQueue

    total = len(topics) * count
    console.print(f"[bold]{len(topics)}トピック × {count}件 = 計{total}件を生成します...[/bold]")

    try:
        with console.status("生成中... (Claude API 1回呼び出し)"):
            generator = ContentGenerator()
            tweets = generator.generate_batch(
                topics=list(topics),
                count_per_topic=count,
                language=language,
            )

        queue = TweetQueue()
        queue.add(tweets)

        console.print(f"[green]✓ {len(tweets)}件をキューに追加しました（合計: {queue.size()}件）[/green]\n")

        table = Table(title="追加されたツイート (先頭5件)")
        table.add_column("No", style="dim", width=4)
        table.add_column("トピック", style="cyan", width=15)
        table.add_column("テキスト")
        for i, tw in enumerate(tweets[:5], 1):
            table.add_row(str(i), tw.topic, tw.text[:60] + ("..." if len(tw.text) > 60 else ""))
        console.print(table)

    except ValueError as e:
        console.print(f"[red]設定エラー: {e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]エラー: {e}[/red]")
        sys.exit(1)


@cli.command("show-queue")
def show_queue():
    """キューの内容を表示する"""
    from tweet_queue import TweetQueue

    queue = TweetQueue()
    tweets = queue.all()

    if not tweets:
        console.print("[yellow]キューは空です。`generate-batch` でツイートを追加してください[/yellow]")
        return

    table = Table(title=f"ツイートキュー ({len(tweets)}件)")
    table.add_column("No", style="dim", width=4)
    table.add_column("トピック", style="cyan", width=15)
    table.add_column("テキスト")
    table.add_column("生成日時", style="dim", width=20)
    for i, tw in enumerate(tweets, 1):
        table.add_row(str(i), tw.topic, tw.text[:50] + ("..." if len(tw.text) > 50 else ""), tw.created_at[:16])
    console.print(table)


@cli.command("clear-queue")
def clear_queue():
    """キューをすべて削除する"""
    from tweet_queue import TweetQueue

    if not click.confirm("キューをすべて削除しますか？"):
        return
    TweetQueue().clear()
    console.print("[green]キューを削除しました[/green]")


# ─── 投稿 ────────────────────────────────────────────────────

@cli.command("post")
@click.option("--text", "-m", default=None, help="投稿するテキスト（省略時はキューから取得）")
@click.option("--dry-run", is_flag=True, help="投稿せずに確認のみ")
def post(text: str | None, dry_run: bool):
    """1件投稿する（テキスト指定 or キューから取得）"""
    if dry_run:
        import os; os.environ["DRY_RUN"] = "true"

    from x_poster import XPoster
    from tweet_queue import TweetQueue
    from config import Config

    if text is None:
        queue = TweetQueue()
        tweet = queue.peek()
        if tweet is None:
            console.print("[yellow]キューが空です。--text でテキストを指定するか、generate-batch を実行してください[/yellow]")
            sys.exit(1)
        text = tweet.text
        console.print(f"トピック: [bold]{tweet.topic}[/bold]")

    console.print(Panel(text, title="投稿内容", border_style="green"))

    if not click.confirm("投稿しますか？", default=True):
        console.print("[yellow]キャンセルしました[/yellow]")
        return

    poster = XPoster()
    result = poster.post(text)

    if result.success:
        if text == TweetQueue().peek():  # キューから取得した場合は削除
            TweetQueue().pop()
        prefix = "(DRY RUN) " if Config.DRY_RUN else ""
        console.print(f"[green]✓ {prefix}投稿成功![/green]")
        if result.tweet_url and not Config.DRY_RUN:
            console.print(f"  {result.tweet_url}")
    else:
        console.print(f"[red]✗ 投稿失敗: {result.error}[/red]")
        sys.exit(1)


@cli.command("schedule")
@click.option("--topics", "-t", multiple=True, help="自動補充に使うトピック（キューが空になったとき）")
@click.option("--interval", "-i", default=None, type=int, help="投稿間隔（分）")
@click.option("--no-refill", is_flag=True, help="キューが空になっても自動補充しない")
@click.option("--dry-run", is_flag=True, help="DRY RUN モード")
def schedule_cmd(topics: tuple, interval: int | None, no_refill: bool, dry_run: bool):
    """キューから自動投稿し続ける（キューが空になったら自動補充）"""
    if dry_run:
        import os; os.environ["DRY_RUN"] = "true"

    from scheduler import AutoPostScheduler
    from tweet_queue import TweetQueue
    from config import Config

    queue_size = TweetQueue().size()
    if queue_size == 0 and (no_refill or not topics):
        console.print("[red]キューが空で、補充トピックも指定されていません[/red]")
        console.print("先に `generate-batch -t トピック名` を実行してください")
        sys.exit(1)

    table = Table(title="自動投稿設定")
    table.add_column("項目", style="cyan")
    table.add_column("値")
    table.add_row("キュー残り", f"{queue_size}件")
    table.add_row("投稿間隔", f"{interval or Config.POST_INTERVAL_MINUTES}分")
    table.add_row("自動補充", "無効" if no_refill else f"有効 ({len(topics)}トピック)")
    table.add_row("DRY RUN", "有効" if dry_run else "無効")
    console.print(table)

    scheduler = AutoPostScheduler(
        topics=list(topics),
        auto_refill=not no_refill and bool(topics),
    )
    scheduler.start(interval_minutes=interval)


# ─── 確認 ────────────────────────────────────────────────────

@cli.command("verify")
def verify():
    """API接続を確認する"""
    console.print("[bold]API接続確認中...[/bold]\n")

    try:
        from x_poster import XPoster
        me = XPoster().get_me()
        console.print(f"[green]✓ X API: 接続成功 (@{me.username})[/green]")
    except Exception as e:
        console.print(f"[red]✗ X API: {e}[/red]")

    try:
        from content_generator import ContentGenerator
        ContentGenerator()
        console.print("[green]✓ Anthropic API: 設定OK[/green]")
    except Exception as e:
        console.print(f"[red]✗ Anthropic API: {e}[/red]")


if __name__ == "__main__":
    cli()
