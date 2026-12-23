from src.main import parse_backfill_ids


def test_parse_backfill_ids_comma_separated():
    assert parse_backfill_ids("2612.17039, 2612.17040") == [
        "2612.17039",
        "2612.17040",
    ]


def test_parse_backfill_ids_newlines_and_empty():
    assert parse_backfill_ids("2612.17039\n2612.17040,\n,") == [
        "2612.17039",
        "2612.17040",
    ]


def test_parse_backfill_ids_empty():
    assert parse_backfill_ids("") == []
