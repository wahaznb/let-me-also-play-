"""Recompute the published replay results with the Rust CLI, without a game install."""

import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess


HERE = Path(__file__).resolve().parent
EXPERIMENTS = {
    "glthread": ("Wine · OpenGL threading", "on", 3),
    "lod": ("Linux · LOD lookup", "change", 3),
    "headless": ("Headless · GL threading", "off", 4),
}
METRICS = ("avg_fps", "p99_frame_time_ms", "low_1pct_fps")


def measure(binary, folder, count):
    groups = {"baseline": [], "patched": []}
    for index in range(1, count + 1):
        command = [
            binary, "compare", "--json",
            "--baseline", folder / f"a{index}.csv",
            "--patched", folder / f"b{index}.csv",
        ]
        output = subprocess.check_output(command, env={**os.environ, "RUST_LOG": "warn"})
        pair = json.loads(output)
        for key, rows in groups.items():
            stats = pair[key]["stats"]
            if not 37 < stats["duration_seconds"] < 39:
                raise ValueError(f"Unexpected replay duration: {pair[key]['source']}")
            rows.append(stats)
    return groups


def describe(rows):
    return [median(row[key] for row in rows) for key in METRICS]


def chart(results):
    """Plot every p99, including outliers. The bar marks the group median."""
    height = 96 + 56 * len(results)
    upper = max(row["p99_frame_time_ms"] for _, rows in results for row in rows)
    limit = 5 * (int(upper / 5) + 1)
    scale = 460 / limit
    yield f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" font-family="sans-serif">'
    yield '<title>Black Forest replay: p99 engine frame times by run</title>'
    yield '<rect width="100%" height="100%" fill="#101b2b" rx="12"/>'
    yield '<text x="24" y="33" font-size="20" fill="white">Black Forest  /  p99 frame time (ms) · lower is better</text>'
    yield '<text x="24" y="57" font-size="14" fill="#bbcadb">One dot per run · vertical line and number show the median</text>'
    for tick in range(0, limit + 1, 5):
        x = 310 + tick * scale
        yield f'<path d="M{x:.1f} 88 V{height-15}" stroke="#35465a"/>'
        yield f'<text x="{x:.1f}" y="82" fill="#bbcadb" text-anchor="middle">{tick}</text>'
    for i, (label, rows) in enumerate(results):
        y = 114 + i * 56
        color = "#ffbc76" if i % 2 else "#60d9ce"
        yield f'<text x="24" y="{y+5}" fill="{color}" font-size="14">{label}</text>'
        for j, row in enumerate(rows):
            value = row["p99_frame_time_ms"]
            dy = (j - (len(rows) - 1) / 2) * 10
            yield f'<circle cx="{310+value*scale:.1f}" cy="{y+dy}" r="4" fill="{color}"/>'
        mid = describe(rows)[1]
        yield f'<path d="M{310+mid*scale:.1f} {y-21} v42" stroke="white" stroke-width="2"/>'
        yield f'<text x="875" y="{y+5}" text-anchor="end" fill="white">{mid:.2f} ms</text>'
    yield '</svg>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="Path to the built game-opt-tool executable")
    parser.add_argument("--svg", type=Path, help="Write a p99 chart to this path")
    args = parser.parse_args()
    results = []
    print(f"{'SuperTuxKart 1.5 · per-run medians':36} {'Avg FPS':>8} {'p99 ms':>8} {'1% low':>8}")
    for folder, (name, change, count) in EXPERIMENTS.items():
        groups = measure(args.binary.resolve(strict=True), HERE / folder, count)
        for key, rows in groups.items():
            label = name + (" · stock" if key == "baseline" else f" · {change}")
            print(f"{label:36}", *(f"{value:8.2f}" for value in describe(rows)))
            results.append((label, rows))
    if args.svg:
        args.svg.write_text("\n".join(chart(results)) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
