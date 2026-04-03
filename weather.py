import argparse
import os
import sys
from dataclasses import dataclass

import requests
from dotenv import load_dotenv
from loguru import logger
from pydantic import BaseModel, ValidationError

load_dotenv()

logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
    colorize=True,
)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class _MainData(BaseModel):
    temp: float


class _WeatherItem(BaseModel):
    description: str


class OWMResponse(BaseModel):
    name: str
    main: _MainData
    weather: list[_WeatherItem]


@dataclass
class WeatherData:
    city: str
    temp: float
    description: str


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class WeatherClient:
    _BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

    def __init__(self) -> None:
        self._api_key = os.getenv("OPENWEATHER_API_KEY")
        if not self._api_key:
            raise ValueError("API key not found. Check your .env file")

    def fetch(self, city: str) -> WeatherData:
        try:
            response = requests.get(
                self._BASE_URL,
                params={
                    "q": city,
                    "appid": self._api_key,
                    "units": "metric",
                },
                timeout=10,
            )
        except requests.exceptions.ConnectionError:
            raise ConnectionError("Could not connect to weather service")
        except requests.exceptions.Timeout:
            raise TimeoutError("Weather service did not respond in time")

        if response.status_code == 401:
            raise ValueError("Invalid API key. Check your .env file")
        if response.status_code == 404:
            raise ValueError(f'City "{city}" not found')
        if not response.ok:
            raise ValueError(f"API error: {response.status_code}")

        try:
            data = OWMResponse.model_validate(response.json())
        except ValidationError:
            raise ValueError("Unexpected API response format")

        return WeatherData(
            city=data.name,
            temp=data.main.temp,
            description=data.weather[0].description,
        )


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Get current weather for a city")
    parser.add_argument("city", help="City name (e.g. Moscow)")
    args = parser.parse_args()

    try:
        client = WeatherClient()
        weather = client.fetch(args.city)
        logger.info(f"{weather.city} | {weather.temp:.0f}°C | {weather.description}")
    except (ValueError, ConnectionError, TimeoutError) as e:
        logger.error(str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
