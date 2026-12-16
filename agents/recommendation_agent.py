"""Stock recommendation agent for generating investment analysis."""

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


class RecommendationAgent(BaseAgent):
    """Agent responsible for generating stock recommendation analysis."""

    def __init__(self):
        super().__init__(
            name="Stock Recommendation Agent",
            description=(
                "Generates investment analysis based on stock data, analysis, "
                "news, and sentiment"
            ),
        )

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate recommendations based on all previous agent outputs."""
        total_start = time.perf_counter()
        stock_symbol = input_data.get("stock_symbol", "").strip().upper()
        stock_data = input_data.get("stock_data", {})
        analysis = input_data.get("analysis", {})
        sentiment = input_data.get("sentiment", {})
        news_articles = input_data.get("news_articles", [])

        logger.info("START: Recommendation generation for %s", stock_symbol)

        fallback_recommendations = {
            "primary_recommendation": {
                "action": "HOLD",
                "confidence": 0.0,
                "target_price": None,
                "time_horizon": "medium_term",
                "reasoning": (
                    "There is insufficient verified information to generate "
                    "a reliable recommendation."
                ),
                "risk_level": "medium",
            },
            "alternative_scenarios": [],
            "key_factors": [],
            "entry_strategy": {
                "recommended_entry_price": stock_data.get("price"),
                "entry_timing": "wait",
                "position_sizing": "small",
                "stop_loss": None,
            },
            "exit_strategy": {
                "take_profit_targets": [],
                "exit_conditions": [],
            },
            "portfolio_considerations": {
                "sector_allocation": "N/A",
                "diversification": "N/A",
                "correlation": "N/A",
            },
        }

        try:
            context = f"""
Stock Symbol: {stock_symbol}
Current Price: {stock_data.get('price', 'N/A')}

Stock Analysis:
{json.dumps(analysis, indent=2, default=str)}

Market Sentiment:
{json.dumps(sentiment, indent=2, default=str)}

Recent News Count: {len(news_articles)}
"""

            prompt = f"""Based on the information below, provide a balanced investment analysis for {stock_symbol}:

{context}

Please provide detailed results in JSON format:
{{
    "primary_recommendation": {{
        "action": "STRONG_BUY/BUY/HOLD/SELL/STRONG_SELL",
        "confidence": "number from 0 to 1",
        "target_price": "number or null",
        "time_horizon": "short_term/medium_term/long_term",
        "reasoning": "Detailed reasoning for the recommendation",
        "risk_level": "low/medium/high"
    }},
    "alternative_scenarios": [
        {{
            "scenario": "Scenario description",
            "action": "BUY/HOLD/SELL",
            "probability": "number from 0 to 1",
            "target_price": "number or null",
            "reasoning": "Why this scenario might occur"
        }}
    ],
    "key_factors": ["Factor 1", "Factor 2", "Factor 3"],
    "entry_strategy": {{
        "recommended_entry_price": "number or null",
        "entry_timing": "immediate/wait_for_pullback/wait_for_breakout/wait",
        "position_sizing": "small/medium/large",
        "stop_loss": "number or null"
    }},
    "exit_strategy": {{
        "take_profit_targets": [
            {{"price": "number", "percentage": "number"}},
            {{"price": "number", "percentage": "number"}}
        ],
        "exit_conditions": ["Condition 1", "Condition 2"]
    }},
    "portfolio_considerations": {{
        "sector_allocation": "Consider current sector exposure",
        "diversification": "Diversification impact",
        "correlation": "Correlation with existing holdings"
    }}
}}

Do not invent current prices or financial facts. If data is incomplete or unreliable,
state that limitation and prefer HOLD over an unsupported strong recommendation.
Return only valid JSON."""

            llm_start = time.perf_counter()
            logger.info("START: Gemini recommendation generation for %s", stock_symbol)
            response = await self.llm.ainvoke(prompt)
            response_text = response.content
            logger.info(
                "END: Gemini recommendation generation for %s (%.2f seconds)",
                stock_symbol,
                time.perf_counter() - llm_start,
            )

            try:
                recommendations = _parse_json_response(str(response_text))
                if not isinstance(recommendations, dict):
                    raise ValueError("LLM response was not a JSON object")
            except (json.JSONDecodeError, ValueError) as parse_error:
                logger.warning(
                    "Could not parse recommendation JSON for %s; using fallback: %s",
                    stock_symbol,
                    parse_error,
                )
                recommendations = fallback_recommendations

            logger.info(
                "END: Recommendation generation for %s (total %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            return {
                "status": "success",
                "recommendations": recommendations,
            }

        except Exception as exc:
            logger.exception("Recommendation generation failed for %s", stock_symbol)
            logger.info(
                "END: Recommendation generation for %s (failed after %.2f seconds)",
                stock_symbol,
                time.perf_counter() - total_start,
            )
            error_recommendations = {
                **fallback_recommendations,
                "primary_recommendation": {
                    **fallback_recommendations["primary_recommendation"],
                    "reasoning": f"Recommendation generation failed: {exc}",
                },
            }
            return {
                "status": "error",
                "error": str(exc),
                "recommendations": error_recommendations,
            }
