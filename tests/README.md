# Tests

The repository includes eight tests across two files, covering the
FINd hasher and the `/compare` API.

- `test_hasher.py` (3 tests) — checks the shape of the hash output,
  that the hasher accepts unusual image sizes (32×32, 800×100, and a
  256×256 greyscale image), and that hashing a fixed test image still
  produces the same result as before. The third test guards against
  accidental changes to the hashing logic.
- `test_api.py` (5 tests) — checks the `/compare` endpoint behaves
  correctly: it returns a sensible response for two valid images,
  returns a distance of 0 when the same image is sent twice, rejects
  requests that are missing a field, rejects requests with files that
  are not images, and rejects requests sent with the wrong HTTP method.

## Running the tests

From the project root, install the package and the test dependencies,
then run pytest:

    pip install -e ".[api]"
    pip install pytest httpx
    pytest

`httpx` is needed because the API tests use FastAPI's built-in test
client, which depends on it.

Test images are included in ``\fixtures`, pulled from the meme generator
dataset.

The API tests in `test_API` only check the HTTP behavior (status codes and the
shape of the JSON response). The correctness of the hash itself is
checked separately in `test_hasher.py`, so the two files do not
duplicate each other.