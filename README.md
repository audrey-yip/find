# FINd v.0.1.0

A Python library and FastAPI service implementing the FINd perceptual image hashing algorithm. Given an image, FINd produces a 256-bit hash; given two images, the service returns the Hamming distance between their hashes — useful for near-duplicate detection and clustering.

## Installation

**Requires Python ≥ 3.10.** Core dependencies: Pillow, NumPy, and imagehash. The API additionally requires FastAPI, uvicorn, and python-multipart (installed via the `[api]` extension).

Core library only:

```bash
pip install .
```

With API support (required for the FastAPI service):

```bash
pip install -e ".[api]"
```

## Basic usage

The primary interface is the `FINDHasher` class:

```python
from PIL import Image
from find.find_hasher import FINDHasher

hasher = FINDHasher()
img = Image.open("path/to/image.jpg")
hash_value = hasher.fromImage(img)
```

The output is an `imagehash.ImageHash` object and supports direct comparison via the `-` operator, which returns the Hamming distance:

```python
distance = hasher.fromImage(img1) - hasher.fromImage(img2)
```

## Running the API

Locally:

```bash
uvicorn find.api.main:app --port 8945
```

In Docker:

```bash
docker build -t find .
docker run -p 8945:8945 find
```

## Comparing two images

```bash
$ curl -X POST "http://127.0.0.1:8945/compare" \
  -F "image1=@path/to/image1.jpg" \
  -F "image2=@path/to/image2.jpg"
```

Response:

```json
{
  "image1_hash": "<hex>",
  "image2_hash": "<hex>",
  "distance": 12
}
```
Missing fields, non-image uploads, and non-POST requests return a 4xx error.

## Tests

The repository includes eight tests across two files.

`test_hasher.py` covers the hasher directly: output shape on a square image, valid hashes across multiple real images, valid hashes on a non-square (landscape) image, and parity with the prototype implementation on the square fixtures.

`test_api.py` covers the `/compare` endpoint: identical images return a distance of 0, missing fields and non-image files are rejected, and the wrong HTTP method is rejected.

Test images are loaded from `tests/fixtures/` — four small JPEGs included in the repo, no network access required.

To run:

```bash
pip install pytest httpx
pytest
```

Coverage is ~87% overall (96% on the API layer, 84% on the core hasher).


## Repository layout

```
src/find/             # library source
  find_hasher.py      # FINDHasher class
  api/                # FastAPI service
tests/                # pytest suite
benchmarks/           # benchmarking harness + prototype 
Dockerfile
pyproject.toml
```

## Benchmarks

The `benchmarks/` directory contains the harness used for the accompanying performance report, alongside the prototype implementation (`find_hasher_prototype.py`, `matrix.py`) for regression checks. These are not part of the public API and should not be imported by users.

## License

This project is licensed under the SDS in Practice License — see [LICENSE](LICENSE) for details.
