"""
Weather-Prediction Model Context Protocol (MCP) server.

Exposes weather-forecast and recommendation tools over MCP using FastMCP,
so a Databricks Agent Bricks agent can call them:
    - get_current_weather(location)
    - get_forecast(location, days)
    - get_travel_recommendation(location, date)

These tools are backed by the free Open-Meteo API.
"""

import os
import logging
from fastmcp import FastMCP

import weather_broker

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("weather-mcp-server")

# Initialize FastMCP Server
mcp = FastMCP("weather-prediction-service")


@mcp.tool
def get_current_weather(location: str) -> dict:
    """
    Get the current weather conditions for a specific location.

    Args:
        location: City/place name (e.g. "Chicago", "Austin, TX", "London").

    Returns:
        A dict containing status, location details, temperature (Celsius), 
        humidity, apparent temperature, precipitation, weather conditions, wind speed, and timestamp.
    """
    logger.info(f"Received current weather request for location: {location}")
    try:
        result = weather_broker.get_current_weather(location)
        return result
    except Exception as e:
        logger.exception(f"Failed to get current weather for '{location}'")
        return {
            "status": "error",
            "message": f"Failed to retrieve current weather for '{location}': {str(e)}"
        }


@mcp.tool
def get_forecast(location: str, days: int = 3) -> dict:
    """
    Get a multi-day weather forecast (up to 7 days) for a specific location.

    Args:
        location: City/place name (e.g. "Chicago", "Austin, TX", "London").
        days: Number of forecast days (between 1 and 7, default: 3).

    Returns:
        A dict containing forecast status, location details, number of days,
        and a list of daily forecast items (max/min temperature, precipitation sum/probability, conditions).
    """
    logger.info(f"Received weather forecast request for location: {location}, days: {days}")
    try:
        result = weather_broker.get_forecast(location, days)
        return result
    except Exception as e:
        logger.exception(f"Failed to get forecast for '{location}'")
        return {
            "status": "error",
            "message": f"Failed to retrieve weather forecast for '{location}': {str(e)}"
        }


@mcp.tool
def get_travel_recommendation(location: str, date: str) -> dict:
    """
    Get travel and clothing recommendations for a specific date at a location.

    Decision thresholds applied to forecast data:
      Umbrella:
        - umbrella_needed = True  if precip_probability > 40%  OR  precip_sum > 1.0 mm
        - umbrella_needed = False otherwise
      Clothing (based on daily min temperature):
        - temp_min < 5°C   → heavy winter coat, gloves, and a beanie
        - temp_min < 15°C  → a warm jacket or sweater
        - temp_min >= 15°C → light layers
      Additional clothing (based on daily max temperature):
        - temp_max > 30°C  → shorts, breathable short-sleeved shirts, sunglasses, and sunblock
        - temp_max > 22°C  → a comfortable t-shirt or light shirt
      If umbrella_needed:
        - also recommend waterproof shoes or a rain jacket

    Args:
        location: City/place name (e.g. "Chicago", "Austin, TX", "London").
        date: Target date in YYYY-MM-DD format (within the next 7 days).

    Returns:
        A dict containing the location, date, weather details, whether an umbrella is needed,
        clothing recommendations, and detailed reasoning.
    """
    logger.info(f"Received travel recommendation request for location: {location}, date: {date}")
    try:
        result = weather_broker.get_travel_recommendation(location, date)
        return result
    except Exception as e:
        logger.exception(f"Failed to get travel recommendation for '{location}' on {date}")
        return {
            "status": "error",
            "message": f"Failed to retrieve travel recommendation: {str(e)}"
        }


if __name__ == "__main__":
    # Databricks Apps route external HTTP traffic to this port via app.yaml;
    # streamable-http is the transport Databricks' MCP client/gateway expects.
    port = int(os.getenv("DATABRICKS_APP_PORT", os.getenv("PORT", 8000)))
    logger.info(f"Starting weather-prediction MCP server on port {port}")
    mcp.run(transport="http", host="0.0.0.0", port=port)
