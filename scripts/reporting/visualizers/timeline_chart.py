"""Timeline chart for failover events with error-spike overlay."""

from typing import Any

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import seaborn as sns


def plot_failover_timeline(data: dict[str, Any], output_path: str) -> None:
    """Plot a failover event time series with an error-spike overlay.

    Args:
        data: Dictionary with the following keys:

            - ``timestamps``: list/array of datetime or epoch values for
              the main metric series (e.g. replication lag or latency).
            - ``values``: corresponding metric values.
            - ``metric_label``: y-axis label for the main series
              (default ``"Replication Lag (s)"``).
            - ``inject_time``: epoch or datetime marking failure injection
              (optional).
            - ``recovery_time``: epoch or datetime marking recovery
              (optional).
            - ``error_timestamps``: list/array of datetime for error
              events (optional).
            - ``error_values``: corresponding error counts/rates
              (optional).
            - ``title``: chart title (optional).
        output_path: File path for the saved figure.
    """
    sns.set_theme(style="whitegrid", palette="muted", font_scale=1.1)
    plt.rcParams.update({
        "figure.figsize": (14, 6),
        "figure.dpi": 150,
        "savefig.bbox": "tight",
    })

    fig, ax1 = plt.subplots()

    # -- Main metric series ---------------------------------------------
    timestamps = pd.to_datetime(data["timestamps"], utc=True)
    values = np.asarray(data["values"], dtype=float)
    metric_label = data.get("metric_label", "Replication Lag (s)")

    ax1.plot(timestamps, values, color="steelblue", linewidth=1.5, label=metric_label)
    ax1.set_ylabel(metric_label, color="steelblue")
    ax1.tick_params(axis="y", labelcolor="steelblue")
    ax1.set_xlabel("Time")

    # -- Error overlay on secondary axis ---------------------------------
    if "error_timestamps" in data and "error_values" in data:
        ax2 = ax1.twinx()
        err_ts = pd.to_datetime(data["error_timestamps"], utc=True)
        err_vals = np.asarray(data["error_values"], dtype=float)
        ax2.fill_between(err_ts, err_vals, alpha=0.3, color="tomato", label="Errors")
        ax2.set_ylabel("Error Rate", color="tomato")
        ax2.tick_params(axis="y", labelcolor="tomato")

    # -- Vertical markers for inject / recovery --------------------------
    if "inject_time" in data and data["inject_time"] is not None:
        inject_dt = pd.to_datetime(data["inject_time"], utc=True)
        ax1.axvline(inject_dt, color="red", linestyle="--", linewidth=1.2, label="Failure Injected")

    if "recovery_time" in data and data["recovery_time"] is not None:
        recovery_dt = pd.to_datetime(data["recovery_time"], utc=True)
        ax1.axvline(recovery_dt, color="green", linestyle="--", linewidth=1.2, label="Recovery Detected")

    # -- Formatting ------------------------------------------------------
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    fig.autofmt_xdate(rotation=30)
    ax1.set_title(data.get("title", "Failover Timeline"))
    ax1.legend(loc="upper left")

    fig.savefig(output_path)
    plt.close(fig)
