from helpers import (new_client, register_user, find_free_seat, hold,
                     get_seat_state, cleanup_booking)


def test_purchase_single_seat():
    """01 Купівля: місце -> бронь -> confirm -> бронь у списку -> місце sold -> прибирання."""
    with new_client() as c:
        user = register_user(c, "buyer")
        h = user["headers"]
        booking_id = None
        try:
            seat = find_free_seat(c, h)

            r = hold(c, h, seat["session_id"], [seat["seat_id"]])
            assert r.status_code == 201, r.text
            booking = r.json()
            booking_id = booking["id"]
            assert booking["status"] == "HELD"
            assert booking["total_uah"] == seat["price"]
            assert seat["seat_id"] in [i["seat_id"] for i in booking["items"]]

            r = c.post(f"/bookings/{booking_id}/confirm", headers=h)
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "CONFIRMED"
            assert r.json()["total_uah"] == seat["price"]

            r = c.get("/bookings", headers=h)
            assert r.status_code == 200
            mine = next((b for b in r.json() if b["id"] == booking_id), None)
            assert mine is not None, "броні немає у списку"
            assert mine["status"] == "CONFIRMED"
            assert mine["total_uah"] == seat["price"]

            assert get_seat_state(c, h, seat["session_id"], seat["seat_id"]) == "sold"
        finally:
            cleanup_booking(c, h, booking_id)
