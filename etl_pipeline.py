import os
import json
import time
import logging
import pandas as pd
import requests


# --------------------------
# Logging setup
# --------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)


# --------------------------
# Extract functions
# --------------------------
def extract_csv(csv_path: str) -> pd.DataFrame:
    """Load the CSV into a DataFrame."""
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV file not found: {csv_path}")
    df = pd.read_csv(csv_path)
    logger.info(f"Loaded CSV with shape {df.shape}")
    return df


def extract_worldbank_json(indicator: str, per_page: int = 20000):
    """Fetch data from the World Bank API for multiple countries."""
    url = f"https://api.worldbank.org/v2/country/all/indicator/{indicator}?format=json&per_page={per_page}"
    logger.info(f"Fetching data from {url}")
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    data = response.json()
    if len(data) < 2:
        raise ValueError("Unexpected World Bank API response format")
    records = data[1] or []
    logger.info(f"Fetched {len(records)} records from World Bank API")
    return records


# --------------------------
# Transform functions
# --------------------------
def transform_worldbank_to_df(records):
    """Convert the JSON data into a tidy DataFrame."""
    if not records:
        return pd.DataFrame(columns=["countryiso3code", "country", "indicator", "date", "value"])
    
    rows = []
    for r in records:
        rows.append({
            "countryiso3code": r.get("countryiso3code"),
            "country": r.get("country", {}).get("value") if isinstance(r.get("country"), dict) else None,
            "indicator": r.get("indicator", {}).get("id") if isinstance(r.get("indicator"), dict) else None,
            "date": r.get("date"),
            "value": r.get("value")
        })
    df = pd.DataFrame(rows)
    df["date"] = pd.to_numeric(df["date"], errors="coerce")
    df = df.dropna(subset=["countryiso3code"])
    logger.info(f"Transformed World Bank data to DataFrame with shape {df.shape}")
    return df


def clean_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Basic cleaning for the provided CSV."""
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()

    # rename iso3 column if necessary
    if "iso3" not in df.columns:
        for alt in ["alpha_3_code", "country_code3", "alpha-3_code", "iso_3", "cca3"]:
            if alt in df.columns:
                df = df.rename(columns={alt: "iso3"})
                break
    return df


# --------------------------
# Merge
# --------------------------
def merge_on_iso3(csv_df, wb_df):
    """Merge datasets using iso3 code or country name."""
    if "iso3" in csv_df.columns:
        merged = pd.merge(csv_df, wb_df, left_on="iso3", right_on="countryiso3code", how="inner")
    else:
        merged = pd.merge(csv_df, wb_df, left_on="country", right_on="country", how="inner")
    logger.info(f"Merged dataset shape: {merged.shape}")
    return merged


# --------------------------
# Store
# --------------------------
def store_json(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    logger.info(f"Saved JSON to {path}")


def store_csv(df, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)
    logger.info(f"Saved CSV to {path}")


# --------------------------
# Bonus: Analysis
# --------------------------
def quick_analysis(merged_df, top_n=10):
    """Find top N countries with the highest latest value."""
    if merged_df.empty:
        return merged_df
    latest = merged_df.sort_values(["countryiso3code", "date"]).groupby("countryiso3code").tail(1)
    top = latest.sort_values("value", ascending=False).head(top_n)
    columns_to_show = [col for col in ["countryiso3code", "country_name", "country", "date", "value"] if col in top.columns]
    return top[columns_to_show]



# --------------------------
# Orchestrator
# --------------------------
def run_pipeline(csv_path, indicator):
    start = time.time()

    # Extract
    csv_df = extract_csv(csv_path)
    wb_json = extract_worldbank_json(indicator)

    # Store raw JSON
    store_json(wb_json, "data/raw/worldbank_raw.json")

    # Transform
    csv_df = clean_csv(csv_df)
    wb_df = transform_worldbank_to_df(wb_json)
    store_csv(wb_df, "data/processed/worldbank_indicator.csv")

    # Merge
    merged_df = merge_on_iso3(csv_df, wb_df)
    store_csv(merged_df, "data/processed/merged.csv")

    # Analysis
    top_countries = quick_analysis(merged_df)
    store_csv(top_countries, "data/processed/top_countries.csv")

    logger.info(f"Pipeline completed in {time.time() - start:.2f}s")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="ETL pipeline combining CSV and World Bank API data")
    parser.add_argument("--csv", required=True, help="Path to all_countries.csv")
    parser.add_argument("--indicator", default="NY.GDP.MKTP.CD", help="World Bank indicator code")
    args = parser.parse_args()

    run_pipeline(args.csv, args.indicator)
