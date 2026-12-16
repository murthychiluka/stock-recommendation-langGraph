"""Stock analysis agent for analyzing stock performance and trends."""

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


class StockAnalysisAgent(BaseAgent):
    """Agent responsible for analyzing stock performance, trends, and metrics."""

    def __init__(self):
        super().__init__(
            name="Stock Analysis Agent",
            description=(
                "Analyzes stock performance, trends, technical indicators, "
                "and financial metrics"
            ),
        )

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze stock data and generate insights."""
        total_start = time.perf_counter()
        stock_symbol = input_data.get("stock_symbol", "").strip().upper()
        stock_data = input_data.get("stock_data", {})
        news_articles = input_data.get("news_articles", [])

        logger.info("START: Stock analysis for %s", stock_symbol)

        try:
            context = f"""
Stock Data:
{json.dumps(stock_data, indent=2, default=str)}

Recent News Summary:
{json.dumps(news_articles[:5], indent=2, default=str) if news_articles else "No recent news available"}
"""

            prompt = f"""Perform a comprehensive analysis of {stock_symbol} stock based on the following data:

{context}

Please provide a detailed analysis in JSON format with the following structure:
{{
    "technical_analysis": {{
        "trend": "bullish/bearish/neutral",
        "support_level": support_price_or_null,
        "resistance_level": resistance_price_or_null,
        "momentum": "strong/weak/neutral",
        "volatility": "high/medium/low"
    }},
    "fundamental_analysis": {{
        "valuation": "overvalued/undervalued/fair",
        "financial_health": "strong/moderate/weak",
        "growth_prospects": "excellent/good/moderate/poor",
        "competitive_position": "strong/moderate/weak"
    }},
    "risk_assessment": {{
        "overall_risk": "low/medium/high",
        "market_risk": "low/medium/high",
        "company_specific_risk": "low/medium/high",
        "risk_factors": ["risk factor 1", "risk factor 2"]
    }},
    "key_insights": ["Insight 1", "Insight 2", "Insight 3"],
    "strengths": ["Strength 1", "Strength 2"],
    "weaknesses": ["Weakness 1", "Weakness 2"],
    "opportunities": ["Opportunity 1", "Opportunity 2"],
    "threats": ["Threat 1", "Threat 2"]
}}

If source data is missing, clearly identify the limitation and do not invent financial figures.
Return only valid JSON."""

            llm_start = time.perf_counter()
            logger.info("START: Gemini stock analysis for %s", stock_symbol)
            response = await self.llm.ainvoke(prompt)
            response_text = response.content
            logger.info(
                "END: Gemini stock analysis for %s (%.2f seconds)",
                stock_symbol,
                time.perf_counter() - llm_start,
            )

            try:
                analysis = _parse_json_response(str(response_text))
                if not isinstance(analysis, dict):
                    raise ValueError("LLM response was not a JSON object")
            except (json.JSONDecodeError, ValueError) as parse_error:
                logger.warning(
                    "Could not parse analysis JSON for %s; using fallback: %s",
                    stock_symbol,
                    parse_error,
                )
                analysis = {
                    "technical_analysis": {
                        "trend": "neutral",
                        "support_level": None,
                        "resistance_level": None,
                        "momentum": "neutral",
                        "volatility": "medium",
                    },
                    "fundamental_analysis": {
                        "valuation": "fair",
                        "financial_health": "moderate",
                        "growth_prospects": "moderate",
                        "competitive_position": "moderate",
                    },
                    "risk_assessment": {
                        "overall_risk": "medium",
                        "market_risk": "medium",
                        "company_specific_risk": "medium",
                        "risk_factors": [],
                    },
                    "key_insights": [],
                    "strengths": [],
                    "weaknesses": [],
                    "opportunities": [],
                    "threats": [],
                }

            logger.info(
                "END: Stock analysis for %s (total %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {"status": "success", "analysis": analysis}

        except Exception as exc:
            logger.exception("Stock analysis failed for %s", stock_symbol)
            logger.info(
                "END: Stock analysis for %s (failed after %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {"status": "error", "error": str(exc), "analysis": {}}
