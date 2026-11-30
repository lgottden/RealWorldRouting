import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

root = Path(__file__).resolve().parent.parent

PALETTE = {
    "Dijkstra": "#4C72B0",
    "Bidirectional Dijkstra": "#DD8452",
    "A*": "#55A868",
    "ALT": "#C44E52",
}

BUCKET_ORDER = ["short", "medium", "long"]
BUCKET_LABELS = ["Short (< 2 km)", "Medium (2-6 km)", "Long (≥ 6 km)"]

def plot_metric_comparison(summary_df, median_col, p95_col, ylabel, title_prefix, filename):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=False)
    sns.set_style("whitegrid")

    panels = [
        (axes[0], median_col, f"Median {title_prefix}"),
        (axes[1], p95_col, f"95th-Percentile {title_prefix}"),
    ]

    for ax, col, subtitle in panels:
        sns.barplot(
            data=summary_df,
            x="bucket",
            y=col,
            hue="algorithm",
            order=BUCKET_ORDER,
            palette=PALETTE,
            ax=ax,
        )

        ax.set_title(subtitle, fontsize=12, fontweight="bold")
        ax.set_xlabel("Trip Distance Category", fontsize=10)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.set_xticks(range(len(BUCKET_LABELS)))
        ax.set_xticklabels(BUCKET_LABELS)
        ax.legend(title="Algorithm", frameon=True)

        for container in ax.containers:
            ax.bar_label(container, fmt="%.1f", fontsize=8, padding=2)

    plt.tight_layout()
    plt.savefig(f"{root}/report/figures/{filename}", dpi=300)
    plt.close(fig)

def plot_scaling_scatter(raw_df, filename="scaling_vertices_vs_distance.png"):
    fig, ax = plt.subplots(figsize=(9, 5.5))
    sns.set_style("whitegrid")

    plot_df = raw_df.copy()
    plot_df["route_distance_km"] = plot_df["route_distance_m"] / 1000.0

    if len(plot_df) > 1500:
        plot_df = pd.concat(
            [g.sample(min(len(g), 300), random_state=42) for _, g in plot_df.groupby("algorithm")],
            ignore_index=True
        )

    sns.scatterplot(
        data=plot_df,
        x="route_distance_km",
        y="vertices_expanded",
        hue="algorithm",
        palette=PALETTE,
        alpha=0.55,
        s=28,
        ax=ax,
    )

    ax.set_title("Search Space Scaling: Route Distance vs. Vertices Expanded", fontsize=12, fontweight="bold")
    ax.set_xlabel("Shortest-Path Route Distance (km)", fontsize=10)
    ax.set_ylabel("Vertices Expanded", fontsize=10)
    ax.legend(title="Algorithm", frameon=True)

    plt.tight_layout()
    plt.savefig(f"{root}/report/figures/{filename}", dpi=300)
    plt.close(fig)

def main():
    raw_df = pd.read_csv(f"{root}/experiments/raw_benchmark_results.csv")
    summary_df = pd.read_csv(f"{root}/experiments/summary_benchmark_results.csv")

    plot_metric_comparison(
        summary_df=summary_df,
        median_col="median_time_ms",
        p95_col="p95_time_ms",
        ylabel="Execution Time (ms)",
        title_prefix="Backend Execution Time",
        filename="execution_time_comparison.png",
    )

    plot_metric_comparison(
        summary_df=summary_df,
        median_col="median_vertices",
        p95_col="p95_vertices",
        ylabel="Vertices Expanded",
        title_prefix="Vertices Expanded",
        filename="vertices_expanded_comparison.png",
    )

    plot_scaling_scatter(raw_df)

if __name__ == "__main__":
    main()
