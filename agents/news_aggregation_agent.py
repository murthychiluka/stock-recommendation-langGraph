"""News aggregation agent for collecting relevant stock market news."""

import asyncio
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


class NewsAggregationAgent(BaseAgent):
    """Agent responsible for aggregating relevant stock market news."""

    def __init__(self):
        super().__init__(
            name="News Aggregation Agent",
            description=(
                "Collects and filters relevant stock market news from various sources"
            ),
        )

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate news for the given stock symbol."""
        total_start = time.perf_counter()
        stock_symbol = input_data.get("stock_symbol", "").strip().upper()

        if not stock_symbol:
            return {
                "status": "error",
                "error": "stock_symbol is required",
                "news_articles": [],
                "total_articles": 0,
            }

        logger.info("START: News aggregation for %s", stock_symbol)

        try:
            search_query = (
                f"{stock_symbol} stock news recent updates market trends financial news"
            )

            if self.tools:
                search_start = time.perf_counter()
                logger.info("START: Serper news search for %s", stock_symbol)
                search_results = await asyncio.to_thread(
                    self.tools[0].run, search_query
                )
                logger.info(
                    "END: Serper news search for %s (%.2f seconds)",
                    stock_symbol,
                    time.perf_counter() - search_start,
                )
            else:
                logger.warning(
                    "No search tool configured; news may be incomplete for %s",
                    stock_symbol,
                )
                search_results = f"No search tool configured for {stock_symbol}"

            prompt = f"""From the following search results about {stock_symbol}, extract and structure the most relevant news articles:

Search Results:
{search_results}

Please return a JSON array of news articles with the following structure:
[
    {{
        "title": "Article title",
        "source": "News source",
        "url": "Article URL if available",
        "published_date": "Publication date",
        "summary": "Brief summary of the article",
        "relevance_score": relevance_score_0_to_1,
        "sentiment": "positive/negative/neutral"
    }}
]

Return up to 10 relevant articles. Do not invent article titles, URLs, sources, or dates.
Return only a valid JSON array."""

            llm_start = time.perf_counter()
            logger.info("START: Gemini news structuring for %s", stock_symbol)
            response = await self.llm.ainvoke(prompt)
            response_text = response.content
            logger.info(
                "END: Gemini news structuring for %s (%.2f seconds)",
                stock_symbol,
                time.perf_counter() - llm_start,
            )

            try:
                news_articles = _parse_json_response(str(response_text))
                if isinstance(news_articles, dict):
                    news_articles = [news_articles]
                if not isinstance(news_articles, list):
                    raise ValueError("LLM response was not a JSON array")
                news_articles = [
                    article for article in news_articles if isinstance(article, dict)
                ]
            except (json.JSONDecodeError, ValueError) as parse_error:
                logger.warning(
                    "Could not parse news JSON for %s; using fallback: %s",
                    stock_symbol,
                    parse_error,
                )
                news_articles = [
                    {
                        "title": f"News about {stock_symbol}",
                        "source": "Unavailable",
                        "url": None,
                        "published_date": None,
                        "summary": "News results could not be structured.",
                        "relevance_score": 0.0,
                        "sentiment": "neutral",
                    }
                ]

            news_articles.sort(
                key=lambda article: article.get("relevance_score", 0) or 0,
                reverse=True,
            )
            news_articles = news_articles[:10]

            logger.info(
                "END: News aggregation for %s; %d articles (total %.2f seconds)",
                stock_symbol,
                len(news_articles),
                time.perf_counter() - total_start,
            )
            return {
                "status": "success",
                "news_articles": news_articles,
                "total_articles": len(news_articles),
            }

        except Exception as exc:
            logger.exception("News aggregation failed for %s", stock_symbol)
            logger.info(
                "END: News aggregation for %s (failed after %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {
                "status": "error",
                "error": str(exc),
                "news_articles": [],
                "total_articles": 0,
            }
