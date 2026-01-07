#!/usr/bin/env python3

import json
import sys
import asyncio
import aiohttp
from typing import Any, Dict, List
import urllib.parse

class WeatherMCPServer:
    def __init__(self):
        self.tools = [
            {
                "name": "get_current_weather",
                "description": "Get current weather for a city (Open-Meteo)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "city": {
                            "type": "string",
                            "description": "City name"
                        }
                    },
                    "required": ["city"]
                }
            },
            {
                "name": "get_forecast",
                "description": "Get weather forecast for a city (Open-Meteo)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "city": {
                            "type": "string",
                            "description": "City name"
                        },
                        "days": {
                            "type": "number",
                            "description": "Number of forecast days (1-7)",
                            "default": 3
                        }
                    },
                    "required": ["city"]
                }
            },
            {
                "name": "get_yrno_weather",
                "description": "Get current weather for a city (Yr.no)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "city": {
                            "type": "string",
                            "description": "City name"
                        }
                    },
                    "required": ["city"]
                }
            },
            {
                "name": "get_yrno_forecast",
                "description": "Get weather forecast for a city (Yr.no)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "city": {
                            "type": "string",
                            "description": "City name"
                        },
                        "days": {
                            "type": "number",
                            "description": "Number of forecast days (1-7)",
                            "default": 3
                        }
                    },
                    "required": ["city"]
                }
            }
        ]

    async def get_coordinates(self, city: str) -> tuple:
        """Get latitude and longitude for a city using OpenStreetMap Nominatim API"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(city)}&format=json&limit=1"
                async with session.get(url, headers={'User-Agent': 'WeatherMCPClient/1.0'}) as response:
                    data = await response.json()
                    if data:
                        return float(data[0]['lat']), float(data[0]['lon'])
                    else:
                        raise Exception(f"City '{city}' not found")
        except Exception as e:
            raise Exception(f"Failed to get coordinates for {city}: {str(e)}")

    async def get_current_weather(self, city: str) -> Dict[str, Any]:
        """Get current weather using Open-Meteo API"""
        try:
            lat, lon = await self.get_coordinates(city)
            
            async with aiohttp.ClientSession() as session:
                url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code&timezone=auto"
                async with session.get(url) as response:
                    data = await response.json()
                    
                    current = data['current']
                    weather_codes = {
                        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
                        45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Moderate drizzle",
                        55: "Dense drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
                        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 95: "Thunderstorm"
                    }
                    
                    weather_desc = weather_codes.get(current['weather_code'], "Unknown")
                    
                    result = f"""Current Weather for {city}:
🌡️  Temperature: {current['temperature_2m']}°C
💧 Humidity: {current['relative_humidity_2m']}%
💨 Wind Speed: {current['wind_speed_10m']} km/h
🌤️  Condition: {weather_desc}
📅 Time: {current['time']}"""
                    
                    return {"type": "text", "text": result}
                    
        except Exception as e:
            return {"type": "text", "text": f"Error getting weather for {city}: {str(e)}"}

    async def get_yrno_weather(self, city: str) -> Dict[str, Any]:
        """Get current weather using Yr.no API"""
        try:
            lat, lon = await self.get_coordinates(city)
            
            # Create SSL context that doesn't verify certificates for yr.no
            connector = aiohttp.TCPConnector(ssl=False)
            async with aiohttp.ClientSession(connector=connector) as session:
                headers = {
                    'User-Agent': 'WeatherMCPClient/1.0 (https://github.com/weather-mcp-client)'
                }
                url = f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={lat}&lon={lon}"
                async with session.get(url, headers=headers) as response:
                    data = await response.json()
                    
                    # Get current conditions from the first time period
                    current_data = data['properties']['timeseries'][0]
                    instant = current_data['data']['instant']['details']
                    
                    # Get weather symbol if available
                    weather_symbol = "Unknown"
                    if 'next_1_hours' in current_data['data']:
                        symbol_code = current_data['data']['next_1_hours']['summary']['symbol_code']
                        weather_symbol = self.parse_yrno_symbol(symbol_code)
                    elif 'next_6_hours' in current_data['data']:
                        symbol_code = current_data['data']['next_6_hours']['summary']['symbol_code']
                        weather_symbol = self.parse_yrno_symbol(symbol_code)
                    
                    result = f"""Current Weather for {city} (Yr.no):
🌡️  Temperature: {instant['air_temperature']}°C
💧 Humidity: {instant['relative_humidity']}%
💨 Wind Speed: {instant.get('wind_speed', 'N/A')} m/s
☁️  Cloud Coverage: {instant.get('cloud_area_fraction', 'N/A')}%
🌤️  Condition: {weather_symbol}
📅 Time: {current_data['time']}"""
                    
                    return {"type": "text", "text": result}
                    
        except Exception as e:
            return {"type": "text", "text": f"Error getting Yr.no weather for {city}: {str(e)}"}

    def parse_yrno_symbol(self, symbol_code: str) -> str:
        """Parse Yr.no weather symbol codes to readable descriptions"""
        symbol_map = {
            'clearsky': 'Clear sky',
            'fair': 'Fair weather',
            'partlycloudy': 'Partly cloudy',
            'cloudy': 'Cloudy',
            'rainshowers': 'Rain showers',
            'rain': 'Rain',
            'sleet': 'Sleet',
            'snow': 'Snow',
            'fog': 'Fog',
            'thunderstorm': 'Thunderstorm'
        }
        
        # Remove day/night suffix and intensity modifiers
        base_code = symbol_code.split('_')[0]
        return symbol_map.get(base_code, symbol_code.replace('_', ' ').title())

    async def get_yrno_forecast(self, city: str, days: int = 3) -> Dict[str, Any]:
        """Get weather forecast using Yr.no API"""
        try:
            lat, lon = await self.get_coordinates(city)
            days = min(max(1, days), 7)
            
            # Create SSL context that doesn't verify certificates for yr.no
            connector = aiohttp.TCPConnector(ssl=False)
            async with aiohttp.ClientSession(connector=connector) as session:
                headers = {
                    'User-Agent': 'WeatherMCPClient/1.0 (https://github.com/weather-mcp-client)'
                }
                url = f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={lat}&lon={lon}"
                async with session.get(url, headers=headers) as response:
                    data = await response.json()
                    
                    result = f"{days}-Day Weather Forecast for {city} (Yr.no):\n\n"
                    
                    # Group by date and find daily min/max temperatures
                    daily_data = {}
                    from datetime import datetime, timedelta
                    
                    # Process all available time series data
                    for entry in data['properties']['timeseries']:
                        date = entry['time'][:10]  # Extract date part
                        temp = entry['data']['instant']['details']['air_temperature']
                        humidity = entry['data']['instant']['details']['relative_humidity']
                        wind_speed = entry['data']['instant']['details'].get('wind_speed', 0)
                        
                        # Get precipitation data
                        precipitation_1h = 0
                        if 'next_1_hours' in entry['data'] and 'details' in entry['data']['next_1_hours']:
                            precipitation_1h = entry['data']['next_1_hours']['details'].get('precipitation_amount', 0)
                        elif 'next_6_hours' in entry['data'] and 'details' in entry['data']['next_6_hours']:
                            precipitation_1h = entry['data']['next_6_hours']['details'].get('precipitation_amount', 0) / 6  # Convert to hourly rate
                        
                        if date not in daily_data:
                            daily_data[date] = {
                                'temps': [],
                                'humidity': [],
                                'wind_speed': [],
                                'precipitation': [],
                                'symbol': 'clearsky',
                                'times': []
                            }
                        
                        daily_data[date]['temps'].append(temp)
                        daily_data[date]['humidity'].append(humidity)
                        daily_data[date]['wind_speed'].append(wind_speed)
                        daily_data[date]['precipitation'].append(precipitation_1h)
                        daily_data[date]['times'].append(entry['time'])
                        
                        # Try to get weather symbol for midday (prefer 12:00, fall back to any available)
                        if '12:00:00' in entry['time'] or len(daily_data[date]['times']) == 1:
                            if 'next_1_hours' in entry['data']:
                                daily_data[date]['symbol'] = entry['data']['next_1_hours']['summary']['symbol_code']
                            elif 'next_6_hours' in entry['data']:
                                daily_data[date]['symbol'] = entry['data']['next_6_hours']['summary']['symbol_code']
                    
                    # Ensure we have the requested number of days
                    start_date = datetime.now().date()
                    all_days = []
                    
                    for i in range(days):
                        current_date = start_date + timedelta(days=i)
                        date_str = current_date.strftime('%Y-%m-%d')
                        all_days.append(date_str)
                    
                    # Format daily forecasts for requested days
                    for date_str in all_days:
                        if date_str in daily_data:
                            day_data = daily_data[date_str]
                            max_temp = max(day_data['temps']) if day_data['temps'] else 'N/A'
                            min_temp = min(day_data['temps']) if day_data['temps'] else 'N/A'
                            avg_humidity = sum(day_data['humidity']) / len(day_data['humidity']) if day_data['humidity'] else 'N/A'
                            avg_wind = sum(day_data['wind_speed']) / len(day_data['wind_speed']) if day_data['wind_speed'] else 'N/A'
                            total_precipitation = sum(day_data['precipitation']) if day_data['precipitation'] else 0
                            weather_desc = self.parse_yrno_symbol(day_data['symbol'])
                        else:
                            # Fallback for missing data
                            max_temp = min_temp = avg_humidity = avg_wind = 'N/A'
                            total_precipitation = 0
                            weather_desc = 'No data'
                        
                        # Add weekday name to date
                        date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                        weekday = date_obj.strftime('%A')
                        result += f"📅 {weekday}, {date_str}\n"
                        result += f"🌡️  High: {max_temp}°C, Low: {min_temp}°C\n"
                        if avg_humidity != 'N/A':
                            result += f"💧 Humidity: {avg_humidity:.1f}%\n"
                        if avg_wind != 'N/A':
                            result += f"💨 Wind: {avg_wind:.1f} m/s\n"
                        result += f"🌧️  Precipitation: {total_precipitation:.1f} mm\n"
                        result += f"🌤️  {weather_desc}\n\n"
                    
                    return {"type": "text", "text": result}
                    
        except Exception as e:
            return {"type": "text", "text": f"Error getting Yr.no forecast for {city}: {str(e)}"}

    async def get_forecast(self, city: str, days: int = 3) -> Dict[str, Any]:
        """Get weather forecast using Open-Meteo API"""
        try:
            lat, lon = await self.get_coordinates(city)
            days = min(max(1, days), 7)  # Limit to 1-7 days
            
            async with aiohttp.ClientSession() as session:
                url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily=temperature_2m_max,temperature_2m_min,weather_code,precipitation_sum&hourly=relative_humidity_2m,wind_speed_10m&timezone=auto&forecast_days={days}"
                async with session.get(url) as response:
                    data = await response.json()
                    
                    daily = data['daily']
                    hourly = data['hourly']
                    weather_codes = {
                        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
                        45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Moderate drizzle",
                        55: "Dense drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
                        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 95: "Thunderstorm"
                    }
                    
                    result = f"{days}-Day Weather Forecast for {city} (Open-Meteo):\n\n"
                    
                    for i in range(len(daily['time'])):
                        date = daily['time'][i]
                        max_temp = daily['temperature_2m_max'][i]
                        min_temp = daily['temperature_2m_min'][i]
                        weather_code = daily['weather_code'][i]
                        precipitation = daily['precipitation_sum'][i]
                        weather_desc = weather_codes.get(weather_code, "Unknown")
                        
                        # Calculate daily averages from hourly data
                        day_start_hour = i * 24
                        day_end_hour = min((i + 1) * 24, len(hourly['time']))
                        
                        if day_start_hour < len(hourly['relative_humidity_2m']):
                            day_humidity = hourly['relative_humidity_2m'][day_start_hour:day_end_hour]
                            day_wind = hourly['wind_speed_10m'][day_start_hour:day_end_hour]
                            
                            avg_humidity = sum(day_humidity) / len(day_humidity) if day_humidity else 0
                            avg_wind = sum(day_wind) / len(day_wind) if day_wind else 0
                        else:
                            avg_humidity = avg_wind = 0
                        
                        # Add weekday name to date
                        from datetime import datetime
                        date_obj = datetime.strptime(date, '%Y-%m-%d')
                        weekday = date_obj.strftime('%A')
                        result += f"📅 {weekday}, {date}\n"
                        result += f"🌡️  High: {max_temp}°C, Low: {min_temp}°C\n"
                        result += f"💧 Humidity: {avg_humidity:.1f}%\n"
                        result += f"💨 Wind: {avg_wind:.1f} km/h\n"
                        result += f"🌧️  Precipitation: {precipitation:.1f} mm\n"
                        result += f"🌤️  {weather_desc}\n\n"
                    
                    return {"type": "text", "text": result}
                    
        except Exception as e:
            return {"type": "text", "text": f"Error getting forecast for {city}: {str(e)}"}

    async def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Handle MCP requests"""
        method = request.get("method")
        
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "serverInfo": {
                        "name": "weather-server",
                        "version": "1.0.0"
                    }
                }
            }
        
        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "tools": self.tools
                }
            }
        
        elif method == "tools/call":
            params = request.get("params", {})
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            
            if tool_name == "get_current_weather":
                city = arguments.get("city")
                result = await self.get_current_weather(city)
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "result": {
                        "content": [result]
                    }
                }
            
            elif tool_name == "get_forecast":
                city = arguments.get("city")
                days = arguments.get("days", 3)
                result = await self.get_forecast(city, days)
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "result": {
                        "content": [result]
                    }
                }
            
            elif tool_name == "get_yrno_weather":
                city = arguments.get("city")
                result = await self.get_yrno_weather(city)
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "result": {
                        "content": [result]
                    }
                }
            
            elif tool_name == "get_yrno_forecast":
                city = arguments.get("city")
                days = arguments.get("days", 3)
                result = await self.get_yrno_forecast(city, days)
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "result": {
                        "content": [result]
                    }
                }
            
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "error": {
                        "code": -32601,
                        "message": f"Unknown tool: {tool_name}"
                    }
                }
        
        else:
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "error": {
                    "code": -32601,
                    "message": f"Unknown method: {method}"
                }
            }

async def main():
    server = WeatherMCPServer()
    print("__MCP_SERVER_READY__")
    sys.stdout.flush()
    
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
                
            request = json.loads(line.strip())
            response = await server.handle_request(request)
            
            print(json.dumps(response))
            sys.stdout.flush()
            
        except EOFError:
            break
        except Exception as e:
            error_response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32603,
                    "message": f"Internal error: {str(e)}"
                }
            }
            print(json.dumps(error_response))
            sys.stdout.flush()

if __name__ == "__main__":
    asyncio.run(main())
