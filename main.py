"""X 自動投稿システム - CLIエントリーポイント"""

import sys
import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


@click.group()
def cli():
    """X (Twitter) 自動投稿システム\n\nClaude AIを使ってコンテンツを生成し、Xに自動投稿します。"""
    pass


@cli.command()
@click.option("--topic", "-t", required=True, help="投稿するトピック")
@click.option(
    "--tone",
    default="informative",
    type=click.Choice(["informative", "casual", "professional", "humorous"]),
    help="投稿のトーン (デフォルト: informative)",
)
@click.option("--language", "-l", default="ja", type=click.Choice(["ja", "en"]), help="言語 (デフォルト: ja)")
@click.option("--dry-run", is_flag=True, help="投稿せずに生成内容のみ確認")
def post(topic: str, tone: str, language: str, dry_run: bool):
    """指定したトピックでツイートを1件投稿する"""
    if dry_run:
        import os
        os.environ["DRY_RUN"] = "true"

    # 設定再読み込みのため import を遅延
    from content_generator import ContentGenerator
    from x_poster import XPoster
    from config import Config

    console.print(Panel(f"[bold]トピック:[/bold] {topic}\n[bold]トーン:[/bold] {tone}\n[bold]言語:[/bold] {language}", title="投稿設定"))

    try:
        generator = ContentGenerator()
        poster = XPoster()

        with console.status("コンテンツを生成中..."):
            text = generator.generate_tweet(topic=topic, tone=tone, language=language)

        console.print(Panel(text, title="生成されたツイート", border_style="green"))

        if not click.confirm("このツイートを投稿しますか？", default=True):
            console.print("[yellow]投稿をキャンセルしました[/yellow]")
            return

        with console.status("投稿中..."):
            result = poster.post(text)

        if result.success:
            prefix = "(DRY RUN) " if Config.DRY_RUN else ""
            console.print(f"[bold green]✓ {prefix}投稿成功![/bold green]")
            if result.tweet_url and not Config.DRY_RUN:
                console.print(f"URL: {result.tweet_url}")
        else:
            console.print(f"[bold red]✗ 投稿失敗: {result.error}[/bold red]")
            sys.exit(1)

    except ValueError as e:
        console.print(f"[bold red]設定エラー: {e}[/bold red]")
        console.print("'.env.example' を参考に '.env' ファイルを作成してください")
        sys.exit(1)
    except Exception as e:
        console.print(f"[bold red]エラー: {e}[/bold red]")
        sys.exit(1)


@cli.command()
@click.option("--topic", "-t", required=True, help="スレッドのトピック")
@click.option("--count", "-n", default=3, type=click.IntRange(2, 5), help="ツイート数 (2〜5, デフォルト: 3)")
@click.option("--language", "-l", default="ja", type=click.Choice(["ja", "en"]), help="言語 (デフォルト: ja)")
@click.option("--dry-run", is_flag=True, help="投稿せずに生成内容のみ確認")
def thread(topic: str, count: int, language: str, dry_run: bool):
    """指定したトピックでスレッドを投稿する"""
    if dry_run:
        import os
        os.environ["DRY_RUN"] = "true"

    from content_generator import ContentGenerator
    from x_poster import XPoster
    from config import Config

    console.print(Panel(f"[bold]トピック:[/bold] {topic}\n[bold]ツイート数:[/bold] {count}", title="スレッド設定"))

    try:
        generator = ContentGenerator()
        poster = XPoster()

        with console.status("スレッドを生成中..."):
            tweets = generator.generate_thread(topic=topic, num_tweets=count, language=language)

        console.print(f"\n[bold]生成されたスレッド ({len(tweets)}件):[/bold]")
        for i, tweet in enumerate(tweets, 1):
            console.print(Panel(tweet, title=f"ツイート {i}/{len(tweets)}", border_style="green"))

        if not click.confirm("\nこのスレッドを投稿しますか？", default=True):
            console.print("[yellow]投稿をキャンセルしました[/yellow]")
            return

        with console.status("スレッドを投稿中..."):
            results = poster.post_thread(tweets)

        success_count = sum(1 for r in results if r.success)
        prefix = "(DRY RUN) " if Config.DRY_RUN else ""
        console.print(f"\n[bold green]✓ {prefix}{success_count}/{len(results)} 件投稿成功![/bold green]")

        for i, result in enumerate(results, 1):
            if result.success:
                url = result.tweet_url if not Config.DRY_RUN else "N/A"
                console.print(f"  [{i}] ✓ {url}")
            else:
                console.print(f"  [{i}] ✗ {result.error}")

    except ValueError as e:
        console.print(f"[bold red]設定エラー: {e}[/bold red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[bold red]エラー: {e}[/bold red]")
        sys.exit(1)


@cli.command()
@click.option("--topics", "-t", multiple=True, required=True, help="投稿するトピック (複数指定可)")
@click.option(
    "--tone",
    default="informative",
    type=click.Choice(["informative", "casual", "professional", "humorous"]),
    help="投稿のトーン",
)
@click.option("--language", "-l", default="ja", type=click.Choice(["ja", "en"]), help="言語")
@click.option("--interval", "-i", default=None, type=int, help="投稿間隔（分）。省略時は設定ファイルの値")
@click.option("--dry-run", is_flag=True, help="実際に投稿せずログのみ出力")
def schedule(topics: tuple, tone: str, language: str, interval: int | None, dry_run: bool):
    """指定したトピックを順番に自動投稿し続ける"""
    if dry_run:
        import os
        os.environ["DRY_RUN"] = "true"

    from scheduler import AutoPostScheduler

    table = Table(title="自動投稿設定")
    table.add_column("項目", style="cyan")
    table.add_column("値")
    table.add_row("トピック数", str(len(topics)))
    table.add_row("トーン", tone)
    table.add_row("言語", language)
    table.add_row("投稿間隔", f"{interval or '設定ファイルの値'}分")
    table.add_row("DRY RUN", "有効" if dry_run else "無効")
    console.print(table)

    try:
        scheduler = AutoPostScheduler(
            topics=list(topics),
            tone=tone,
            language=language,
        )
        scheduler.start(interval_minutes=interval)
    except ValueError as e:
        console.print(f"[bold red]設定エラー: {e}[/bold red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[bold red]エラー: {e}[/bold red]")
        sys.exit(1)


@cli.command()
def verify():
    """API認証情報と接続を確認する"""
    console.print("[bold]API接続確認中...[/bold]\n")

    # X API確認
    try:
        from x_poster import XPoster
        poster = XPoster()
        me = poster.get_me()
        console.print(f"[green]✓ X API: 接続成功[/green] (@{me.username})")
    except Exception as e:
        console.print(f"[red]✗ X API: 接続失敗 - {e}[/red]")

    # Anthropic API確認
    try:
        from content_generator import ContentGenerator
        gen = ContentGenerator()
        # 軽量なテスト生成
        result = gen.generate_tweet("テスト", tone="casual")
        console.print(f"[green]✓ Anthropic API: 接続成功[/green]")
        console.print(f"  テスト生成結果: {result[:50]}...")
    except Exception as e:
        console.print(f"[red]✗ Anthropic API: 接続失敗 - {e}[/red]")


if __name__ == "__main__":
    cli()
