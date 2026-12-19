from datetime import UTC, datetime
from typing import Any

REQUIRED_FIELDS = ("station_id", "num_bikes_available", "num_docks_available")


def normalize_station_status(
    payload: dict[str, Any],
    ingested_at: datetime | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Normalize a GBFS station_status JSON payload into valid rows and DLQ records.

    Returns:
        (valid_rows, dlq_records)
    """
    if ingested_at is None:
        ingested_at = datetime.now(UTC)

    ingested_iso = ingested_at.astimezone(UTC).isoformat()
    valid_rows: list[dict[str, Any]] = []
    dlq_records: list[dict[str, Any]] = []

    data = payload.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("stations"), list):
        dlq_records.append(
            {
                "reason": "missing_or_invalid_data_stations",
                "ingested_at": ingested_iso,
                "raw_payload": payload,
            }
        )
        return valid_rows, dlq_records

    last_updated_raw = payload.get("last_updated")
    source_updated_at = (
        datetime.fromtimestamp(last_updated_raw, tz=UTC).isoformat()
        if isinstance(last_updated_raw, (int, float))
        else None
    )

    for station in data["stations"]:
        if not isinstance(station, dict):
            dlq_records.append(
                {
                    "reason": "station_not_a_dict",
                    "ingested_at": ingested_iso,
                    "raw_payload": station,
                }
            )
            continue

        missing = [f for f in REQUIRED_FIELDS if f not in station or station[f] is None]
        if missing:
            dlq_records.append(
                {
                    "reason": f"missing_required_fields:{','.join(missing)}",
                    "ingested_at": ingested_iso,
                    "raw_payload": station,
                }
            )
            continue

        try:
            bikes = int(station["num_bikes_available"])
            docks = int(station["num_docks_available"])
        except (TypeError, ValueError):
            dlq_records.append(
                {
                    "reason": "non_integer_counts",
                    "ingested_at": ingested_iso,
                    "raw_payload": station,
                }
            )
            continue

        if bikes < 0 or docks < 0:
            dlq_records.append(
                {
                    "reason": "negative_counts",
                    "ingested_at": ingested_iso,
                    "raw_payload": station,
                }
            )
            continue

        last_reported_raw = station.get("last_reported")
        last_reported_at = (
            datetime.fromtimestamp(last_reported_raw, tz=UTC).isoformat()
            if isinstance(last_reported_raw, (int, float))
            else None
        )

        valid_rows.append(
            {
                "station_id": str(station["station_id"]),
                "num_bikes_available": bikes,
                "num_docks_available": docks,
                "is_renting": bool(station.get("is_renting", 0)),
                "is_returning": bool(station.get("is_returning", 0)),
                "last_reported_at": last_reported_at,
                "source_updated_at": source_updated_at,
                "ingested_at": ingested_iso,
            }
        )

    return valid_rows, dlq_records