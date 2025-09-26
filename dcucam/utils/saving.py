import os
import cv2
import numpy as np
from datetime import datetime
from PyQt5.QtWidgets import QMessageBox, QFileDialog

def save_current_image(gui):
    """Save current image crop and profile files. Accepts the GUI instance to access data."""
    if gui.current_image is None:
        QMessageBox.warning(gui, "Save Error", "No frame to save.")
        return

    if not gui.save_dir:
        dirpath = QFileDialog.getExistingDirectory(gui, "Select Save Directory", os.getcwd())
        if not dirpath:
            return
        gui.save_dir = dirpath

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    if gui.roi:
        x0, y0, x1, y1 = gui.roi
        img_crop = gui.current_image[y0:y1, x0:x1]
    else:
        img_crop = gui.current_image

    img_norm = cv2.normalize(img_crop, None, 0, 255, cv2.NORM_MINMAX)
    img_uint8 = img_norm.astype(np.uint8)
    img_path = os.path.join(gui.save_dir, f"image_{timestamp}.png")
    cv2.imwrite(img_path, img_uint8)

    if gui.current_row is None or gui.current_col is None:
        QMessageBox.warning(gui, "Profile Error", "Profile data not available for saving.")
        return

    x = np.arange(gui.current_row.size)
    y = np.arange(gui.current_col.size)

    intensity_h_path = os.path.join(gui.save_dir, f"intensity_h_{timestamp}.txt")
    intensity_v_path = os.path.join(gui.save_dir, f"intensity_v_{timestamp}.txt")
    np.savetxt(intensity_h_path, np.column_stack((x, gui.current_row)), fmt="%.6f",
               header="pixel_position intensity_value")
    np.savetxt(intensity_v_path, np.column_stack((y, gui.current_col)), fmt="%.6f",
               header="pixel_position intensity_value")

    QMessageBox.information(gui, "Saved", f"Saved image to:\n{img_path}\nProfiles to:\n{intensity_h_path}\n{intensity_v_path}")
