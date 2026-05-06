"""Claude APIを使ったコンテンツ一括生成モジュール

トークン節約戦略:
- claude-haiku-4-5 使用 (Opusの1/5のコスト)
- 1回のAPI呼び出しで複数ツイートを生成 (バッチ生成)
- thinking/streamingなし
- システムプロンプトキャッシュで繰り返しコスト削減
"""

import json
import anthropic
from tweet_queue import QueuedTweet
from config import Config

# システムプロンプトはキャッシュして繰り返し呼び出しのコストを削減
_SYSTEM_PROMPT = """あなたはXのソーシャルメディア専門家です。
指定されたトピックについて、エンゲージメントの高いツイートを複数作成します。

ルール：
- 各ツイートは280文字以内（日本語の場合は約140文字目安）
- ハッシュタグを1〜3個含める
- 絵文字を適切に使用する
- 多様な切り口で作成する（情報提供・質問・意見・ユーモアなど）
- JSONのみ返す。説明文や前置き不要。"""


class ContentGenerator:
    def __init__(self):
        Config.validate_anthropic_credentials()
        self._client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)

    def generate_batch(
        self,
        topics: list[str],
        count_per_topic: int = 5,
        language: str = "ja",
    ) -> list[QueuedTweet]:
        """複数トピックのツイートを1回のAPI呼び出しで一括生成する

        Args:
            topics: トピックのリスト
            count_per_topic: トピックごとのツイート数
            language: 言語 (ja/en)
        """
        lang_desc = "日本語" if language == "ja" else "English"
        total = len(topics) * count_per_topic

        prompt = (
            f"{lang_desc}で以下のトピックそれぞれについて{count_per_topic}件ずつ、"
            f"合計{total}件のツイートを作成してください。\n\n"
            f"トピック: {', '.join(topics)}\n\n"
            f"以下のJSON形式で返してください:\n"
            f'[{{"topic": "トピック名", "text": "ツイート本文"}}]'
        )

        response = self._client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": _SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},  # システムプロンプトをキャッシュ
                }
            ],
            messages=[{"role": "user", "content": prompt}],
        )

        raw = next(
            (block.text for block in response.content if block.type == "text"), "[]"
        )

        # JSONブロックの抽出
        if "```" in raw:
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        items = json.loads(raw.strip())
        return [
            QueuedTweet(text=item["text"].strip(), topic=item.get("topic", ""))
            for item in items
            if item.get("text", "").strip()
        ]
