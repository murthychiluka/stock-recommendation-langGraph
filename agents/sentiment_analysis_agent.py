"""Sentiment analysis agent for analyzing market sentiment."""

import json
import time
from typing import Any, Dict

from agents.base_agent import BaseAgent
from utils.logger import logger


def _parse_json_response(response_text: str) -> Any:
    """Parse JSON returned by an LLM, including JSON inside Markdown fences."""
    text = response_text.strip()

    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    if not text.startswith(("{", "[")):
        object_start = text.find("{")
        array_start = text.find("[")
        starts = [index for index in (object_start, array_start) if index >= 0]
        if starts:
            text = text[min(starts):]

    return json.loads(text)


class SentimentAnalysisAgent(BaseAgent):
    """Agent responsible for analyzing market sentiment from news and social media."""

    def __init__(self):
        super().__init__(
            name="Sentiment Analysis Agent",
            description=(
                "Analyzes market sentiment from news articles, social media, "
                "and market indicators"
            ),
        )

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze sentiment for the given stock."""
        total_start = time.perf_counter()
        stock_symbol = input_data.get("stock_symbol", "").strip().upper()
        news_articles = input_data.get("news_articles", [])
        stock_data = input_data.get("stock_data", {})

        logger.info("START: Sentiment analysis for %s", stock_symbol)

        fallback_sentiment = {
            "overall_sentiment": "neutral",
            "sentiment_score": 0.0,
            "news_sentiment": {
                "positive_count": 0,
                "negative_count": 0,
                "neutral_count": len(news_articles),
                "average_sentiment": 0.0,
            },
            "market_sentiment": {
                "investor_sentiment": "neutral",
                "analyst_sentiment": "neutral",
                "retail_sentiment": "neutral",
            },
            "key_sentiment_drivers": [],
            "sentiment_trend": "stable",
            "confidence_level": 0.0,
        }

        try:
            context = f"""
Stock Symbol: {stock_symbol}
Current Price: {stock_data.get('price', 'N/A')}
Price Change: {stock_data.get('change_percent', 'N/A')}%

Recent News Articles:
{json.dumps(news_articles[:10], indent=2, default=str) if news_articles else "No news articles available"}
"""

            prompt = f"""Analyze the overall market sentiment for {stock_symbol} based only on the following information:

{context}

Please provide a comprehensive sentiment analysis in JSON format:
{{
    "overall_sentiment": "very_positive/positive/neutral/negative/very_negative",
    "sentiment_score": "number from -1 to 1",
    "news_sentiment": {{
        "positive_count": "number of positive articles",
        "negative_count": "number of negative articles",
        "neutral_count": "number of neutral articles",
        "average_sentiment": "number from -1 to 1"
    }},
    "market_sentiment": {{
        "investor_sentiment": "bullish/bearish/neutral",
        "analyst_sentiment": "positive/negative/neutral/unknown",
        "retail_sentiment": "positive/negative/neutral/unknown"
    }},
    "key_sentiment_drivers": ["Driver 1", "Driver 2", "Driver 3"],
    "sentiment_trend": "improving/declining/stable/unknown",
    "confidence_level": "number from 0 to 1"
}}

Do not claim to have analyzed social media or analyst opinions unless they are present in the supplied information.
Return only valid JSON."""

            llm_start = time.perf_counter()
            logger.info("START: Gemini sentiment analysis for %s", stock_symbol)
            response = await self.llm.ainvoke(prompt)
            response_text = response.content
            logger.info(
                "END: Gemini sentiment analysis for %s (%.2f seconds)",
                stock_symbol,
                time.perf_counter() - llm_start,
            )

            try:
                sentiment = _parse_json_response(str(response_text))
                if not isinstance(sentiment, dict):
                    raise ValueError("LLM response was not a JSON object")
            except (json.JSONDecodeError, ValueError) as parse_error:
                logger.warning(
                    "Could not parse sentiment JSON for %s; using fallback: %s",
                    stock_symbol,
                    parse_error,
                )
                sentiment = fallback_sentiment

            logger.info(
                "END: Sentiment analysis for %s (total %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {"status": "success", "sentiment": sentiment}

        except Exception as exc:
            logger.exception("Sentiment analysis failed for %s", stock_symbol)
            logger.info(
                "END: Sentiment analysis for %s (failed after %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {
                "status": "error",
                "error": str(exc),
                "sentiment": {
                    "overall_sentiment": "neutral",
                    "sentiment_score": 0.0,
                },
            }
