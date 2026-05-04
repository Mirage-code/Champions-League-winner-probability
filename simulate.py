"""
UCL 2025/26 Monte Carlo Simulation
===================================
Portfolio project demonstrating:
  - SQLite database design & querying
  - Monte Carlo simulation in NumPy
  - Statistical analysis with pandas/scipy
  - Data visualisation with matplotlib/seaborn
  - Tableau-ready CSV exports
"""

import sqlite3
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec
import seaborn as sns
from pathlib import Path
import warnings

warnings.filterwarnings("ignore")

# ── Paths ──────────────────────────────────────────────────────────────────
ROOT    = Path("/home/claude/ucl_project")
DB_PATH = ROOT / "data" / "ucl.db"
CHARTS  = ROOT / "charts"
OUTPUT  = ROOT / "output"
SQL_DIR = ROOT / "sql"
DB_PATH.parent.mkdir(exist_ok=True)
CHARTS.mkdir(exist_ok=True)
OUTPUT.mkdir(exist_ok=True)

# ── Colour palette ──────────────────────────────────────────────────────────
TEAM_COLORS = {"PSG": "#003087", "BMU": "#DC052D", "ARS": "#EF0107", "ATM": "#CB3524"}
TEAM_NAMES  = {
    "PSG": "Paris Saint-Germain",
    "BMU": "Bayern Munich",
    "ARS": "Arsenal FC",
    "ATM": "Atletico Madrid",
}

ACCENT  = "#c8f04a"
BG      = "#0e0e16"
SURFACE = "#1a1a24"


# ─────────────────────────────────────────────────────────────────────────────
# 1.  DATABASE SETUP
# ─────────────────────────────────────────────────────────────────────────────

def init_db(conn: sqlite3.Connection) -> None:
    schema = (SQL_DIR / "01_schema.sql").read_text()
    conn.executescript(schema)
    conn.commit()
    print("✔  Database initialised and seeded")


def load_config(conn: sqlite3.Connection) -> dict:
    """Pull team data and odds from the DB into Python dicts."""
    teams = pd.read_sql("SELECT * FROM teams", conn).set_index("team_id").to_dict("index")
    odds  = pd.read_sql("SELECT * FROM odds", conn)
    legs  = pd.read_sql(
        "SELECT * FROM semifinal_legs WHERE leg = 1", conn
    )
    return {"teams": teams, "odds": odds, "legs": legs}


# ─────────────────────────────────────────────────────────────────────────────
# 2.  MONTE CARLO ENGINE (vectorised NumPy)
# ─────────────────────────────────────────────────────────────────────────────

def simulate(config: dict, n: int = 100_000, seed: int = 42) -> dict:
    """
    Run N vectorised tournament simulations.

    Returns wins, finalist counts, and finals pairings.
    """
    rng = np.random.default_rng(seed)
    teams  = config["teams"]
    odds   = config["odds"]

    # --- 2nd-leg odds -------------------------------------------------------
    def get_odds(sf_no):
        row = odds[odds["semifinal_no"] == sf_no].iloc[0]
        return row["home_win_prob"], row["draw_prob"], row["away_win_prob"]

    # SF1: BMU home vs PSG away (agg: BMU 4 – PSG 5)
    ph1, pd1, pa1 = get_odds(1)
    # SF2: ARS home vs ATM away (agg: ARS 1 – ATM 1)
    ph2, pd2, pa2 = get_odds(2)

    sf1_agg = {"home": 4, "away": 5}   # BMU 4, PSG 5
    sf2_agg = {"home": 1, "away": 1}   # ARS 1, ATM 1

    def sim_sf_vectorised(ph, pd_, pa, agg_home, agg_away, n_sims):
        """Vectorised 2nd-leg simulation → returns boolean array (home team won)."""
        # Random scoreline: goals drawn from Poisson(λ=1.3 per side)
        h_goals = rng.poisson(1.3, n_sims)
        a_goals = rng.poisson(1.3, n_sims)
        total_h = agg_home + h_goals
        total_a = agg_away + a_goals
        home_wins = total_h > total_a
        away_wins = total_a > total_h
        # Extra time / penalties – slight home advantage
        et        = ~home_wins & ~away_wins
        et_home   = rng.random(n_sims) < 0.52
        qualifier_is_home = home_wins | (et & et_home)
        return qualifier_is_home

    # SF1 qualifier (True → BMU, False → PSG)
    sf1_home_wins = sim_sf_vectorised(ph1, pd1, pa1,
                                      sf1_agg["home"], sf1_agg["away"], n)
    finalist1 = np.where(sf1_home_wins, "BMU", "PSG")

    # SF2 qualifier (True → ARS, False → ATM)
    sf2_home_wins = sim_sf_vectorised(ph2, pd2, pa2,
                                      sf2_agg["home"], sf2_agg["away"], n)
    finalist2 = np.where(sf2_home_wins, "ARS", "ATM")

    # Final: strength-based probability
    strength = {k: v["strength"] for k, v in teams.items()}
    s1 = np.array([strength[t] for t in finalist1])
    s2 = np.array([strength[t] for t in finalist2])
    p_f1_wins = s1 / (s1 + s2)
    f1_wins   = rng.random(n) < p_f1_wins
    winners   = np.where(f1_wins, finalist1, finalist2)

    # Compile results
    team_ids = list(TEAM_NAMES.keys())
    win_counts      = {t: int(np.sum(winners == t))    for t in team_ids}
    finalist_counts = {
        t: int(np.sum(finalist1 == t) + np.sum(finalist2 == t))
        for t in team_ids
    }

    # Finals pairings
    pairings = {}
    for f1, f2 in zip(finalist1, finalist2):
        key = tuple(sorted([f1, f2]))
        pairings[key] = pairings.get(key, 0) + 1

    return {
        "n":               n,
        "win_counts":      win_counts,
        "finalist_counts": finalist_counts,
        "pairings":        pairings,
        "finalist1":       finalist1,
        "finalist2":       finalist2,
        "winners":         winners,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 3.  STORE RESULTS IN DATABASE
# ─────────────────────────────────────────────────────────────────────────────

def store_results(conn: sqlite3.Connection, results: dict) -> int:
    n = results["n"]
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO simulation_runs (n_simulations) VALUES (?)", (n,)
    )
    run_id = cur.lastrowid

    for team_id in results["win_counts"]:
        cur.execute(
            """INSERT INTO simulation_results
               (run_id, team_id, win_count, win_probability,
                finalist_count, finalist_prob)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                run_id, team_id,
                results["win_counts"][team_id],
                results["win_counts"][team_id] / n,
                results["finalist_counts"][team_id],
                results["finalist_counts"][team_id] / n,
            ),
        )

    for (ta, tb), count in results["pairings"].items():
        cur.execute(
            """INSERT INTO finals_pairings
               (run_id, team_a_id, team_b_id, pairing_count, pairing_prob)
               VALUES (?, ?, ?, ?, ?)""",
            (run_id, ta, tb, count, count / n),
        )

    conn.commit()
    print(f"✔  Stored run #{run_id} ({n:,} simulations) in DB")
    return run_id


# ─────────────────────────────────────────────────────────────────────────────
# 4.  SQL ANALYSIS → DATAFRAMES
# ─────────────────────────────────────────────────────────────────────────────

def run_analysis_queries(conn: sqlite3.Connection) -> dict:
    queries = {
        "win_summary": """
            SELECT t.full_name, t.country, t.league, t.strength,
                   ROUND(sr.win_probability*100,2) AS win_pct,
                   ROUND(sr.finalist_prob*100,2)   AS finalist_pct,
                   RANK() OVER (ORDER BY sr.win_probability DESC) AS rank
            FROM simulation_results sr
            JOIN teams t ON sr.team_id = t.team_id
            WHERE sr.run_id = (SELECT MAX(run_id) FROM simulation_runs)
            ORDER BY win_pct DESC
        """,
        "leg1_results": """
            SELECT sf.semifinal_no,
                   ht.full_name AS home_team, at.full_name AS away_team,
                   sf.home_goals, sf.away_goals,
                   ABS(sf.home_goals - sf.away_goals) AS goal_diff,
                   sf.venue
            FROM semifinal_legs sf
            JOIN teams ht ON sf.home_team_id = ht.team_id
            JOIN teams at ON sf.away_team_id = at.team_id
            WHERE sf.leg = 1
        """,
        "pairings": """
            SELECT ta.full_name AS team_a, tb.full_name AS team_b,
                   fp.pairing_count,
                   ROUND(fp.pairing_prob*100,1) AS probability_pct
            FROM finals_pairings fp
            JOIN teams ta ON fp.team_a_id = ta.team_id
            JOIN teams tb ON fp.team_b_id = tb.team_id
            WHERE fp.run_id = (SELECT MAX(run_id) FROM simulation_runs)
            ORDER BY fp.pairing_prob DESC
        """,
        "strength_vs_sim": """
            SELECT t.full_name,
                   t.strength,
                   ROUND(sr.win_probability*100,2) AS win_pct,
                   ROUND((sr.win_probability - t.strength/2.0)*100,2) AS delta
            FROM simulation_results sr
            JOIN teams t ON sr.team_id = t.team_id
            WHERE sr.run_id = (SELECT MAX(run_id) FROM simulation_runs)
        """,
    }
    dfs = {}
    for key, sql in queries.items():
        dfs[key] = pd.read_sql(sql, conn)
    return dfs


# ─────────────────────────────────────────────────────────────────────────────
# 5.  STATISTICAL ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────

def statistical_analysis(results: dict) -> pd.DataFrame:
    n = results["n"]
    rows = []
    for t in TEAM_NAMES:
        k  = results["win_counts"][t]
        p  = k / n
        se = np.sqrt(p * (1 - p) / n)
        ci_lo, ci_hi = stats.binom.interval(0.95, n, p)
        rows.append({
            "team":        TEAM_NAMES[t],
            "wins":        k,
            "win_pct":     round(p * 100, 2),
            "std_error":   round(se * 100, 4),
            "ci_95_lo":    round(ci_lo / n * 100, 2),
            "ci_95_hi":    round(ci_hi / n * 100, 2),
            "margin":      round(se * 1.96 * 100, 3),
        })
    df = pd.DataFrame(rows).sort_values("win_pct", ascending=False).reset_index(drop=True)
    df.index += 1
    return df


def convergence_analysis(config: dict, max_n: int = 100_000) -> pd.DataFrame:
    """Show how win probability stabilises as N increases (Law of Large Numbers)."""
    checkpoints = [100, 500, 1_000, 2_500, 5_000, 10_000, 25_000, 50_000, max_n]
    rows = []
    for n in checkpoints:
        r = simulate(config, n=n, seed=None)
        for t in TEAM_NAMES:
            rows.append({
                "n":       n,
                "team":    TEAM_NAMES[t],
                "team_id": t,
                "win_pct": r["win_counts"][t] / n * 100,
            })
    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────────────────────────
# 6.  VISUALISATIONS  (publication-quality matplotlib / seaborn)
# ─────────────────────────────────────────────────────────────────────────────

def set_style():
    plt.rcParams.update({
        "figure.facecolor":  BG,
        "axes.facecolor":    SURFACE,
        "axes.edgecolor":    "#333345",
        "axes.labelcolor":   "#aaaacc",
        "xtick.color":       "#7a7a96",
        "ytick.color":       "#7a7a96",
        "text.color":        "#e0e0f0",
        "grid.color":        "#222233",
        "grid.linewidth":    0.6,
        "font.family":       "monospace",
        "axes.titlepad":     12,
        "axes.titlesize":    12,
        "axes.titleweight":  "bold",
    })


def plot_win_probabilities(results: dict, stat_df: pd.DataFrame):
    set_style()
    fig, ax = plt.subplots(figsize=(9, 5))
    fig.patch.set_facecolor(BG)

    teams_sorted = stat_df["team"].tolist()
    ids_sorted   = [k for k, v in TEAM_NAMES.items() if v in teams_sorted]
    ids_sorted   = sorted(TEAM_NAMES.keys(),
                          key=lambda k: stat_df[stat_df["team"]==TEAM_NAMES[k]]["win_pct"].values[0],
                          reverse=True)
    names   = [TEAM_NAMES[t] for t in ids_sorted]
    pcts    = [stat_df[stat_df["team"]==TEAM_NAMES[t]]["win_pct"].values[0] for t in ids_sorted]
    margins = [stat_df[stat_df["team"]==TEAM_NAMES[t]]["margin"].values[0]  for t in ids_sorted]
    colors  = [TEAM_COLORS[t] for t in ids_sorted]

    bars = ax.barh(names, pcts, color=colors, alpha=0.85, height=0.55, zorder=3)
    ax.errorbar(pcts, names, xerr=margins, fmt="none", color="white",
                alpha=0.6, capsize=5, lw=1.5, zorder=4)

    for bar, pct in zip(bars, pcts):
        ax.text(pct + 0.6, bar.get_y() + bar.get_height()/2,
                f"{pct:.1f}%", va="center", ha="left",
                fontsize=11, color="white", fontweight="bold")

    ax.set_xlabel("Win Probability (%)", labelpad=10)
    ax.set_title("UCL 2025/26 — Winner Probability\n(Monte Carlo, N=100,000 · 95% CI shown)",
                 color="white", fontsize=13)
    ax.axvline(25, color="#333345", lw=1, ls="--", alpha=0.5, zorder=1)
    ax.set_xlim(0, max(pcts) * 1.3)
    ax.grid(axis="x", zorder=0)
    ax.invert_yaxis()
    plt.tight_layout()
    path = CHARTS / "01_win_probabilities.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 Saved: {path.name}")


def plot_convergence(conv_df: pd.DataFrame):
    set_style()
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.patch.set_facecolor(BG)

    for tid, tname in TEAM_NAMES.items():
        sub = conv_df[conv_df["team_id"] == tid]
        ax.plot(sub["n"], sub["win_pct"],
                color=TEAM_COLORS[tid], lw=2.2, marker="o",
                markersize=4, label=tname, zorder=3)

    ax.set_xscale("log")
    ax.set_xlabel("Number of Simulations (log scale)", labelpad=10)
    ax.set_ylabel("Win Probability (%)", labelpad=10)
    ax.set_title("Convergence Analysis — Law of Large Numbers\n"
                 "Win probabilities stabilise as N increases",
                 color="white", fontsize=13)
    ax.legend(framealpha=0.2, edgecolor="#333345", facecolor=SURFACE)
    ax.grid(True, alpha=0.4, zorder=0)
    plt.tight_layout()
    path = CHARTS / "02_convergence.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 Saved: {path.name}")


def plot_finals_pairings(results: dict):
    set_style()
    n = results["n"]
    pairings = results["pairings"]
    labels = [f"{TEAM_NAMES[a].split()[-1]}\nvs\n{TEAM_NAMES[b].split()[-1]}"
              for (a, b) in pairings]
    values = [v / n * 100 for v in pairings.values()]
    sorted_pairs = sorted(zip(values, labels), reverse=True)
    values, labels = zip(*sorted_pairs)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    fig.patch.set_facecolor(BG)
    colors = [ACCENT, "#4af0c8", "#7a8fff", "#ffb347"]
    bars = ax.bar(labels, values, color=colors[:len(labels)],
                  alpha=0.85, width=0.5, zorder=3)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                f"{val:.1f}%", ha="center", va="bottom",
                fontsize=11, color="white", fontweight="bold")
    ax.set_ylabel("Probability (%)", labelpad=10)
    ax.set_title("Final Match Pairings — Simulated Frequency",
                 color="white", fontsize=13)
    ax.grid(axis="y", alpha=0.4, zorder=0)
    plt.tight_layout()
    path = CHARTS / "03_finals_pairings.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 Saved: {path.name}")


def plot_strength_vs_sim(df: pd.DataFrame):
    set_style()
    fig, ax = plt.subplots(figsize=(7, 5))
    fig.patch.set_facecolor(BG)

    for _, row in df.iterrows():
        tid = [k for k, v in TEAM_NAMES.items() if v == row["full_name"]][0]
        ax.scatter(row["strength"], row["win_pct"],
                   color=TEAM_COLORS[tid], s=200, zorder=4)
        ax.annotate(row["full_name"].split()[-1],
                    (row["strength"], row["win_pct"]),
                    xytext=(6, 6), textcoords="offset points",
                    color="white", fontsize=9)

    # regression line
    x = df["strength"].values
    y = df["win_pct"].values
    m, b, r, p, _ = stats.linregress(x, y)
    xline = np.linspace(x.min() - 0.02, x.max() + 0.02, 100)
    ax.plot(xline, m * xline + b, color=ACCENT, lw=1.5, ls="--",
            alpha=0.7, label=f"r={r:.2f}")

    ax.set_xlabel("UCL Strength Rating", labelpad=10)
    ax.set_ylabel("Simulated Win Probability (%)", labelpad=10)
    ax.set_title("Strength Rating vs Simulated Win Probability\n(Pearson correlation)",
                 color="white", fontsize=13)
    ax.legend(framealpha=0.2, edgecolor="#333345", facecolor=SURFACE)
    ax.grid(True, alpha=0.4, zorder=0)
    plt.tight_layout()
    path = CHARTS / "04_strength_vs_sim.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 Saved: {path.name}")


def plot_distribution_sample(results: dict):
    """Histogram of winner distribution across simulations."""
    set_style()
    winners = results["winners"]
    n = results["n"]

    fig, axes = plt.subplots(1, 4, figsize=(12, 4), sharey=False)
    fig.patch.set_facecolor(BG)
    fig.suptitle("Winner Distribution — Each team's simulation win frequency",
                 color="white", fontsize=12, y=1.02)

    for ax, (tid, tname) in zip(axes, TEAM_NAMES.items()):
        mask  = winners == tid
        count = mask.sum()
        pct   = count / n * 100

        # bar chart of win/no-win
        ax.bar(["Win", "No Win"], [count, n - count],
               color=[TEAM_COLORS[tid], "#333345"], alpha=0.85, width=0.6)
        ax.set_title(tname.split()[-1], color=TEAM_COLORS[tid], fontsize=10)
        ax.set_ylabel("Simulations" if ax == axes[0] else "")
        ax.text(0.5, 0.88, f"{pct:.1f}%", transform=ax.transAxes,
                ha="center", color="white", fontsize=14, fontweight="bold")
        ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    path = CHARTS / "05_winner_distribution.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 Saved: {path.name}")


# ─────────────────────────────────────────────────────────────────────────────
# 7.  TABLEAU-READY CSV EXPORTS
# ─────────────────────────────────────────────────────────────────────────────

def export_for_tableau(results: dict, stat_df: pd.DataFrame,
                       conv_df: pd.DataFrame, dfs: dict):
    # 1. Main results
    stat_df.to_csv(OUTPUT / "tableau_win_probabilities.csv", index=False)

    # 2. Convergence data (for line chart in Tableau)
    conv_df.to_csv(OUTPUT / "tableau_convergence.csv", index=False)

    # 3. Finals pairings
    pairs = []
    for (a, b), count in results["pairings"].items():
        pairs.append({
            "team_a": TEAM_NAMES[a], "team_b": TEAM_NAMES[b],
            "team_a_id": a, "team_b_id": b,
            "count": count, "probability_pct": round(count / results["n"] * 100, 2)
        })
    pd.DataFrame(pairs).sort_values("probability_pct", ascending=False).to_csv(
        OUTPUT / "tableau_finals_pairings.csv", index=False
    )

    # 4. Full simulation metadata
    meta = {
        "n_simulations": results["n"],
        "export_date": pd.Timestamp.now().isoformat(),
        "model": "Monte Carlo v1.0",
        "data_source": "UCL live odds + aggregate results May 2026",
    }
    pd.DataFrame([meta]).to_csv(OUTPUT / "tableau_run_metadata.csv", index=False)

    # 5. SQL query output
    dfs["win_summary"].to_csv(OUTPUT / "sql_win_summary.csv", index=False)
    dfs["pairings"].to_csv(OUTPUT / "sql_finals_pairings.csv", index=False)

    print(f"  📁 Exported {len(list(OUTPUT.iterdir()))} CSV files to output/")


# ─────────────────────────────────────────────────────────────────────────────
# 8.  PRINT REPORT
# ─────────────────────────────────────────────────────────────────────────────

def print_report(stat_df: pd.DataFrame, dfs: dict):
    sep = "─" * 65
    print(f"\n{'═'*65}")
    print("  UCL 2025/26 — MONTE CARLO ANALYSIS REPORT")
    print(f"{'═'*65}\n")

    print("  SEMI-FINAL 1ST LEG RESULTS")
    print(sep)
    print(dfs["leg1_results"].to_string(index=False))
    print()

    print("  WIN PROBABILITY SUMMARY  (N=100,000 simulations)")
    print(sep)
    print(stat_df.to_string(index=True))
    print()

    print("  FINALS PAIRINGS")
    print(sep)
    print(dfs["pairings"].to_string(index=False))
    print()

    print("  STRENGTH vs SIM DELTA")
    print(sep)
    print(dfs["strength_vs_sim"].to_string(index=False))
    print(f"\n{'═'*65}\n")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🔵 UCL Monte Carlo Portfolio Project — Starting\n")

    # 1. Database
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    init_db(conn)
    config = load_config(conn)

    # 2. Simulate
    print("🎲 Running 100,000 simulations...")
    results = simulate(config, n=100_000, seed=42)
    run_id  = store_results(conn, results)

    # 3. SQL analysis
    print("🔍 Running SQL analysis queries...")
    dfs = run_analysis_queries(conn)
    conn.close()

    # 4. Statistical analysis
    stat_df = statistical_analysis(results)

    # 5. Convergence
    print("📈 Running convergence analysis...")
    conn2   = sqlite3.connect(DB_PATH)
    init_db(conn2)
    config2 = load_config(conn2)
    conv_df = convergence_analysis(config2)
    conn2.close()

    # 6. Visualisations
    print("🎨 Generating charts...")
    plot_win_probabilities(results, stat_df)
    plot_convergence(conv_df)
    plot_finals_pairings(results)
    plot_strength_vs_sim(dfs["strength_vs_sim"])
    plot_distribution_sample(results)

    # 7. Exports
    print("📤 Exporting Tableau-ready CSVs...")
    export_for_tableau(results, stat_df, conv_df, dfs)

    # 8. Report
    print_report(stat_df, dfs)
    print("✅ Done! Charts → ucl_project/charts/  |  CSVs → ucl_project/output/\n")
