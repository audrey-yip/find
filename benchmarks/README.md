# Benchmarking

This directory contains the harness used to measure the FINd hasher's
per-image runtime, CPU time, and memory footprint, plus the original
research code kept for reference.

## Files

| File | Purpose | Status |
|---|---|---|
| `benchmark.py` | Benchmark harness — produces a CSV of per-image timings. | Maintained. |
| `find_hasher_baseline.py` | Original unoptimized FINd implementation, as received from FIN. | Reference only and not imported by the library. |
| `matrix.py` | Helper module (`MatrixUtil`, Torben median) used by the baseline. | Reference only and not imported by the library. |

The final library lives in the `find/` package at the root of the repository. These
two reference files are kept here to help reproduce the report numbers — they are not part of the public API and should
not be imported by user code.

## Running the benchmark

The harness benchmarks the optimized hasher (`from find import FINDHasher`)
against a directory of images and writes one CSV row per timed call:

```bash
# Example usage
python benchmark.py --image-dir path/to/images

# 5 repetitions, shuffled order, capped at 200 images
python benchmark.py --image-dir path/to/images --n-runs 5 --shuffle --limit 200

# write to a specific path
python benchmark.py --image-dir path/to/images --out results/run01.csv
```

Run `python benchmark.py --help` for the full list.

## Output

A CSV with one row per timed image:

| Column | Meaning |
|---|---|
| `run_id` | Index of the repetition (0-based). |
| `image_id` | Filename. |
| `wall_time` | Seconds, `time.perf_counter()` around `from_image`. |
| `cpu_time` | Seconds, `time.process_time()` around `from_image`. |
| `peak_rss_delta_mb` | Increase in process peak RSS during the call (MiB). |
| `hash_hex` | Hex digest, for cross-run equivalence checks. |

## Methodology

Three measures keep the numbers focused on hashing cost rather than
incidental noise; details are in the `benchmark.py` module docstring.

1. **Decoding is excluded from the timed region.** Each image is opened
   and decoded outside `time.perf_counter()`; only `from_image` is
   timed. This matters for fair comparison against fast hashers whose
   compute is shorter than JPEG decode.
2. **`gc.collect()` is called before each timed call**, so a deferred
   collection from the prior image cannot land inside the next image's
   measurement window.
3. **The first image of each run is discarded as warm-up.** It is still
   timed (so caches are populated and lazy imports complete) but its
   row is not written.

## Reproducing the baseline numbers

The baseline numbers in the report were produced by temporarily
swapping the import at the top of `benchmark.py`:

```python
# default (optimized)
from find import FINDHasher

# baseline prototype (reference only)
from find_protoype import FINDHasher
```

The reference files are kept in this directory specifically so this
swap stays a one-line change. Apart from this, no edits to the
harness are required.

