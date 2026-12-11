"""Cache identity for body, separate evaluated lids/eyes and their world frames."""
import hashlib

import numpy as np


def render_identity(body_vertices, attachments, view):
    digest = hashlib.sha256(np.asarray(body_vertices).tobytes())
    for name, vertices, matrix in sorted(attachments, key=lambda item: item[0]):
        digest.update(name.encode('utf-8'))
        digest.update(np.asarray(vertices).tobytes())
        digest.update(np.asarray(matrix).tobytes())
    digest.update(view.encode('utf-8'))
    return digest.hexdigest()
