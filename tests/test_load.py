import pytest

from ingestion import load


def test_files_map_to_their_raw_table():
    assert load.table_for("raw_eia_region_20261224T052824Z.parquet") == "raw_eia_region"
    assert load.table_for("raw_eia_fuel_2022-01_20261224T060844Z.parquet") == "raw_eia_fuel"
    with pytest.raises(ValueError):
        load.table_for("raw_eia_bulk_2022_Jan_Jun_20261224T053636Z.parquet")


def test_copy_lists_every_column_and_the_source_file():
    sql = load.copy_statement("raw_weather")
    assert "temperature_2m_previous_day1, ingested_at, _metadata.file_name AS source_file" in sql
