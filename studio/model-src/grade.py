"""The color grade: laid over the baked light once, so it costs the page nothing.  sRGB in, sRGB out, 0 to 1."""
import numpy as np


def grade(c, exposure=0.90, warm=(0.965, 1.0, 1.06), sat=0.86, contrast=0.30, strong=0.12):
    c = np.clip(np.asarray(c, np.float32), 0, 1); lin = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * exposure * np.array(warm, np.float32)
    y = (lin * (.2126, .7152, .0722)).sum(-1, keepdims=True); mx = lin.max(-1, keepdims=True); mn = lin.min(-1, keepdims=True); s0 = (mx - mn) / np.maximum(mx, 1e-5)
    t = np.clip((s0 - .60) / .25, 0, 1); k = sat + strong * t * t * (3 - 2 * t)              # the room calms down; the brand gold and green, and other strong colours, stay themselves
    lush = np.clip((lin[..., 1:2] - lin[..., :1]) / np.maximum(mx, 1e-5) * 2, 0, 1); t = np.clip((lin[..., 1:2] - .20) / .25, 0, 1); k = k - 0.24 * lush * t * t * (3 - 2 * t)     # green in full light would glow: hold it near the brand green
    lin = np.maximum(y + (lin - y) * k, 0); lin = lin / (1 + 0.16 * lin.max(-1, keepdims=True) ** 2) * 1.06
    s = np.where(lin <= .0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 1e-6), 1 / 2.4) - .055); s = np.clip(s, 0, 1)
    l = (s * (.2126, .7152, .0722)).sum(-1, keepdims=True); l2 = l + contrast * (l * l * (3 - 2 * l) - l); one = s + contrast * (s * s * (3 - 2 * s) - s)      # contrast half on brightness alone, so strong colours don't turn neon
    s = .4 * one + .6 * s * l2 / np.maximum(l, 1e-4) - 0.012 * (1 - s) ** 2
    l = s.mean(-1, keepdims=True); s = s + (1 - l) ** 3 * np.array((-.010, .002, .010)) + l ** 3 * np.array((.012, .004, -.014))   # cool shadows, warm lights
    return np.clip(s, 0, 1)
