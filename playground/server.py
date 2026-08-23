"""
HTTP server hosting the NutriAgent Interactive Playground Web UI and REST API.
"""

import asyncio
import http.server
import json
import os
import sys
import urllib.parse
from typing import Dict, Any

from src.agents.coordinator import CoordinatorAgent
from src.config import get_config
from src.schemas.diet_schemas import DietType, Allergen, HealthGoal, ActivityLevel
from src.telemetry import configure_logging, init_tracer, get_logger
from tests.eval_harness import run_evaluation_harness

logger = get_logger("playground_server")


class PlaygroundHTTPHandler(http.server.BaseHTTPRequestHandler):
    """
    HTTP Request handler serving static UI and REST endpoints for the playground.
    """
    coordinator: CoordinatorAgent = None
    static_dir: str = os.path.join(os.path.dirname(__file__), "static")

    def _send_json_response(self, status_code: int, data: Dict[str, Any]):
        response_bytes = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_bytes)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ["/", "/index.html"]:
            html_path = os.path.join(self.static_dir, "index.html")
            try:
                with open(html_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            except Exception as exc:
                self.send_error(500, f"Error reading index.html: {exc}")
        elif parsed.path == "/api/status":
            self._send_json_response(200, {
                "status": "online",
                "system": "NutriAgent Multi-Agent Engine",
                "models": {
                    "fast_model": self.coordinator.config.fast_model_name,
                    "planning_model": self.coordinator.config.planning_model_name
                },
                "guardrails": "active",
                "memory_db": self.coordinator.config.database_path
            })
        else:
            self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            self._send_json_response(400, {"success": False, "error": "Invalid JSON format."})
            return

        if parsed.path == "/api/recommend":
            self._handle_recommend_api(payload)
        elif parsed.path == "/api/eval":
            self._handle_eval_api()
        else:
            self.send_error(404, "Not Found")

    def _handle_recommend_api(self, payload: Dict[str, Any]):
        try:
            # Parse parameters
            diet_str = payload.get("diet_type", "mediterranean")
            diet_enum = DietType(diet_str.lower())

            raw_allergens = payload.get("allergens", [])
            allergens = [Allergen(a.lower()) for a in raw_allergens if a]

            goal_str = payload.get("health_goal", "weight_maintenance")
            health_goal = HealthGoal(goal_str.lower())

            meds = payload.get("medications", [])
            age = int(payload.get("age", 30))
            gender = payload.get("gender", "female")
            height = float(payload.get("height_cm", 168.0))
            weight = float(payload.get("weight_kg", 65.0))
            days = int(payload.get("days_count", 3))
            query = payload.get("user_query", "Please generate a personalized meal plan.")
            user_id = payload.get("user_id", "web_user_1")

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                self.coordinator.process_user_meal_request(
                    user_id=user_id,
                    user_query=query,
                    diet_type=diet_enum,
                    allergens=allergens,
                    medications=meds,
                    health_goal=health_goal,
                    age=age,
                    gender=gender,
                    height_cm=height,
                    weight_kg=weight,
                    days_count=days,
                    auto_approve_hitl=True
                )
            )
            # Await background memory tasks
            loop.run_until_complete(self.coordinator.bg_consolidator.wait_for_all_background_tasks())
            loop.close()

            self._send_json_response(200, result)

        except Exception as exc:
            logger.error("recommend_api_failed", error=str(exc))
            self._send_json_response(500, {"success": False, "error": str(exc)})

    def _handle_eval_api(self):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            metrics = loop.run_until_complete(run_evaluation_harness())
            loop.close()
            self._send_json_response(200, metrics.model_dump())
        except Exception as exc:
            logger.error("eval_api_failed", error=str(exc))
            self._send_json_response(500, {"success": False, "error": str(exc)})


def start_playground_server(host: str = "0.0.0.0", port: int = 8000):
    """Starts the playground HTTP server."""
    config = get_config()
    configure_logging(log_level="INFO", json_format=False)
    init_tracer()

    coordinator = CoordinatorAgent(config=config)
    PlaygroundHTTPHandler.coordinator = coordinator

    server_address = (host, port)
    httpd = http.server.HTTPServer(server_address, PlaygroundHTTPHandler)

    print("\n" + "=" * 65)
    print(f"🚀 NutriAgent Web Playground running at: http://localhost:{port}")
    print(f"📊 Access the interactive multi-agent diet recommendation engine")
    print("=" * 65 + "\n")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping playground server...")
        httpd.server_close()
