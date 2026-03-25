"""Heatmap visualisation for topology x scenario metric matrices."""

from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def plot_metric_heatmap(data: pd.DataFrame, output_path: str) -> None:
    """Render a heatmap of a topology-by-scenario metric matrix.

    Args:
        data: DataFrame whose **index** represents topologies (rows) and
              whose **columns** represent scenarios.  Cell values are the
              metric of interest (e.g. RTO, TPS, latency).  Example::

                              baseline  stress  failover
                  ms-ring        12.3    45.6     8.1
                  ms-triangle    11.0    42.1     7.5
                  mm-ring        10.5    39.8     6.9
                  mm-triangle     9.8    38.2     6.2

        output_path: File path for the saved figure (PNG/PDF/SVG).
    """
    sns.set_theme(style="white", font_scale=1.15)
    plt.rcParams.update({
        "figure.figsize": (10, 6),
        "figure.dpi": 150,
        "savefig.bbox": "tight",
    })

    fig, ax = plt.subplots()

    sns.heatmap(
        data.astype(float),
        annot=True,
        fmt=".2f",
        cmap="YlOrRd",
        linewidths=0.8,
        linecolor="white",
        cbar_kws={"label": "Metric Value"},
        ax=ax,
    )

    ax.set_title("Metric Heatmap — Topology x Scenario", fontweight="bold")
    ax.set_ylabel("Topology")
    ax.set_xlabel("Scenario")
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)

    fig.savefig(output_path)
    plt.close(fig)
