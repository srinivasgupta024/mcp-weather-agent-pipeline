"""
Weather broker adapter module.
Handles Geocoding and Weather Forecast requests using the Open-Meteo free APIs.
No credentials or keys are required.
"""

import requests
import logging
from datetime import datetime

logger = logging.getLogger("weather-broker")


def decode_wmo_code(code: int) -> str:
    """Map WMO weather code to a human-readable description."""
    wmo_codes = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Drizzle: Light intensity",
        53: "Drizzle: Moderate intensity",
        55: "Drizzle: Dense intensity",
        56: "Freezing Drizzle: Light intensity",
        57: "Freezing Drizzle: Dense intensity",
        61: "Rain: Slight intensity",
        63: "Rain: Moderate intensity",
        65: "Rain: Heavy intensity",
        66: "Freezing Rain: Light intensity",
        67: "Freezing Rain: Heavy intensity",
        71: "Snow fall: Slight intensity",
        73: "Snow fall: Moderate intensity",
        75: "Snow fall: Heavy intensity",
        77: "Snow grains",
        80: "Rain showers: Slight",
        81: "Rain showers: Moderate",
        82: "Rain showers: Violent",
        85: "Snow showers: Slight",
        86: "Snow showers: Heavy",
        95: "Thunderstorm: Slight or moderate",
        96: "Thunderstorm with slight hail",
        99: "Thunderstorm with heavy hail"
    }
    return wmo_codes.get(code, "Unknown weather conditions")


def geocode_location(location: str) -> dict:
    """
    Resolve a city/location name into latitude, longitude, and timezone using Open-Meteo's Geocoding API.
    
    Args:
        location: City/place name (e.g. "Chicago", "Austin, TX").
        
    Returns:
        dict with latitude, longitude, resolved_name, and timezone.
        
    Raises:
        ValueError if location cannot be resolved.
    """
    location = location.strip()
    if not location:
        raise ValueError("Location name cannot be empty")
        
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {
        "name": location,
        "count": 1,
        "language": "en",
        "format": "json"
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        results = data.get("results")
        if not results:
            raise ValueError(f"Could not resolve location '{location}'")
            
        result = results[0]
        name = result.get("name", "")
        admin1 = result.get("admin1", "")
        country = result.get("country", "")
        
        # Build a nice resolved name string
        parts = [p for p in [name, admin1, country] if p]
        resolved_name = ", ".join(parts)
        
        return {
            "latitude": result["latitude"],
            "longitude": result["longitude"],
            "resolved_name": resolved_name,
            "timezone": result.get("timezone", "UTC")
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"Geocoding network error: {e}")
        raise ValueError(f"Network error resolving location '{location}': {str(e)}")


def get_current_weather(location: str) -> dict:
    """
    Get current weather conditions for a given location.
    
    Args:
        location: City/place name (e.g. "Chicago").
        
    Returns:
        dict containing current weather metrics.
    """
    geo = geocode_location(location)
    
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": geo["latitude"],
        "longitude": geo["longitude"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
        "timezone": geo["timezone"]
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        current = data.get("current")
        if not current:
            raise ValueError(f"Failed to fetch current weather data for '{geo['resolved_name']}'")
            
        return {
            "status": "success",
            "location": location,
            "resolved_name": geo["resolved_name"],
            "latitude": geo["latitude"],
            "longitude": geo["longitude"],
            "timezone": geo["timezone"],
            "temperature": current["temperature_2m"],
            "relative_humidity": current["relative_humidity_2m"],
            "apparent_temperature": current["apparent_temperature"],
            "precipitation": current["precipitation"],
            "weather_code": current["weather_code"],
            "weather_condition": decode_wmo_code(current["weather_code"]),
            "wind_speed": current["wind_speed_10m"],
            "as_of": current["time"]
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"Weather API request failed: {e}")
        raise ValueError(f"Weather API error: {str(e)}")


def get_forecast(location: str, days: int = 3) -> dict:
    """
    Get daily weather forecast for a given location.
    
    Args:
        location: City/place name (e.g. "Chicago").
        days: Number of forecast days (1 to 7).
        
    Returns:
        dict containing the daily forecast data.
    """
    if days < 1 or days > 7:
        days = min(max(1, days), 7)
        
    geo = geocode_location(location)
    
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": geo["latitude"],
        "longitude": geo["longitude"],
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,weather_code",
        "timezone": geo["timezone"],
        "forecast_days": days
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        daily = data.get("daily")
        if not daily:
            raise ValueError(f"Failed to fetch forecast weather data for '{geo['resolved_name']}'")
            
        forecast_list = []
        for i in range(len(daily["time"])):
            forecast_list.append({
                "date": daily["time"][i],
                "temp_max": daily["temperature_2m_max"][i],
                "temp_min": daily["temperature_2m_min"][i],
                "precipitation_sum": daily["precipitation_sum"][i],
                "precipitation_probability": daily["precipitation_probability_max"][i],
                "weather_code": daily["weather_code"][i],
                "weather_condition": decode_wmo_code(daily["weather_code"][i])
            })
            
        return {
            "status": "success",
            "location": location,
            "resolved_name": geo["resolved_name"],
            "latitude": geo["latitude"],
            "longitude": geo["longitude"],
            "timezone": geo["timezone"],
            "days": days,
            "forecast": forecast_list
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"Weather Forecast API request failed: {e}")
        raise ValueError(f"Weather API error: {str(e)}")


def get_travel_recommendation(location: str, date_str: str) -> dict:
    """
    Generate derived reasoning and clothing/travel advice for a specific date.

    Decision thresholds:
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
        location: City/place name (e.g. "Chicago").
        date_str: Target date string in YYYY-MM-DD format.

    Returns:
        dict containing recommendations and reasoning.
    """
    # Parse target date
    try:
        target_date = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"Invalid date format '{date_str}'. Please use YYYY-MM-DD.")
        
    # Get 7 days forecast to find the date
    forecast_data = get_forecast(location, days=7)
    
    target_day = None
    for day in forecast_data["forecast"]:
        day_date = datetime.strptime(day["date"], "%Y-%m-%d").date()
        if day_date == target_date:
            target_day = day
            break
            
    if not target_day:
        raise ValueError(f"Date '{date_str}' is out of the 7-day forecast range for '{forecast_data['resolved_name']}'.")
        
    # Recommendation logic
    precip_prob = target_day["precipitation_probability"] or 0
    precip_sum = target_day["precipitation_sum"] or 0.0
    temp_max = target_day["temp_max"]
    temp_min = target_day["temp_min"]
    
    umbrella_needed = precip_prob > 40 or precip_sum > 1.0
    
    # Clothing recommendations
    clothing = []
    if temp_min < 5:
        clothing.append("heavy winter coat, gloves, and a beanie")
    elif temp_min < 15:
        clothing.append("a warm jacket or sweater")
    else:
        clothing.append("light layers")
        
    if temp_max > 30:
        clothing.append("shorts, breathable short-sleeved shirts, sunglasses, and sunblock")
    elif temp_max > 22:
        clothing.append("a comfortable t-shirt or light shirt")
        
    if umbrella_needed:
        clothing.append("waterproof shoes or rain jacket")
        
    clothing_str = ", accompanied by ".join(clothing) if len(clothing) > 1 else clothing[0]
    
    # Build reasoning text
    reasoning = (
        f"On {date_str} in {forecast_data['resolved_name']}, the temperature is expected to range from "
        f"a low of {temp_min}°C to a high of {temp_max}°C. The general weather condition is expected to be '{target_day['weather_condition']}'. "
    )
    
    if umbrella_needed:
        reasoning += f"There is a high chance of precipitation ({precip_prob}%, totaling {precip_sum}mm), so bringing an umbrella or rain gear is strongly recommended."
    else:
        reasoning += f"Precipitation probability is low ({precip_prob}%), so an umbrella is likely not needed."
        
    return {
        "status": "success",
        "location": location,
        "resolved_name": forecast_data["resolved_name"],
        "date": date_str,
        "temp_max": temp_max,
        "temp_min": temp_min,
        "precipitation_probability": precip_prob,
        "precipitation_sum": precip_sum,
        "weather_condition": target_day["weather_condition"],
        "umbrella_needed": umbrella_needed,
        "clothing_recommendation": f"We recommend wearing {clothing_str}.",
        "reasoning": reasoning
    }
