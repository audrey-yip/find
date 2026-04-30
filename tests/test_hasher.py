from pathlib import Path

import numpy as np
from PIL import Image
from imagehash import ImageHash

from find.find_hasher import FINDHasher


FIXTURES = Path(__file__).parent / "fixtures"
SQUARE_IMAGES = [
    FIXTURES / "0000_12268686.jpg",
    FIXTURES / "0002_10181084.jpg",
    FIXTURES / "0002_10182751.jpg",
]
LANDSCAPE_IMAGE = FIXTURES / "0002_20614628.jpg"


def _assert_valid_hash(h):
    """Check the 256-bit binary ImageHash contract."""
    assert isinstance(h, ImageHash)
    arr = np.asarray(h.hash).ravel().astype(int)
    assert arr.size == 256
    assert set(arr.tolist()).issubset({0, 1})


def test_hash_output_contract():
    """Verify that a FINd hash has the expected type and shape:
    a 256-bit ImageHash containing only 0s and 1s."""
    img = Image.open(SQUARE_IMAGES[0])
    h = FINDHasher().fromImage(img)
    _assert_valid_hash(h)


def test_hash_real_images():
    """Each fixture image must produce a valid 256-bit hash."""
    hasher = FINDHasher()
    for path in SQUARE_IMAGES:
        img = Image.open(path)
        _assert_valid_hash(hasher.fromImage(img))


def test_landscape_image():
    """A non-square (landscape) image must still produce a valid 256-bit hash."""
    img = Image.open(LANDSCAPE_IMAGE)
    h = FINDHasher().fromImage(img)
    _assert_valid_hash(h)


def test_hash_matches_prototype():
    """Optimized FINDHasher must produce the same hash as the prototype."""
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "benchmarks"))
    from find_prototype import FINDHasher as PrototypeFINDHasher

    optimized = FINDHasher()
    prototype = PrototypeFINDHasher()

    for path in SQUARE_IMAGES:
        img = Image.open(path)
        assert str(optimized.fromImage(img)) == str(prototype.fromImage(img)), (
            f"Mismatch on fixture: {path.name}"
        )
