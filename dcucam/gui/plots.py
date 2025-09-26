import numpy as np
from matplotlib.patches import Rectangle
from ..utils.constants import PIXEL_SIZE_UM

def draw_image_axis(ax, image, roi=None, title='Image', origin='lower', cmap='gray', zoom_limits=None):
    ax.clear()
    ax.imshow(image, cmap=cmap, origin=origin)
    if roi:
        x0, y0, x1, y1 = roi
        rect = Rectangle((x0, y0), x1 - x0, y1 - y0, edgecolor='red', facecolor='none', linewidth=1)
        ax.add_patch(rect)
    if zoom_limits:
        ax.set_xlim(zoom_limits[0], zoom_limits[1])
        ax.set_ylim(zoom_limits[2], zoom_limits[3])
    else:
        ax.set_xlim(0, image.shape[1])
        ax.set_ylim(0, image.shape[0])
    ax.set_title(title)

def plot_profiles(ax_h, ax_v, row, col, fit_h, fit_v, width_h, width_v):
    ax_h.clear()
    if row is not None:
        x = np.arange(row.size)
        ax_h.plot(x, row, label='Data')
        ax_h.plot(x, fit_h, '--', label=f'1/e^2={width_h:.1f}px/{width_h*PIXEL_SIZE_UM:.1f}μm')
        ax_h.set_ylim(0, 255)
        ax_h.grid(True)
        ax_h.legend()

    ax_v.clear()
    if col is not None:
        y = np.arange(col.size)
        ax_v.plot(y, col, label='Data')
        ax_v.plot(y, fit_v, '--', label=f'1/e^2={width_v:.1f}px/{width_v*PIXEL_SIZE_UM:.1f}μm')
        ax_v.set_ylim(0, 255)
        ax_v.grid(True)
        ax_v.legend()
