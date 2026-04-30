import io
from pathlib import Path

from fastapi.testclient import TestClient

from find.api.main import app


client = TestClient(app)

FIXTURES = Path(__file__).parent / "fixtures"
IMG1_BYTES = (FIXTURES / "0000_12268686.jpg").read_bytes()
IMG2_BYTES = (FIXTURES / "0002_10181084.jpg").read_bytes()


def test_compare_identical_images_distance_zero():
    """Sending the same image twice returns 200 and a Hamming distance of 0."""
    response = client.post(
        "/compare",
        files={
            "image1": ("a.jpg", io.BytesIO(IMG1_BYTES), "image/jpeg"),
            "image2": ("b.jpg", io.BytesIO(IMG1_BYTES), "image/jpeg"),
        },
    )
    assert response.status_code == 200
    assert response.json()["distance"] == 0


def test_compare_missing_field_returns_422():
    """Omitting one of the required image fields returns 422."""
    response = client.post(
        "/compare",
        files={"image1": ("a.jpg", io.BytesIO(IMG1_BYTES), "image/jpeg")},
    )
    assert response.status_code == 422


def test_compare_invalid_image_returns_4xx():
    """A non-image upload is rejected with a 4xx error."""
    response = client.post(
        "/compare",
        files={
            "image1": ("garbage.bin", io.BytesIO(b"not a valid image"), "image/jpeg"),
            "image2": ("b.jpg", io.BytesIO(IMG2_BYTES), "image/jpeg"),
        },
    )
    assert 400 <= response.status_code < 500


def test_compare_get_returns_405():
    """GET on /compare is rejected with 405 since the endpoint is POST-only."""
    response = client.get("/compare")
    assert response.status_code == 405
