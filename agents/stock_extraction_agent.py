"""Stock extraction agent for gathering real-time stock data."""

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

    # Handle responses that include a short sentence before/after the JSON.
    if not text.startswith(("{", "[")):
        object_start = text.find("{")
        array_start = text.find("[")
        starts = [index for index in (object_start, array_start) if index >= 0]
        if starts:
            text = text[min(starts):]

    return json.loads(text)


class StockExtractionAgent(BaseAgent):
    """Agent responsible for extracting real-time stock data from web sources."""

    def __init__(self):
        super().__init__(
            name="Stock Extraction Agent",
            description=(
                "Extracts real-time stock data, prices, and basic information "
                "from web sources"
            ),
        )

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract stock data for the given symbol."""
        total_start = time.perf_counter()
        stock_symbol = input_data.get("stock_symbol", "").strip().upper()

        if not stock_symbol:
            return {
                "status": "error",
                "error": "stock_symbol is required",
                "stock_data": {},
                "raw_search_results": "",
            }

        logger.info("START: Stock extraction for %s", stock_symbol)
        search_results = ""

        try:
            search_query = (
                f"{stock_symbol} stock price current market data financial information"
            )

            # Serper's .run() is synchronous. Run it in a worker thread so it
            # does not block FastAPI's asynchronous event loop.
            if self.tools:
                search_start = time.perf_counter()
                logger.info("START: Serper stock search for %s", stock_symbol)
                search_results = await asyncio.to_thread(
                    self.tools[0].run, search_query
                )
                logger.info(
                    "END: Serper stock search for %s (%.2f seconds)",
                    stock_symbol,
                    time.perf_counter() - search_start,
                )
            else:
                logger.warning(
                    "No search tool configured; stock data may be incomplete for %s",
                    stock_symbol,
                )
                search_results = f"No search tool configured for {stock_symbol}"

            prompt = f"""Extract the following information about {stock_symbol} stock from the search results:

Search Results:
{search_results}

Please extract and return a JSON object with the following structure:
{{
    "symbol": "{stock_symbol}",
    "name": "Company name",
    "price": current_price,
    "change": price_change,
    "change_percent": percentage_change,
    "volume": trading_volume,
    "market_cap": market_capitalization,
    "pe_ratio": price_to_earnings_ratio,
    "dividend_yield": dividend_yield,
    "52_week_high": 52_week_high_price,
    "52_week_low": 52_week_low_price,
    "sector": industry_sector,
    "industry": industry_name
}}

If any information is not available, use null for that field.
Do not guess missing prices or financial figures. Return only valid JSON."""

            llm_start = time.perf_counter()
            logger.info("START: Gemini stock extraction for %s", stock_symbol)
            response = await self.llm.ainvoke(prompt)
            response_text = response.content
            logger.info(
                "END: Gemini stock extraction for %s (%.2f seconds)",
                stock_symbol,
                time.perf_counter() - llm_start,
            )

            try:
                stock_data = _parse_json_response(str(response_text))
                if not isinstance(stock_data, dict):
                    raise ValueError("LLM response was not a JSON object")
                stock_data.setdefault("symbol", stock_symbol)
            except (json.JSONDecodeError, ValueError) as parse_error:
                logger.warning(
                    "Could not parse stock JSON for %s; using fallback: %s",
                    stock_symbol,
                    parse_error,
                )
                stock_data = {
                    "symbol": stock_symbol,
                    "name": None,
                    "price": None,
                    "change": None,
                    "change_percent": None,
                    "volume": None,
                    "market_cap": None,
                    "pe_ratio": None,
                    "dividend_yield": None,
                    "52_week_high": None,
                    "52_week_low": None,
                    "sector": None,
                    "industry": None,
                }

            logger.info(
                "END: Stock extraction for %s (total %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {
                "status": "success",
                "stock_data": stock_data,
                "raw_search_results": search_results,
            }

        except Exception as exc:
            logger.exception("Stock extraction failed for %s", stock_symbol)
            logger.info(
                "END: Stock extraction for %s (failed after %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {
                "status": "error",
                "error": str(exc),
                "stock_data": {
                    "symbol": stock_symbol,
                    "name": None,
                    "price": None,
                },
                "raw_search_results": search_results,
            }
