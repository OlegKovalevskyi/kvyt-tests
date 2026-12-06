"""Спільні функції для тестів KVYT. Жодних id чи користувачів, вписаних руками."""
import os
import time
import uuid
from datetime import datetime, timezone

import httpx

BASE_URL = os.getenv("KVYT_BASE_URL", "http://localhost:8080/api/v1")
# пароль НОВИХ тестових користувачів (не anna!) — його можна тримати в коді
TEST_PASSWORD = os.getenv("KVYT_TEST_PASSWORD", "Test-pass-123!")


def new_client() -> httpx.Client:
    return httpx.Client(base_url=BASE_URL, timeout=10)


def register_user(client: httpx.Client, prefix: str = "student") -> dict:
    """Створює унікального користувача і логіниться. Повертає {'email', 'headers'}."""
    email = f"{prefix}+{uuid.uuid4().hex[:12]}@kvyt.local"
    r = client.post("/auth/register",
                    json={"email": email, "password": TEST_PASSWORD, "full_name": f"Test {prefix}"})
    assert r.status_code in (200, 201), f"register: {r.status_code} {r.text}"
    r = client.post("/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert r.status_code == 200, f"login: {r.status_code} {r.text}"
    token = r.json()["access_token"]
    return {"email": email, "headers": {"Authorization": f"Bearer {token}"}}


def _items(data):
    return data if isinstance(data, list) else (data.get("items") or data.get("data") or data.get("results"))


def find_free_seat(client: httpx.Client, headers: dict) -> dict:
    """Подія -> майбутній сеанс -> вільне місце. Усе з відповідей API."""
    events = _items(client.get("/events", headers=headers).json())
    assert events, "список подій порожній"
    for event in events:
        sessions = _items(client.get(f"/events/{event['id']}/sessions", headers=headers).json()) or []
        # минулий сеанс не бронюється (409 session_not_bookable)
        future = [s for s in sessions
                  if datetime.fromisoformat(s["starts_at"].replace("Z", "+00:00")) > datetime.now(timezone.utc)]
        for session in future:
            seats = client.get(f"/sessions/{session['id']}/seats", headers=headers).json()["seats"]
            free = [s for s in seats if s["state"] == "available"]
            if free:
                return {"session_id": session["id"], "seat_id": free[0]["id"],
                        "price": free[0]["price_uah"]}
    raise AssertionError("немає жодного вільного місця на майбутніх сеансах")


def get_seat_state(client, headers, session_id, seat_id) -> str:
    seats = client.get(f"/sessions/{session_id}/seats", headers=headers).json()["seats"]
    return next(s for s in seats if s["id"] == seat_id)["state"]


def hold(client, headers, session_id, seat_ids):
    return client.post("/bookings", headers=headers,
                       json={"session_id": session_id, "seat_ids": seat_ids})


def cleanup_booking(client, headers, booking_id):
    """Прибирання, що не маскує помилку тесту: просто пробуємо скасувати."""
    if booking_id:
        client.post(f"/bookings/{booking_id}/cancel", headers=headers)


def wait_for_notification(client, headers, booking_id, type_, timeout=5.0, pause=0.3):
    """Чекаємо умову (а не sleep «навмання»): поллінг із таймаутом."""
    deadline = time.monotonic() + timeout
    while True:
        r = client.get("/me/notifications", params={"booking_id": booking_id}, headers=headers)
        found = [n for n in r.json() if n["type"] == type_]
        if found or time.monotonic() >= deadline:
            return found
        time.sleep(pause)
