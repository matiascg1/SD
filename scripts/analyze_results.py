import os
import sqlite3
import pandas as pd
import numpy as np

DB_PATH = os.getenv("SQLITE_PATH", "data/results.sqlite3")
OUT_DIR = os.getenv("OUT_DIR", "reports")

os.makedirs(OUT_DIR, exist_ok=True)

def read_df():
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM query_results", con)
    con.close()
    return df

def main():
    df = read_df()
    if df.empty:
        print("No hay datos en query_results.")
        return

    # Throughput por minuto (usando t_quality_end como 'finalización')
    t = pd.to_datetime(df['t_quality_end'], errors='coerce', utc=True).dropna()
    if not t.empty:
        per_min = t.dt.floor('min').value_counts().sort_index()
        throughput = per_min.rename('count').to_frame()
        throughput.to_csv(os.path.join(OUT_DIR, "throughput_per_min.csv"), index_label='minute')
    else:
        throughput = None

    # Latencias (ms)
    for col in ['lat_llm_ms', 'lat_quality_ms', 'lat_e2e_ms']:
        if col in df.columns:
            s = pd.to_numeric(df[col], errors='coerce').dropna()
            if not s.empty:
                stats = {
                    'count': int(s.count()),
                    'mean': float(s.mean()),
                    'p50': float(s.quantile(0.5)),
                    'p90': float(s.quantile(0.90)),
                    'p99': float(s.quantile(0.99)),
                    'max': float(s.max())
                }
                pd.Series(stats).to_csv(os.path.join(OUT_DIR, f"stats_{col}.csv"))

    # Aceptación por attempt
    df['accepted'] = (df['decision'] == 'accept').astype(int)
    acc_by_attempt = df.groupby('attempt_no')['accepted'].mean().rename('accept_rate')
    acc_by_attempt.to_csv(os.path.join(OUT_DIR, "accept_rate_by_attempt.csv"))

    # Score por attempt
    if 'quality_score' in df.columns:
        score_by_attempt = df.groupby('attempt_no')['quality_score'].mean().rename('avg_quality_score')
        score_by_attempt.to_csv(os.path.join(OUT_DIR, "avg_quality_score_by_attempt.csv"))

    # Resumen principal
    summary = {
        'total_rows': int(len(df)),
        'accept_total': int(df['accepted'].sum()),
        'accept_rate': float(df['accepted'].mean())
    }
    pd.Series(summary).to_csv(os.path.join(OUT_DIR, "summary.csv"))
    print("OK -> reports/*.csv generados")

if __name__ == "__main__":
    main()
