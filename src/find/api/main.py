"""FastAPI service exposing the FINd image hasher over HTTP."""

import io
import logging

from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image

from find import __version__
from find.find_hasher import FINDHasher

logger = logging.getLogger(__name__)
hasher = FINDHasher()

app = FastAPI(title="FINd", version=__version__)
logger.info("FINd API starting up (version %s)", __version__)

@app.post("/compare")
async def compare(
    image1: UploadFile = File(...),
    image2: UploadFile = File(...),
):
    """Hash two uploaded images and return their hex hashes and Hamming distance."""
    try:
        img1 = Image.open(io.BytesIO(await image1.read()))
        img2 = Image.open(io.BytesIO(await image2.read()))
        h1 = hasher.fromImage(img1)
        h2 = hasher.fromImage(img2)
        distance = int(h1 - h2)
        logger.info("Compared two images, distance=%d", distance)
        return {
            "image1_hash": str(h1),
            "image2_hash": str(h2),
            "distance": distance,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to compare images.")
        raise HTTPException(status_code=400, detail="Failed to process images")