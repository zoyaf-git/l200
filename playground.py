#!/usr/bin/env python3
"""
Playground runner script for NutriAgent.
Usage:
    python3 playground.py [--port 8000]
"""

import argparse
from playground.server import start_playground_server

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start the NutriAgent Interactive Playground")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind playground web server (default: 8000)")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host interface to bind (default: 0.0.0.0)")
    args = parser.parse_args()

    start_playground_server(host=args.host, port=args.port)
