"""
Benchmark the FINd hasher on a directory of images.

Reports per-image wall time, CPU time, and peak-RSS delta to a CSV.

Three measures are applied so the numbers reflect hashing cost
rather than incidental noise:

  1. Image decoding is excluded from the timed region.  Each image is
     opened and decoded outside ``time.perf_counter()``; only the call
     to ``FINDHasher.from_image`` is timed.
  2. ``gc.collect()`` is called immediately before each timed call so a
     deferred collection from the prior image cannot land inside the
     next image's measurement window.
  3. The first image of each run is treated as a warm-up and discarded.
     This absorbs one-shot effects (cold caches, allocator warm-up,
     lazy imports) that would otherwise inflate a single tail
     observation and skew the per-image mean.

Usage:
    python benchmark.py --image-dir path/to/images --out results.csv
    python benchmark.py --image-dir path/to/images --n-runs 5 --shuffle
"""

from __future__ import annotations

import argparse
import csv
import gc
import random
import resource
import sys
import time
from pathlib import Path

from PIL import Image

from find import FINDHasher


def peak_rss_mb() -> float:
    """Return process peak RSS in MiB (Linux: kB; macOS: bytes)."""
    maxrss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return maxrss / (1024.0 * 1024.0)
    return maxrss / 1024.0


def collect_images(image_dir: Path, limit: int | None) -> list[Path]:
    exts = {".jpg", ".jpeg", ".png"}
    paths = sorted(p for p in image_dir.iterdir() if p.suffix.lower() in exts)
    if limit is not None:
        paths = paths[:limit]
    return paths


def benchmark(
    images: list[Path],
    n_runs: int,
    shuffle: bool,
    seed: int,
    out_csv: Path,
) -> None:
    if len(images) < 2:
        raise SystemExit(
            "need at least 2 images: the first of each run is discarded "
            "as warm-up"
        )

    hasher = FINDHasher()
    rng = random.Random(seed)

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "run_id", "image_id", "wall_time", "cpu_time",
            "peak_rss_delta_mb", "hash_hex",
        ])

        for run_id in range(n_runs):
            order = list(images)
            if shuffle:
                rng.shuffle(order)

            for idx, path in enumerate(order):
                # Decode outside the timer so I/O does not confound the
                # measurement, especially when comparing against fast
                # hashers whose compute time is < JPEG decode time.
                try:
                    im = Image.open(path)
                    im.load()
                except Exception as exc:
                    print(f"[warn] decode failed for {path.name}: {exc}",
                          file=sys.stderr)
                    continue

                gc.collect()
                rss_before = peak_rss_mb()

                t_wall_0 = time.perf_counter()
                t_cpu_0 = time.process_time()
                hash_obj = hasher.from_image(im)
                t_cpu = time.process_time() - t_cpu_0
                t_wall = time.perf_counter() - t_wall_0

                im.close()

                # Discard the first image of each run as warm-up.
                if idx == 0:
                    continue

                peak_delta = max(0.0, peak_rss_mb() - rss_before)
                writer.writerow([
                    run_id, path.name,
                    f"{t_wall:.6f}", f"{t_cpu:.6f}",
                    f"{peak_delta:.4f}", str(hash_obj),
                ])

            print(f"[info] run {run_id + 1}/{n_runs} done", file=sys.stderr)

    print(f"[done] results -> {out_csv}", file=sys.stderr)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--image-dir", type=Path, required=True,
                   help="Directory of images to hash.")
    p.add_argument("--out", type=Path, default=Path("benchmark_results.csv"),
                   help="Output CSV path (default: benchmark_results.csv).")
    p.add_argument("--n-runs", type=int, default=3,
                   help="Repetitions of the full image set (default: 3).")
    p.add_argument("--shuffle", action="store_true",
                   help="Shuffle image order each run.")
    p.add_argument("--limit", type=int, default=None,
                   help="Cap the number of images.")
    p.add_argument("--seed", type=int, default=99,
                   help="RNG seed for shuffling.")
    args = p.parse_args()

    images = collect_images(args.image_dir, args.limit)
    if not images:
        raise SystemExit(f"no images found in {args.image_dir}")
    print(f"[info] {len(images)} images, {args.n_runs} runs", file=sys.stderr)

    benchmark(
        images=images,
        n_runs=args.n_runs,
        shuffle=args.shuffle,
        seed=args.seed,
        out_csv=args.out,
    )


if __name__ == "__main__":
    main()
