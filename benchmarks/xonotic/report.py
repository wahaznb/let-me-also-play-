"""Reproduce Xonotic's paired results with game-opt-tool; no game install needed."""

import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess


HERE = Path(__file__).resolve().parent
FRAME_COUNT = 35_534
PAIRS = 4
METRICS = ("avg_fps", "p99_frame_time_ms", "low_1pct_fps", "low_0_1pct_fps")


def measure(binary, index):
    files = [HERE / f"{letter}{index}.csv" for letter in "ab"]
    command = [
        binary, "compare", "--json", "--baseline", files[0], "--patched", files[1]
    ]
    output = subprocess.check_output(command, env={**os.environ, "RUST_LOG": "warn"})
    comparison = json.loads(output)
    rows = [comparison[key]["stats"] for key in ("baseline", "patched")]
    for path, stats in zip(files, rows):
        if stats["frame_count"] != FRAME_COUNT:
            raise ValueError(f"{path}: expected {FRAME_COUNT} timedemo frames")
    return rows


def medians(rows):
    return {key: median(row[key] for row in rows) for key in METRICS}


def chart(pairs):
    """Use a common zero-based scale for the p99 of every run."""
    key = "p99_frame_time_ms"
    upper = 1 + int(max(row[key] for pair in pairs for row in pair))
    scale = 500 / upper
    colors = ("#60d9ce", "#ffbc76")
    yield '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 335" font-family="sans-serif">'
    yield '<title>Xonotic 0.8.6: paired p99 frame times in milliseconds</title>'
    yield '<rect width="100%" height="100%" fill="#101b2b" rx="12"/>'
    yield '<text x="24" y="33" font-size="20" fill="white">Stormkeep  /  p99 frame time (ms) · lower is better</text>'
    yield '<text x="24" y="59" font-size="14" fill="#bbcadb">35,534 frames per run · each pair uses the same recorded demo</text>'
    for i, name in enumerate(("Stock", "Candidate")):
        yield f'<text x="{730+i*100}" y="91" fill="{colors[i]}" text-anchor="end">{name}</text>'
    for tick in range(upper + 1):
        x = 132 + tick * scale
        yield f'<path d="M{x:.1f} 100 V311" stroke="#35465a"/>'
        yield f'<text x="{x:.1f}" y="91" fill="#bbcadb" text-anchor="middle">{tick}</text>'
    for i, pair in enumerate(pairs):
        y = 122 + 43 * i
        yield f'<text x="24" y="{y+5}" fill="white">Pair {i+1}</text>'
        for j, row in enumerate(pair):
            width = scale * row[key]
            yield f'<rect x="132" y="{y-12+14*j}" width="{width:.1f}" height="10" fill="{colors[j]}"/>'
            yield f'<text x="{730+j*100}" y="{y+5}" text-anchor="end" fill="{colors[j]}">{row[key]:.2f}</text>'
    yield '<path d="M24 278 H850" stroke="#64748b"/>'
    yield '<text x="24" y="307" fill="white" font-weight="bold">Median</text>'
    for j, rows in enumerate(zip(*pairs)):
        value = medians(rows)[key]
        yield f'<text x="{730+j*100}" y="307" text-anchor="end" fill="{colors[j]}" font-weight="bold">{value:.2f}</text>'
    yield '</svg>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--svg", type=Path)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    pairs = [measure(binary, i) for i in range(1, PAIRS + 1)]
    print("Run          Avg FPS    p99 ms    1% low   0.1% low")
    for name, rows in zip(("Stock", "Candidate"), zip(*pairs)):
        for i, row in enumerate(rows, 1):
            print(f"{name} {i}".ljust(11), *(f"{row[k]:9.2f}" for k in METRICS))
        summary = medians(rows)
        print("Median".ljust(11), *(f"{summary[k]:9.2f}" for k in METRICS))
    if args.svg:
        args.svg.write_text("\n".join(chart(pairs)) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
