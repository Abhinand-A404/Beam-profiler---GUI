import numpy as np
from scipy.optimize import curve_fit, OptimizeWarning
import warnings

def gaussian(x, a, x0, sigma):
    return a * np.exp(-(x - x0) ** 2 / (2 * sigma ** 2))

def safe_fit(data, axis):
    """
    Robust Gaussian fit. Returns (fitted_curve_array, width_pixels)
    width_pixels uses same convention as original code (2 * |sigma|)
    """
    if data is None or len(data) < 3:
        return np.zeros_like(axis), 0.0

    p0 = [data.max(), data.argmax(), len(axis) / 4]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", OptimizeWarning)
            popt, _ = curve_fit(
                gaussian, axis, data, p0=p0,
                bounds=([0, 0, 1], [np.inf, len(axis), len(axis)])
            )
        fitted = gaussian(axis, *popt)
        width = 2 * abs(popt[2])  # keep same convention as original (2*sigma)
        return fitted, width
    except Exception:
        return np.zeros_like(axis), 0.0
