# MCP Weather Agent Pipeline

A **FastMCP weather data server** backed by the free [Open-Meteo](https://open-meteo.com/) API, a **Databricks Agent Bricks** configuration (system prompt, tool schema, transcripts), and an interactive **Flask weather dashboard** deployable as Databricks Apps.

---

## Architecture

```mermaid
flowchart LR
    USER["User (Chat)"] --> AGENT["Databricks Agent Bricks<br/>(system_prompt + tool_config)"]
    AGENT -- "MCP over Streamable HTTP" --> MCP["weather_mcp_server.py<br/>(FastMCP Server)"]
    MCP --> BROKER["weather_broker.py<br/>(HTTP Adapter & Rules)"]
    BROKER --> API["Open-Meteo API<br/>(Geocoding + Forecast)"]

    BROWSER["Browser UI<br/>(dashboard/templates/index.html)"] --> FLASK["dashboard/app.py<br/>(Flask Dashboard)"]
    FLASK --> DBROKER["dashboard/weather_broker.py"]
    DBROKER --> API
```

- **`weather_mcp_server.py`** — FastMCP server exposing 3 `@mcp.tool` endpoints over streamable HTTP.
  Deployed as a Databricks App; its URL is registered as an external MCP in AI Gateway.
- **`weather_broker.py`** — HTTP adapter wrapping the Open-Meteo Geocoding and Forecast APIs and
  applying the recommendation logic. No credentials required.
- **`dashboard/`** — A separate Databricks App (Flask) providing a browser-based weather dashboard.
  It has its own copy of `weather_broker.py` because each Databricks App deploys from its own
  folder independently.
- **`agent_artifacts/`** — Agent Bricks configuration: system prompt, external tool registration
  JSON, and interaction transcripts.

---

## Tools Exposed by the MCP Server

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `get_current_weather` | Live current conditions for any city | `location: str` |
| `get_forecast` | Daily forecast for 1–7 days | `location: str`, `days: int = 3` |
| `get_travel_recommendation` | Clothing + umbrella advice for a target date | `location: str`, `date: str (YYYY-MM-DD)` |

### Recommendation Thresholds (`get_travel_recommendation`)

| Condition | Threshold | Recommendation |
|-----------|-----------|----------------|
| Umbrella needed | `precip_probability > 40%` **or** `precip_sum > 1.0 mm` | Bring umbrella + waterproof shoes/jacket |
| Heavy winter clothing | `temp_min < 5°C` | Heavy winter coat, gloves, and beanie |
| Warm jacket | `5°C ≤ temp_min < 15°C` | Warm jacket or sweater |
| Light layers | `temp_min ≥ 15°C` | Light layers |
| Hot weather gear | `temp_max > 30°C` | Shorts, breathable shirts, sunglasses, sunblock |
| T-shirt weather | `22°C < temp_max ≤ 30°C` | Comfortable t-shirt or light shirt |

---

## Weather API Choice — Why Open-Meteo?

- **Completely free** — no API key, no account signup, no rate-limit tiers for typical usage.
- **High-quality data** — WMO-standard weather codes, hourly + daily models from multiple NWP sources.
- **Simple REST interface** — single endpoint, JSON responses, easy to parse in Python.
- **Global coverage** — geocoding API resolves city names worldwide to lat/lon; forecast API works for any coordinate.

---

## Project Structure

```
.
├── app.yaml                    # Databricks App config for the MCP server
├── requirements.txt            # MCP server Python dependencies
├── weather_mcp_server.py       # FastMCP server (3 @mcp.tool endpoints)
├── weather_broker.py           # HTTP adapter (Open-Meteo API calls + recommendation logic)
├── dashboard/
│   ├── app.yaml                # Databricks App config for the Flask dashboard
│   ├── requirements.txt        # Dashboard Python dependencies
│   ├── app.py                  # Flask app exposing /api/current, /api/forecast, /api/recommendation
│   ├── weather_broker.py       # Copy of broker for independent deployment
│   └── templates/
│       └── index.html          # Browser dashboard UI
└── agent_artifacts/
    ├── system_prompt.txt       # Exact Agent Bricks system prompt
    ├── tool_configuration.json # External MCP tool registration config
    └── transcripts.md          # 3 sample agent interaction transcripts
```

---

## Deployment — MCP Server on Databricks Apps

### Prerequisites
- A Databricks workspace on AWS or Azure with Apps enabled.
- A Git folder in Databricks pointing to this repository.

### Steps

1. **Create the Databricks App for the MCP server**
   - In your workspace: **Compute → Apps → Create app → Custom**.
   - Name it (e.g. `weather-mcp-server`).
   - Point the source at the **root** of this Git folder (it picks up `app.yaml` at root).
   - Click **Deploy**. Wait for the green "Running" status.
   - Copy the app URL (e.g. `https://<workspace>.azuredatabricks.net/apps/weather-mcp-server`).

2. **Register the MCP server in AI Gateway**
   - Go to **AI Gateway → MCPs → Add MCP (Register external MCP)**.
   - Paste the app URL as the server endpoint (streamable HTTP transport).
   - Name it `weather-prediction-service`. Click **Save**.
   - Databricks will introspect the server and list the 3 tools.

3. **Deploy the Dashboard App** (optional)
   - Repeat step 1, but point the source at the `dashboard/` subfolder.
   - Name it (e.g. `weather-dashboard`). Deploy and open its URL.

---

## Agent Configuration

### System Prompt
See [`agent_artifacts/system_prompt.txt`](agent_artifacts/system_prompt.txt) for the full prompt.

Key behaviours enforced by the prompt:
- Always call `get_current_weather` for "right now" questions.
- Call `get_forecast` for multi-day questions.
- Call `get_travel_recommendation` for packing/clothing questions.
- Never fabricate weather data — always ground answers in real tool results.
- Only answer weather-related questions; refuse unrelated requests.
- Limit date scope to 7-day forecast window.

### External Tool Registration
See [`agent_artifacts/tool_configuration.json`](agent_artifacts/tool_configuration.json) for the
full JSON schema of the registered tools and Databricks Agent Bricks configuration.

---

## Running Locally

### MCP Server

```bash
# from the repo root
pip install -r requirements.txt
python weather_mcp_server.py        # starts on port 8000
```

Test with curl:
```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{"method":"tools/call","params":{"name":"get_current_weather","arguments":{"location":"Chicago"}}}'
```

### Dashboard

```bash
cd dashboard
pip install -r requirements.txt
python app.py                       # starts on port 8001
```

Open `http://localhost:8001` in your browser.

---

## Sample Agent Interactions

See [`agent_artifacts/transcripts.md`](agent_artifacts/transcripts.md) for 3 full transcripts.

### Quick examples

| Question | Tool called | Result |
|----------|-------------|--------|
| "What's the weather in Chicago right now?" | `get_current_weather("Chicago")` | 24.3°C, Partly cloudy |
| "Give me a 5-day forecast for London." | `get_forecast("London", 5)` | Table with rain on Mon/Tue |
| "I'm traveling to Tokyo on 2026-08-11 — what should I wear?" | `get_travel_recommendation("Tokyo", "2026-08-11")` | Umbrella needed; light + breathable + waterproof |

---

## License

Licensed under the [MIT License](LICENSE).
