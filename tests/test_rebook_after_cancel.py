"""Місце можна забронювати іншим користувачем після скасування першої броні."""
from helpers import new_client, register_user, find_free_seat, hold, get_seat_state, cleanup_booking


def seat_ids(booking: dict) -> list:
    return [item["seat_id"] for item in booking["items"]]


def test_seat_can_be_rebooked_after_cancel():
    with new_client() as client:
        created = []  # (headers, booking_id) для прибирання
        try:
            user_1 = register_user(client, "first")
            user_2 = register_user(client, "second")

            seat = find_free_seat(client, user_1["headers"])
            session_id, seat_id = seat["session_id"], seat["seat_id"]

            # 1. Перший користувач бронює місце
            r1 = hold(client, user_1["headers"], session_id, [seat_id])
            assert r1.status_code == 201, r1.text
            booking_1 = r1.json()
            created.append((user_1["headers"], booking_1["id"]))
            assert booking_1["status"] == "HELD"
            assert seat_ids(booking_1) == [seat_id]

            # 2. Поки бронь активна, місце утримується (SeatOut.state: available/held/sold/blocked)
            assert get_seat_state(client, user_1["headers"], session_id, seat_id) == "held"

            # 3. Скасування
            r = client.post(f"/bookings/{booking_1['id']}/cancel", headers=user_1["headers"])
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "CANCELLED"

            # 4. Місце звільнилось
            assert get_seat_state(client, user_2["headers"], session_id, seat_id) == "available"

            # 5. Другий користувач бронює те саме місце
            r2 = hold(client, user_2["headers"], session_id, [seat_id])
            assert r2.status_code == 201, r2.text
            booking_2 = r2.json()
            created.append((user_2["headers"], booking_2["id"]))
            assert booking_2["status"] == "HELD"
            assert booking_2["id"] != booking_1["id"]
            assert seat_ids(booking_2) == [seat_id]
            # Swagger: BookingItemOut.price_uah і Booking.total_uah = ціна місця з GET /sessions/{id}/seats
            assert booking_2["items"][0]["price_uah"] == seat["price"]
            assert booking_2["total_uah"] == seat["price"]
        finally:
            for headers, booking_id in created:
                cleanup_booking(client, headers, booking_id)
