"""Compare vectorized MSC transformations with scalar reference implementations."""

from __future__ import annotations

import time
import unicodedata
from datetime import datetime
from pathlib import Path
from statistics import median

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "data_kotor_ekspor_impor_msc.csv"
OUTPUT = ROOT / "logs/benchmark_vectorization.txt"
MONTHS = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5,
    "juni": 6, "juli": 7, "agustus": 8, "september": 9,
    "oktober": 10, "november": 11, "desember": 12,
}


def vectorized_dates(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    from sys import path

    path.insert(0, str(ROOT / "src"))
    import etl

    return etl.parse_date_candidates(values)


def scalar_dates(values: pd.Series) -> tuple[list[datetime | None], list[datetime | None]]:
    dmy_values: list[datetime | None] = []
    mdy_values: list[datetime | None] = []
    formats = ["%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%m-%d-%Y", "%Y-%m-%d"]
    for value in values.astype(str):
        text = value.strip()
        parsed_dmy = None
        parsed_mdy = None
        if len(text) >= 10 and text[4:5] == "-" and text[:4].isdigit():
            try:
                parsed_dmy = datetime.strptime(text[:10], "%Y-%m-%d")
                parsed_mdy = parsed_dmy
            except ValueError:
                pass
        if parsed_dmy is None:
            for date_format in formats[:4]:
                try:
                    parsed = datetime.strptime(text, date_format)
                    if "%d" in date_format.split("%m")[0]:
                        parsed_dmy = parsed
                    else:
                        parsed_mdy = parsed
                except ValueError:
                    continue
        if parsed_dmy is None and parsed_mdy is None:
            parts = text.casefold().split()
            if len(parts) == 3 and parts[1] in MONTHS:
                try:
                    parsed = datetime(int(parts[2]), MONTHS[parts[1]], int(parts[0]))
                    parsed_dmy = parsed
                    parsed_mdy = parsed
                except ValueError:
                    pass
        dmy_values.append(parsed_dmy)
        mdy_values.append(parsed_mdy)
    return dmy_values, mdy_values


def vectorized_text(values: pd.Series) -> pd.Series:
    return (
        values.astype("string").str.normalize("NFKD")
        .str.encode("ascii", errors="ignore").str.decode("ascii")
        .str.casefold().str.strip().str.replace(r"\s+", " ", regex=True)
    )


def scalar_text(values: pd.Series) -> list[str]:
    normalized: list[str] = []
    for value in values.astype(str):
        decomposed = unicodedata.normalize("NFKD", value)
        ascii_value = decomposed.encode("ascii", "ignore").decode("ascii")
        normalized.append(" ".join(ascii_value.casefold().strip().split()))
    return normalized


def vectorized_imputation(frame: pd.DataFrame) -> pd.Series:
    mode = frame.groupby("customer_id")["customer_name"].transform(
        lambda values: values.mode().iloc[0] if not values.mode().empty else pd.NA
    )
    return frame["customer_name"].fillna(mode)


def scalar_imputation(frame: pd.DataFrame) -> list[object]:
    modes = frame.groupby("customer_id")["customer_name"].agg(
        lambda values: values.mode().iloc[0] if not values.mode().empty else pd.NA
    ).to_dict()
    output: list[object] = []
    for customer_id, customer_name in zip(frame["customer_id"], frame["customer_name"], strict=True):
        output.append(modes.get(customer_id) if pd.isna(customer_name) else customer_name)
    return output


def measure(label: str, function, repeats: int = 3) -> tuple[str, float]:
    durations = []
    for _ in range(repeats):
        started = time.perf_counter()
        function()
        durations.append(time.perf_counter() - started)
    return label, median(durations)


def main() -> None:
    source = pd.read_csv(INPUT, dtype="string", keep_default_na=False)
    expanded = pd.concat([source] * 100, ignore_index=True)
    rows = len(expanded)
    date_input = expanded["shipment_date"]
    name_input = expanded["customer_name"].fillna(" ")
    imputation_input = expanded.copy()
    imputation_input["customer_name"] = imputation_input["customer_name"].mask(
        imputation_input["customer_name"].str.strip().eq("")
    )

    cases = [
        ("parse tanggal multi-format", lambda: vectorized_dates(date_input), lambda: scalar_dates(date_input)),
        ("standardisasi teks NFKD", lambda: vectorized_text(name_input), lambda: scalar_text(name_input)),
        ("imputasi nama per customer", lambda: vectorized_imputation(imputation_input), lambda: scalar_imputation(imputation_input)),
    ]
    lines = [
        "BENCHMARK VECTORIZATION MSC",
        f"Input: {len(source)} baris x {len(source.columns)} kolom; replikasi=100; benchmark_rows={rows:,}",
        "Scalar loop hanya dipakai sebagai pembanding benchmark, bukan implementasi ETL.",
        "Median dari tiga pengulangan; waktu detik.",
        "",
    ]
    for name, vectorized, scalar in cases:
        vector_label, vector_seconds = measure("vectorized", vectorized)
        scalar_label, scalar_seconds = measure("scalar loop", scalar)
        ratio = scalar_seconds / vector_seconds if vector_seconds else float("inf")
        lines.append(
            f"{name}: {vector_label}={vector_seconds:.6f}s; {scalar_label}={scalar_seconds:.6f}s; "
            f"speedup={ratio:.2f}x"
        )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
