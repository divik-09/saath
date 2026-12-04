"""Where trips go. Every trip is between campus and one of these places.

EDIT ME: the fares are rough placeholders for a full cab one way. Replace them with
what students actually pay before launch; they drive the "per head" and "saved" numbers.
"""
CAMPUS = "BITS Goa campus"
CAB_CAPACITY = 4

PLACES: dict[str, dict] = {
    "goi": {"name": "Dabolim Airport", "code": "GOI", "fare": 500},
    "gox": {"name": "Mopa Airport", "code": "GOX", "fare": 2200},
    "mao": {"name": "Madgaon Station", "code": "MAO", "fare": 1100},
    "vsg": {"name": "Vasco Station", "code": "VSG", "fare": 400},
    "thvm": {"name": "Thivim Station", "code": "THVM", "fare": 1600},
    "pnj": {"name": "Panjim Bus Stand", "code": "PNJ", "fare": 1100},
}
DIRECTIONS = ("from_campus", "to_campus")


def public_places() -> list[dict]:
    return [{"id": k, **v} for k, v in PLACES.items()]
