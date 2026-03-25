"""Topology comparison charts for HA-Cluster benchmarking results."""

from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns


def _apply_style() -> None:
    """Apply a consistent professional chart style."""
    sns.set_theme(style="whitegrid", palette="muted", font_scale=1.1)
    plt.rcParams.update({
        "figure.figsize": (12, 6),
        "figure.dpi": 150,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.3,
        "axes.titleweight": "bold",
    })


def plot_rto_comparison(data: dict[str, Any], output_path: str) -> None:
    """Generate a grouped bar chart comparing RTO across topologies.

    Args:
        data: Dictionary mapping topology name to RTO statistics dict.
              Each value must contain at least ``rto_seconds``; optionally
              ``rto_min`` and ``rto_max`` for error bars.
        output_path: File path for the saved figure (PNG/PDF/SVG).
    """
    _apply_style()
    fig, ax = plt.subplots()

    topologies = list(data.keys())
    rto_values = [d.get("rto_seconds", 0) or 0 for d in data.values()]
    rto_min = [d.get("rto_min", 0) or 0 for d in data.values()]
    rto_max = [d.get("rto_max", 0) or 0 for d in data.values()]

    # Error bars: distance from the mean
    yerr_lower = [v - mn for v, mn in zip(rto_values, rto_min)]
    yerr_upper = [mx - v for v, mx in zip(rto_values, rto_max)]

    colors = sns.color_palette("muted", len(topologies))
    x = np.arange(len(topologies))
    bars = ax.bar(
        x,
        rto_values,
        yerr=[yerr_lower, yerr_upper],
        capsize=5,
        color=colors,
        edgecolor="black",
        linewidth=0.5,
    )

    # Value labels on bars
    for bar, val in zip(bars, rto_values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.3,
            f"{val:.1f}s",
            ha="center",
            va="bottom",
            fontweight="bold",
            fontsize=10,
        )

    ax.set_xticks(x)
    ax.set_xticklabels(topologies, rotation=15, ha="right")
    ax.set_ylabel("RTO (seconds)")
    ax.set_title("Recovery Time Objective — Topology Comparison")
    ax.set_ylim(bottom=0)

    fig.savefig(output_path)
    plt.close(fig)


def plot_throughput_comparison(data: dict[str, Any], output_path: str) -> None:
    """Generate side-by-side bars comparing throughput (TPS) per topology.

    Args:
        data: Dictionary mapping topology name to a dict with ``tps`` key.
        output_path: File path for the saved figure.
    """
    _apply_style()
    fig, ax = plt.subplots()

    topologies = list(data.keys())
    tps_values = [d.get("tps", 0) for d in data.values()]

    colors = sns.color_palette("deep", len(topologies))
    x = np.arange(len(topologies))
    bars = ax.bar(x, tps_values, color=colors, edgecolor="black", linewidth=0.5)

    for bar, val in zip(bars, tps_values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.5,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontweight="bold",
            fontsize=10,
        )

    ax.set_xticks(x)
    ax.set_xticklabels(topologies, rotation=15, ha="right")
    ax.set_ylabel("Transactions per Second (TPS)")
    ax.set_title("Throughput — Topology Comparison")
    ax.set_ylim(bottom=0)

    fig.savefig(output_path)
    plt.close(fig)


def plot_latency_comparison(data: dict[str, Any], output_path: str) -> None:
    """Generate grouped bars for p50 / p95 / p99 latency per topology.

    Args:
        data: Dictionary mapping topology name to a dict with keys
              ``p50``, ``p95``, ``p99`` (in milliseconds).
        output_path: File path for the saved figure.
    """
    _apply_style()
    fig, ax = plt.subplots()

    topologies = list(data.keys())
    percentiles = ["p50", "p95", "p99"]
    n_groups = len(topologies)
    n_bars = len(percentiles)
    bar_width = 0.25
    x = np.arange(n_groups)

    palette = sns.color_palette("Set2", n_bars)

    for i, pct in enumerate(percentiles):
        values = [d.get(pct, 0) for d in data.values()]
        offset = (i - n_bars / 2 + 0.5) * bar_width
        bars = ax.bar(
            x + offset,
            values,
            width=bar_width,
            label=pct.upper(),
            color=palette[i],
            edgecolor="black",
            linewidth=0.5,
        )
        for bar, val in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.2,
                f"{val:.0f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(topologies, rotation=15, ha="right")
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Request Latency Percentiles — Topology Comparison")
    ax.legend(title="Percentile")
    ax.set_ylim(bottom=0)

    fig.savefig(output_path)
    plt.close(fig)
