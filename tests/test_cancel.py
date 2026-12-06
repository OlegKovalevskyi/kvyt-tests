from helpers import (new_client, register_user, find_free_seat, hold, get_seat_state,
                     cleanup_booking, wait_for_notification)


def test_cancel_returns_seat_and_sends_one_notification():
    """Третій тест (02 Скасування): confirm -> cancel -> місце знову available
    + рівно одне сповіщення booking_cancelled (з очікуванням, а не одразу)."""
    import time
    with new_client() as c:
        user = register_user(c, "canceller")
        h = user["headers"]
        booking_id = None
        try:
            seat = find_free_seat(c, h)
            r = hold(c, h, seat["session_id"], [seat["seat_id"]])
            assert r.status_code == 201, r.text
            booking_id = r.json()["id"]
            assert c.post(f"/bookings/{booking_id}/confirm", headers=h).json()["status"] == "CONFIRMED"

            r = c.post(f"/bookings/{booking_id}/cancel", headers=h)
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "CANCELLED"

            found = wait_for_notification(c, h, booking_id, "booking_cancelled")
            assert len(found) >= 1, "сповіщення не зʼявилось за 5 с"
            time.sleep(1)  # чи не прийде друге
            again = wait_for_notification(c, h, booking_id, "booking_cancelled", timeout=0)
            assert len(again) == 1, f"очікували 1 сповіщення, є {len(again)}"

            assert get_seat_state(c, h, seat["session_id"], seat["seat_id"]) == "available"
        finally:
            cleanup_booking(c, h, booking_id)
