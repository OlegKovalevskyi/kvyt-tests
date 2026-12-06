from helpers import new_client, register_user, find_free_seat, hold, cleanup_booking


def test_conflict_second_buyer_gets_409():
    """03 Конфлікт: перший бронює місце, другий те саме -> 409 і error.code."""
    with new_client() as c:
        first = register_user(c, "first")
        second = register_user(c, "second")
        first_booking = second_booking = None
        try:
            seat = find_free_seat(c, first["headers"])

            r = hold(c, first["headers"], seat["session_id"], [seat["seat_id"]])
            assert r.status_code == 201, r.text
            first_booking = r.json()["id"]
            assert r.json()["status"] == "HELD"

            r = hold(c, second["headers"], seat["session_id"], [seat["seat_id"]])
            if r.status_code == 201:  # щоб прибрати, якщо система помилково пустила
                second_booking = r.json()["id"]
            assert r.status_code == 409, r.text
            assert r.json()["error"]["code"] == "seat_already_held"
        finally:
            cleanup_booking(c, first["headers"], first_booking)
            cleanup_booking(c, second["headers"], second_booking)
