import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

df = pd.read_csv("data/wifi_raw_samples.csv")
df["x"] = pd.to_numeric(df["x"], errors="coerce")
df["y"] = pd.to_numeric(df["y"], errors="coerce")
df["rssi_dbm"] = pd.to_numeric(df["rssi_dbm"], errors="coerce")

points_df = (
    df.dropna(subset=["x", "y", "rssi_dbm"])
    .groupby(["point_id", "x", "y", "bssid", "band", "channel"], as_index=False)
    .agg(
        rssi_mean=("rssi_mean" if "rssi_mean" in df else "rssi_dbm", "mean"),
        rssi_median=("rssi_dbm", "median"),
        rssi_std=("rssi_dbm", "std"),
        n_samples=("rssi_dbm", "count"),
    )
)
points_df["rssi_std"] = points_df["rssi_std"].fillna(0.0)
points_df.to_csv("wifi_survey_points.csv", index=False)
print(points_df.head())

# --- Visual Representation ---
if len(points_df) >= 2:
  x_vals = points_df["x"].to_numpy()
  y_vals = points_df["y"].to_numpy()
  z_vals = points_df["rssi_mean"].to_numpy()

  pad_x = max(0.5, 0.1 * (x_vals.max() - x_vals.min()))
  pad_y = max(0.5, 0.1 * (y_vals.max() - y_vals.min()))
  gx, gy = np.meshgrid(
      np.linspace(x_vals.min() - pad_x, x_vals.max() + pad_x, 120),
      np.linspace(y_vals.min() - pad_y, y_vals.max() + pad_y, 120),
  )

  # Try cubic/linear SciPy griddata first; fall back to IDW if unavailable or collinear
  grid_z = None
  try:
    from scipy.interpolate import griddata

    grid_z = griddata((x_vals, y_vals), z_vals, (gx, gy), method="cubic")
    if np.isnan(grid_z).all():
      grid_z = griddata((x_vals, y_vals), z_vals, (gx, gy), method="linear")
  except ImportError:
    grid_z = None

  if grid_z is None or np.isnan(grid_z).all():
    # Inverse Distance Weighting (IDW, power=2) fallback
    dx = gx[..., None] - x_vals
    dy = gy[..., None] - y_vals
    dist = np.sqrt(dx**2 + dy**2)
    weights = np.where(dist == 0, 1e12, 1.0 / (np.maximum(dist, 1e-6) ** 2))
    grid_z = np.sum(weights * z_vals, axis=-1) / np.sum(weights, axis=-1)

  fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), sharex=True, sharey=True)

  # 1. Interpolated RSSI Heatmap
  im = axes[0].pcolormesh(gx, gy, grid_z, shading="auto", cmap="RdYlGn")
  axes[0].scatter(
      x_vals, y_vals, c="black", s=45, zorder=4, label="Survey Points"
  )
  for _, row in points_df.iterrows():
    axes[0].annotate(
        f"{row['point_id']}\n({row['rssi_mean']:.1f})",
        (row["x"], row["y"]),
        textcoords="offset points",
        xytext=(0, 7),
        ha="center",
        fontsize=8,
        bbox=dict(
            boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.75
        ),
    )
  axes[0].set_title("Interpolated RSSI Heatmap (dBm)")
  axes[0].set_xlabel("x (m)")
  axes[0].set_ylabel("y (m)")
  axes[0].set_aspect("equal", adjustable="box")
  axes[0].grid(True, linestyle="--", alpha=0.35)
  cbar = fig.colorbar(im, ax=axes[0])
  cbar.set_label("Mean RSSI (dBm)")

  # 2. Sampled Points & Temporal Jitter (std)
  sizes = 60 + points_df["rssi_std"].to_numpy() * 80
  sc = axes[1].scatter(
      x_vals,
      y_vals,
      c=z_vals,
      s=sizes,
      cmap="RdYlGn",
      edgecolors="black",
      linewidths=0.8,
      zorder=4,
  )
  for _, row in points_df.iterrows():
    axes[1].annotate(
        f"{row['point_id']} (±{row['rssi_std']:.1f})",
        (row["x"], row["y"]),
        textcoords="offset points",
        xytext=(0, 8),
        ha="center",
        fontsize=8,
    )
  axes[1].set_title("Survey Points (Color = Mean dBm, Size = Std Dev)")
  axes[1].set_xlabel("x (m)")
  axes[1].set_aspect("equal", adjustable="box")
  axes[1].grid(True, linestyle="--", alpha=0.35)
  cbar2 = fig.colorbar(sc, ax=axes[1])
  cbar2.set_label("Mean RSSI (dBm)")

  plt.tight_layout()
  plt.savefig("wifi_survey_overview.png", dpi=200)
  plt.show()
else:
  print("Need at least 2 distinct points to plot a spatial overview.")