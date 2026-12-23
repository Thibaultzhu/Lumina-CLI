"""Print the current contract or validate an example locally. Never creates or uploads."""

import argparse
import json
import os
import sys

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", nargs="?")
    parser.add_argument("mode", nargs="?")
    parser.add_argument(
        "--params", help="Read a JSON object of model_parameters from a file"
    )
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    key = os.environ.get("LUMINA_KEY")
    if not key:
        sys.exit("Set LUMINA_KEY to a Gateway key.")
    with httpx.Client(
        base_url=os.getenv("LUMINA_API_BASE", "http://127.0.0.1:18001").rstrip("/"),
        trust_env=False,
        headers={"Authorization": "Bearer " + key},
    ) as c:
        models = c.get("/v1/models").raise_for_status().json()
        if not args.model:
            for m in models:
                print(
                    m["schema"]["media"],
                    m["id"],
                    m["name"],
                    ", ".join(m["schema"]["branches"]),
                )
            return
        model = next((m for m in models if m["id"] == args.model), None)
        if not model:
            sys.exit("Model unavailable to this key.")
        schema = model["schema"]
        mode = args.mode or schema["default_mode"]
        if mode not in schema["branches"]:
            sys.exit("Available modes: " + ", ".join(schema["branches"]))
        spec = (
            c.get("/v1/models/" + model["id"] + "/openapi.json")
            .raise_for_status()
            .json()
        )
        content = spec["paths"][schema["endpoint"]]["post"]["requestBody"]["content"][
            "application/json"
        ]
        if mode not in content["examples"]:
            sys.exit("This mode is blocked.")
        body = content["examples"][mode]["value"]
        if args.params:
            with open(args.params) as f:
                body["model_parameters"] = json.load(f)
        else:
            print(json.dumps(body, indent=2, ensure_ascii=False))
        if args.validate:
            result = c.post("/v1/generations/validate", json=body)
            print(result.json())
            result.raise_for_status()


if __name__ == "__main__":
    main()
