def compute_square_roi(x0, y0, x1, y1, img_width, img_height, min_size=5):
    """
    Given start/end points (could be out of bounds), compute a square ROI
    centered on selection and clipped to image bounds.
    Returns (x_min, y_min, x_max, y_max) or None if too small.
    """
    # clamp coordinates
    x0, x1 = max(0, min(int(x0), img_width - 1)), max(0, min(int(x1), img_width - 1))
    y0, y1 = max(0, min(int(y0), img_height - 1)), max(0, min(int(y1), img_height - 1))

    x_min, x_max = sorted([x0, x1])
    y_min, y_max = sorted([y0, y1])

    size = max(x_max - x_min, y_max - y_min)
    if size < min_size:
        return None

    x_center = (x_min + x_max) // 2
    y_center = (y_min + y_max) // 2
    half = size // 2

    x_min = max(0, x_center - half)
    x_max = min(img_width - 1, x_center + half)
    y_min = max(0, y_center - half)
    y_max = min(img_height - 1, y_center + half)

    # adjust if one axis clipped
    if (x_max - x_min) != (y_max - y_min):
        size = min(x_max - x_min, y_max - y_min)
        x_min = max(0, x_center - size // 2)
        x_max = min(img_width - 1, x_min + size)
        y_min = max(0, y_center - size // 2)
        y_max = min(img_height - 1, y_min + size)

    return x_min, y_min, x_max, y_max
