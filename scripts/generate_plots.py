import os
import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

DB_PATH = os.getenv("SQLITE_PATH", "data/results.sqlite3")
OUT_DIR = os.getenv("OUT_DIR", "reports")

os.makedirs(OUT_DIR, exist_ok=True)

def read_df():
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM query_results", con)
    con.close()
    return df

def fig_quality_hist(df):
    if 'quality_score' not in df.columns: return
    s = pd.to_numeric(df['quality_score'], errors='coerce').dropna()
    if s.empty: return
    plt.figure()
    plt.hist(s, bins=20)
    plt.title("Distribución de Quality Score")
    plt.xlabel("quality_score")
    plt.ylabel("frecuencia")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "hist_quality_score.png"))
    plt.close()

def fig_latency_box(df):
    if 'lat_e2e_ms' not in df.columns: return
    s = pd.to_numeric(df['lat_e2e_ms'], errors='coerce').dropna()
    if s.empty: return
    plt.figure()
    plt.boxplot(s)
    plt.title("Latencia End-to-End (ms)")
    plt.ylabel("ms")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "box_lat_e2e.png"))
    plt.close()

def fig_accept_by_attempt(df):
    df['accepted'] = (df['decision'] == 'accept').astype(int)
    g = df.groupby('attempt_no')['accepted'].mean()
    if g.empty: return
    x = g.index.values
    y = g.values
    plt.figure()
    plt.plot(x, y, marker='o')
    plt.title("Tasa de aceptación por intento")
    plt.xlabel("attempt_no")
    plt.ylabel("accept_rate")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "accept_rate_by_attempt.png"))
    plt.close()

def main():
    df = read_df()
    if df.empty:
        print("No hay datos en query_results.")
        return
    fig_quality_hist(df)
    fig_latency_box(df)
    fig_accept_by_attempt(df)
    print("OK -> reports/*.png generados")

if __name__ == "__main__":
    main()
