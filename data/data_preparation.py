import csv
from datetime import datetime
import re
import subprocess
import time


def get_wifi_stats():
  output = subprocess.check_output(
      ["netsh", "wlan", "show", "interfaces"],
      encoding="utf-8",
      errors="ignore",
  )

  ssid = re.search(r"^\s*SSID\s*:\s*(.+)$", output, re.MULTILINE)
  bssid = re.search(
      r"^\s*(?:AP\s+)?BSSID\s*:\s*([0-9a-fA-F:-]{17})", output, re.MULTILINE
  )
  band = re.search(r"^\s*Band\s*:\s*(.+)$", output, re.MULTILINE)
  channel = re.search(r"^\s*Channel\s*:\s*(\d+)", output, re.MULTILINE)
  radio = re.search(r"^\s*Radio type\s*:\s*(.+)$", output, re.MULTILINE)
  rx_rate = re.search(
      r"^\s*Receive rate \(Mbps\)\s*:\s*([0-9.]+)", output, re.MULTILINE
  )
  signal = re.search(r"^\s*Signal\s*:\s*(\d+)%", output, re.MULTILINE)
  rssi = re.search(r"^\s*Rssi\s*:\s*(-?\d+)", output, re.MULTILINE)

  pct = int(signal.group(1)) if signal else None
  if rssi:
    rssi_dbm = float(rssi.group(1))
  elif pct is not None:
    rssi_dbm = round((pct / 2) - 100, 1)
  else:
    rssi_dbm = None

  return {
      "ssid": ssid.group(1).strip() if ssid else "",
      "bssid": bssid.group(1).strip().lower() if bssid else "",
      "band": band.group(1).strip() if band else "",
      "channel": int(channel.group(1)) if channel else "",
      "radio": radio.group(1).strip() if radio else "",
      "rx_rate_mbps": float(rx_rate.group(1)) if rx_rate else "",
      "signal_pct": pct if pct is not None else "",
      "rssi_dbm": rssi_dbm if rssi_dbm is not None else "",
  }


def prompt_point():
  while True:
    raw = input(
        "\nEnter 'point_id,x,y' (e.g., p01,2.5,4.0) or 'q' to quit: "
    ).strip()
    if raw.lower() == "q":
      return None
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 3 or not parts[0]:
      print("  Format must be: point_id,x,y (example: sofa,3.5,2.2)")
      continue
    point_id = parts[0]
    try:
      x = float(parts[1])
      y = float(parts[2])
    except ValueError:
      print("  x and y must be numeric values (e.g., 2.5, 4.0).")
      continue
    return point_id, x, y


raw_filename = "wifi_raw_samples.csv"
fields = [
    "timestamp",
    "point_id",
    "x",
    "y",
    "sample_num",
    "ssid",
    "bssid",
    "band",
    "channel",
    "radio",
    "rx_rate_mbps",
    "signal_pct",
    "rssi_dbm",
]

samples_per_point = 5

with open(raw_filename, "a", newline="", encoding="utf-8") as f:
  writer = csv.DictWriter(f, fieldnames=fields)
  if f.tell() == 0:
    writer.writeheader()

  print(f"Logging {samples_per_point} samples per point to {raw_filename}")
  while True:
    point = prompt_point()
    if point is None:
      break
    point_id, x, y = point

    for i in range(1, samples_per_point + 1):
      stats = get_wifi_stats()
      row = {
          "timestamp": datetime.now().isoformat(timespec="seconds"),
          "point_id": point_id,
          "x": x,
          "y": y,
          "sample_num": i,
          **stats,
      }
      writer.writerow(row)
      f.flush()
      print(
          f"  [{i}/{samples_per_point}] {point_id} ({x}, {y}) ->"
          f" {stats['rssi_dbm']} dBm | ch {stats['channel']} ({stats['band']})"
      )
      if i < samples_per_point:
        time.sleep(1)

print(f"\nDone. Raw data saved to {raw_filename}")