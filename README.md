\# AICA ETL Project — CSV + World Bank API



This pipeline:

1\) Extracts a local CSV (`all\_countries.csv`)

2\) Extracts multi-country JSON from the World Bank API (default GDP: `NY.GDP.MKTP.CD`)

3\) Cleans/transforms both

4\) Merges on ISO3 (or country name fallback)

5\) Stores raw JSON and transformed CSVs

6\) Bonus: outputs top countries by latest value



\## Run

Activate the venv, then:

```powershell

python etl\_pipeline.py --csv "C:\\Users\\Abasiofon Ime Moses\\Downloads\\all\_countries.csv" --indicator NY.GDP.MKTP.CD



