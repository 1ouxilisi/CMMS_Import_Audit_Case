.PHONY: build docs clean

build:
	dbt build --profiles-dir .

docs:
	dbt docs generate --profiles-dir .

clean:
	rm -rf target data/cmms.duckdb data/cmms.duckdb.wal
