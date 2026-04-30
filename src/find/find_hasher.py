#!/usr/bin/env python
"""
find_hasher.py — optimized FIND hasher.

This is a NumPy-vectorized implementation of the FIND image
hashing prototype. 

Pipeline stages (each implemented as a private method so they can be tested,
profiled, or swapped independently):

    1. ``_compute_luma``  — RGB → luminance via a single matrix multiply.
    2. ``_box_filter``    — local averaging using a summed-area table.
    3. ``_decimate``      — sample down to a fixed 64×64 grid.
    4. ``_dct``            — apply the cached 16×64 DCT matrices to extract
                            the 16×16 low-frequency block.
    5. ``_hash_from_dct``  — threshold against the 128th-smallest coefficient
                            and pack into a 256-bit ``ImageHash``.

The public methods (e.g.``fromImage``, ``fromFile``, and ``prettyHash``) are
maintained from prototype code.

Performance notes
-----------------
* DCT matrices are precomputed once in ``__init__`` and stored contiguously
  so ``@`` dispatches to BLAS.
* Luminance is computed as ``rgb @ coeffs``, which is dramatically faster than
  the per-pixel ``getpixel`` loop in the baseline.
* The box filter uses a summed-area table, reducing each window sum from
  O(window²) to O(1) regardless of window size.
* Decimation uses NumPy fancy indexing, avoiding a Python double loop.
* Thresholding uses ``np.partition`` (O(n)) instead of the Torben median
  routine in the baseline.

Correctness note — Stride bug fix
---------------------------------
The baseline ``FINd.py`` indexes its row-major luma buffer as
``input[k*rows + l]`` inside ``boxFilter``. This is a bug: the correct stride
is the number of *columns*, not rows. For square images (which the baseline
test set largely is, after ``thumbnail((512, 512))``) the two are equal,but 
for non-square images this may cause an indexing error.

This implementation uses the correct stride (``k*cols + l``). As a result,
hashes produced here may not match the baseline bit-for-bit on
non-square images. They will match on square images.
"""

import numpy as np
from PIL import Image
from imagehash import ImageHash


class FINDHasher:
    #  From Wikipedia: standard RGB to luminance (the 'Y' in 'YUV').
    LUMA_FROM_R_COEFF = 0.299
    LUMA_FROM_G_COEFF = 0.587
    LUMA_FROM_B_COEFF = 0.114

    #  Since FINd uses 64x64 blocks, 1/64th of the image height/width
	#  respectively is a full block.
    FIND_WINDOW_SIZE_DIVISOR = 64

    # Output hash dimensions.
    _DCT_KEEP = 16   # keep the top-left 16×16 of the DCT
    _GRID = 64       # decimate to 64×64 before DCT

    def __init__(self):
        # Build the 16×64 DCT matrix using NumPy
        i = np.arange(1, self._DCT_KEEP + 1, dtype=np.float64)[:, None]   # (16, 1)
        j = np.arange(self._GRID, dtype=np.float64)[None, :]              # (1, 64)
        D = np.cos((np.pi / (2 * self._GRID)) * i * (2.0 * j + 1.0))

        # Store D and Dᵀ in contiguous memory for faster matrix multiplication.
        self._D = np.ascontiguousarray(D)
        self._DT = np.ascontiguousarray(D.T)

        # RGB → luminance coefficients as a column vector for `rgb @ coeffs`.
        self._luma_coeffs = np.array(
            [
                self.LUMA_FROM_R_COEFF,
                self.LUMA_FROM_G_COEFF,
                self.LUMA_FROM_B_COEFF,
            ],
            dtype=np.float64,
        )

    # ---------------------------------------------------------------- helpers

    @classmethod
    def computeBoxFilterWindowSize(cls, dimension):
        """Round-up division by FIND_WINDOW_SIZE_DIVISOR."""
        return int(
            (dimension + cls.FIND_WINDOW_SIZE_DIVISOR - 1)
            / cls.FIND_WINDOW_SIZE_DIVISOR
        )

    # ---------------------------------------------------------------- stages

    def _compute_luma(self, img):
        """Convert a PIL image to a 2-D float64 luminance array.

        Returns
        -------
        luma : ndarray, shape (numRows, numCols)
        """
        rgb = np.asarray(img.convert("RGB"), dtype=np.float64)
        # Collapse RGB channels → luminance via vectorised dot product.
        return rgb @ self._luma_coeffs

    def _box_filter(self, luma):
        """Apply a centered box filter using a summed-area table.

        Parameters
        ----------
        luma : np.ndarray of shape (rows, cols), dtype float64

        Returns
        -------
        filtered : ndarray, same shape as ``luma``
        
        Note
        ----
		Fixes a stride indexing bug in the reference implementation
		(`k*rows + l` instead of `k*cols + l`), which may break for
		non-square images.
        
        """
        numRows, numCols = luma.shape

        windowSizeAlongRows = self.computeBoxFilterWindowSize(numCols)
        windowSizeAlongCols = self.computeBoxFilterWindowSize(numRows)
        halfColWin = (windowSizeAlongCols + 2) // 2
        halfRowWin = (windowSizeAlongRows + 2) // 2

        # Summed-area table: sat[r, c] = sum of luma[:r, :c].
        sat = np.empty((numRows + 1, numCols + 1), dtype=np.float64)
        sat[0, :] = 0.0
        sat[:, 0] = 0.0
        inner = sat[1:, 1:]
        np.cumsum(luma, axis=0, out=inner)
        np.cumsum(inner, axis=1, out=inner)

        # Per-pixel window bounds, broadcast across the grid.
        k = np.arange(numRows)[:, None]
        l = np.arange(numCols)[None, :]
        xmin = np.maximum(0, k - halfRowWin)
        xmax = np.minimum(numRows, k + halfRowWin)
        ymin = np.maximum(0, l - halfColWin)
        ymax = np.minimum(numCols, l + halfColWin)

        # Standard SAT rectangle-sum trick.
        sums = (
            sat[xmax, ymax]
            - sat[xmin, ymax]
            - sat[xmax, ymin]
            + sat[xmin, ymin]
        )
        counts = (xmax - xmin) * (ymax - ymin)
        return sums / counts

    def _decimate(self, filtered):
        """Down-sample a 2-D array to a fixed 64×64 grid by point sampling.

        Sampling positions match the baseline: ``int((i + 0.5) * dim / 64)``.
        """
        numRows, numCols = filtered.shape
        ii = ((np.arange(self._GRID) + 0.5) * numRows / self._GRID).astype(np.int64)
        jj = ((np.arange(self._GRID) + 0.5) * numCols / self._GRID).astype(np.int64)
        return filtered[ii[:, None], jj[None, :]]

    def _dct(self, buf64):
        """Apply the cached DCT matrices to produce the 16×16 low-freq block."""
        return self._D @ buf64 @ self._DT

    def _hash_from_dct(self, dct16):
        """Threshold the 16×16 DCT block to produce a 256-bit ImageHash.

        Uses the 128th-smallest coefficient as the threshold (matching the
        baseline's behaviour, which selects rather than averages the median).
        The output is reversed along both axes to match the baseline's
        bit ordering.
        """
        threshold = float(np.partition(dct16.ravel(), 127)[127])
        bits_2d = dct16 > threshold
        hash_2d = bits_2d[::-1, ::-1]
        return ImageHash(hash_2d.reshape((256,)))

    # ---------------------------------------------------------------- public

    def fromFile(self, filepath):
        """Hash an image loaded from disk."""
        img = Image.open(filepath)
        return self.fromImage(img)

    def fromImage(self, img):
        """Hash a PIL image. Resizes a copy to ≤512×512 first."""
        try:
            img = img.copy()
            img.thumbnail((512, 512))
        except IOError as e:
            raise e

        luma = self._compute_luma(img)
        filtered = self._box_filter(luma)
        buf64 = self._decimate(filtered)
        dct16 = self._dct(buf64)
        return self._hash_from_dct(dct16)

    @classmethod
    def prettyHash(cls, hash):
        """Render a 256-bit hash as a 16×16 int array."""
        if len(hash.hash) != 256:
            raise ValueError(f"prettyHash requires a 256-bit hash, got {len(hash.hash)}")
        return np.array(hash.hash).astype(int).reshape((16, 16))
		


if __name__ == "__main__":
    import sys
    find = FINDHasher()
    for filename in sys.argv[1:]:
        h = find.fromFile(filename)
        print("{},{}".format(h, filename))
        print(find.prettyHash(h))