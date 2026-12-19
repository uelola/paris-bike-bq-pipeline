from datetime import UTC, datetime

from transform.normalize import normalize_station_status


def test_normalize_valid_and_dlq_records():
    payload = {
        "last_updated": 1700000000,
        "data": {
            "stations": [
                {
                    "station_id": "1001",
                    "num_bikes_available": 5,
                    "num_docks_available": 10,
                    "is_renting": 1,
                    "is_returning": 1,
                    "last_reported": 1699999990,
                },
                {
                    # Missing num_docks_available -> DLQ
                    "station_id": "1002",
                    "num_bikes_available": 3,
                },
                {
                    # Negative count -> DLQ
                    "station_id": "1003",
                    "num_bikes_available": -1,
                    "num_docks_available": 4,
                },
            ]
        },
    }

    fixed_time = datetime(2026, 12, 19, 15, 0, 0, tzinfo=UTC)
    valid, dlq = normalize_station_status(payload, ingested_at=fixed_time)

    assert len(valid) == 1
    assert valid[0]["station_id"] == "1001"
    assert valid[0]["num_bikes_available"] == 5
    assert valid[0]["num_docks_available"] == 10
    assert valid[0]["is_renting"] is True
    assert valid[0]["ingested_at"] == "2026-12-19T15:00:00+00:00"

    assert len(dlq) == 2
    assert "missing_required_fields:num_docks_available" in dlq[0]["reason"]
    assert dlq[1]["reason"] == "negative_counts"


def test_normalize_malformed_envelope_goes_to_dlq():
    payload = {"unexpected": "structure"}
    valid, dlq = normalize_station_status(payload)

    assert valid == []
    assert len(dlq) == 1
    assert dlq[0]["reason"] == "missing_or_invalid_data_stations"