"""Turned the planks of art/town_paint.webp round once, so that their grain runs along V like that of every other wood. Boards
are laid on models that way (timber.py, tavern.py): before, each showed a slice across eight planks.

    python3 tools/plank.py      (once: doing it twice turns them again)
"""

import cv2
import numpy as np

I = 10  # the tile
for f, n, args in (("art/town_paint.webp", 2048, [cv2.IMWRITE_WEBP_QUALITY, 92]), ("art/town_relief.jpg", 1024, [cv2.IMWRITE_JPEG_QUALITY, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])):
    im = cv2.imread(f, cv2.IMREAD_UNCHANGED)
    s = np.s_[I // 4 * n : (I // 4 + 1) * n, I % 4 * n : (I % 4 + 1) * n]
    t = np.rot90(im[s]).copy()
    if "relief" in f:
        # The slopes turn with it. In the file: blue, green, red.
        x, y = t[..., 2].astype(np.float32) - 127.5, t[..., 1].astype(np.float32) - 127.5
        t[..., 2], t[..., 1] = (-y + 127.5).round().clip(0, 255), (x + 127.5).round().clip(0, 255)
    im[s] = t
    cv2.imwrite(f, im, args)
    print(f, im.shape)
