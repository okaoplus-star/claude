"""Claude APIを使ったコンテンツ生成モジュール"""

import anthropic
from config import Config


class ContentGenerator:
    def __init__(self):
        Config.validate_anthropic_credentials()
        self._client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)

    def generate_tweet(
        self,
        topic: str,
        tone: str = "informative",
        language: str = "ja",
    ) -> str:
        """トピックに基づいてツイートを生成する

        Args:
            topic: ツイートのトピックやテーマ
            tone: トーン (informative/casual/professional/humorous)
            language: 言語 (ja/en)
        """
        tone_map = {
            "informative": "情報提供的で役立つ",
            "casual": "カジュアルで親しみやすい",
            "professional": "プロフェッショナルで信頼感のある",
            "humorous": "ユーモアのある面白い",
        }
        tone_desc = tone_map.get(tone, tone)
        lang_desc = "日本語" if language == "ja" else "English"

        system_prompt = f"""あなたはXのソーシャルメディアの専門家です。
{lang_desc}で{tone_desc}ツイートを作成してください。
ルール：
- {Config.MAX_TWEET_LENGTH}文字以内
- ハッシュタグを1〜3個含める
- 絵文字を適切に使用する
- エンゲージメントを高める表現を使う
- ツイート本文のみを返す（説明文や前置きは不要）"""

        with self._client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=512,
            thinking={"type": "adaptive"},
            system=system_prompt,
            messages=[{"role": "user", "content": f"次のトピックについてツイートを作成してください: {topic}"}],
        ) as stream:
            response = stream.get_final_message()

        text = next(
            (block.text for block in response.content if block.type == "text"), ""
        )
        return text.strip()

    def generate_thread(
        self,
        topic: str,
        num_tweets: int = 3,
        language: str = "ja",
    ) -> list[str]:
        """トピックに基づいてスレッドを生成する

        Args:
            topic: スレッドのトピック
            num_tweets: スレッドのツイート数（2〜5）
            language: 言語 (ja/en)
        """
        num_tweets = max(2, min(5, num_tweets))
        lang_desc = "日本語" if language == "ja" else "English"

        system_prompt = f"""あなたはXのソーシャルメディアの専門家です。
{lang_desc}で{num_tweets}つのツイートからなるスレッドを作成してください。
ルール：
- 各ツイートは{Config.MAX_TWEET_LENGTH}文字以内
- スレッド全体で1つのストーリーを語る
- 最初のツイートで興味を引き、最後にまとめる
- 各ツイートを「---」で区切って返す
- ツイート本文のみを返す（番号や説明は不要）"""

        with self._client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=1024,
            thinking={"type": "adaptive"},
            system=system_prompt,
            messages=[
                {
                    "role": "user",
                    "content": f"次のトピックについて{num_tweets}つのツイートのスレッドを作成してください: {topic}",
                }
            ],
        ) as stream:
            response = stream.get_final_message()

        text = next(
            (block.text for block in response.content if block.type == "text"), ""
        )

        tweets = [t.strip() for t in text.split("---") if t.strip()]
        return tweets[:num_tweets]

    def generate_reply(self, original_tweet: str, context: str = "") -> str:
        """ツイートへの返信を生成する

        Args:
            original_tweet: 返信先のツイート
            context: 追加のコンテキスト
        """
        system_prompt = f"""あなたはXのソーシャルメディアの専門家です。
以下のツイートへの自然な返信を{Config.MAX_TWEET_LENGTH}文字以内で作成してください。
返信文のみを返してください。"""

        user_message = f"元のツイート:\n{original_tweet}"
        if context:
            user_message += f"\n\n追加情報:\n{context}"

        with self._client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=512,
            thinking={"type": "adaptive"},
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        ) as stream:
            response = stream.get_final_message()

        text = next(
            (block.text for block in response.content if block.type == "text"), ""
        )
        return text.strip()
