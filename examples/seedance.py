"""Local Live API tutorial. Default operation is read-only."""

import argparse
import getpass
import os
import time
import uuid
import httpx

BASE = os.getenv("LUMINA_API_BASE", "http://127.0.0.1:18001").rstrip("/")
ROUTE = "/v1/videos/generations"


def checked(r):
    if r.is_error:
        raise SystemExit(f"HTTP {r.status_code} {r.json()['error']['code']}")
    return r.json()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--review",
        action="store_true",
        help="Estimate and ask for one explicit live approval",
    )
    args = parser.parse_args()
    key = os.getenv("LUMINA_KEY") or getpass.getpass("Gateway API Key: ")
    with httpx.Client(
        base_url=BASE,
        trust_env=False,
        timeout=90,
        headers={"Authorization": "Bearer " + key},
    ) as client:
        model = checked(client.get("/v1/models/seedance-mini"))
        print(model["name"], model["schema"]["options"])
        if not args.review:
            for row in checked(client.get(ROUTE, params={"limit": 5}))["items"]:
                print(row["id"], row["status"], row["request_payload"]["mode"])
            return
        prompt = input("Prompt: ").strip()
        if not prompt:
            return
        body = dict(
            model=model["id"],
            schema_version=model["version"],
            mode="text-to-video",
            prompt=prompt,
            resolution="480p",
            aspect_ratio="16:9",
            frames=97,
        )
        owner = input("Gateway username: ")
        kid = input("Gateway Key ID (key_...): ")
        with httpx.Client(base_url=BASE, trust_env=False, timeout=150) as admin:
            session = checked(
                admin.post(
                    "/admin/login",
                    json={
                        "username": owner,
                        "password": getpass.getpass("Gateway password: "),
                    },
                )
            )
            admin.headers["X-CSRF"] = session["csrf"]
            try:
                quote = checked(
                    admin.post(
                        "/admin/estimate", json=body, headers={"X-Gateway-Key-Id": kid}
                    )
                )
            finally:
                admin.post("/admin/logout")
        print(
            body,
            "Random seed, audio on. One LIVE task.",
            "Estimate:",
            quote["estimate"],
            "Available:",
            quote["available"],
        )
        approval = "GENERATE " + str(quote["estimate"])
        if input(f"Type {approval} to spend credits, or Enter to stop: ") != approval:
            return
        idem = str(uuid.uuid4())
        print("Idempotency-Key", idem, flush=True)
        job = checked(
            client.post(
                ROUTE,
                json=body,
                headers={"Idempotency-Key": idem, "X-Approval": quote["quote"]},
            )
        )
        print("Task", job["id"], flush=True)
        for _ in range(120):
            time.sleep(5)
            job = checked(client.get(ROUTE + "/" + job["id"]))
            print(job["status"])
            if job["status"] in (
                "succeeded",
                "failed",
                "review",
                "submission_unknown",
                "download_failed",
            ):
                break
        print("Check task with GET", BASE + ROUTE + "/" + job["id"])


if __name__ == "__main__":
    main()
