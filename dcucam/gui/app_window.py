import os
from PyQt5.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QGroupBox,
                             QLabel, QSlider, QPushButton, QFileDialog, QMessageBox, QTabWidget, QCheckBox)
from PyQt5.QtCore import Qt, QTimer
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.patches import Rectangle
from matplotlib.widgets import RectangleSelector
import numpy as np


from ..gui.roi import compute_square_roi
from ..gui.plots import draw_image_axis, plot_profiles
from ..utils.fitting import safe_fit
from ..utils.saving import save_current_image
from ..utils.constants import PIXEL_SIZE_UM
from .camera import CCDCamera, SimulatedCamera


USE_SIMULATION = True  # 👈 set to False when you want real hardware

class CCDCameraGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Thorlabs CCD GUI")
        self.setGeometry(100, 100, 1600, 800)

        if USE_SIMULATION:
            self.camera = SimulatedCamera()
        else:
            self.camera = CCDCamera(dll_path=r"drivers\uc480_64.dll")

        self.width, self.height = self.camera.width, self.camera.height


class CCDCameraGUI(QMainWindow):
    def __init__(self, dll_path=None):
        super().__init__()
        self.setWindowTitle("Thorlabs CCD GUI with Gaussian Fit and ROI")
        self.setGeometry(100, 100, 1600, 800)

        # Instantiate camera (pass dll_path if provided)
        try:
            self.camera = CCDCamera(dll_path) if dll_path else CCDCamera()
        except Exception as e:
            QMessageBox.critical(self, "Camera Init Error", f"Camera initialization failed:\n{e}")
            raise

        self.width, self.height = self.camera.width, self.camera.height

        # data placeholders
        self.current_image = None
        self.current_row = None
        self.current_col = None
        self.current_fit_h = None
        self.current_fit_v = None
        self.current_width_h = 0
        self.current_width_v = 0
        self.roi = None
        self.roi_rect_live = None
        self.roi_rect_pause = None
        self.save_dir = None
        self.zoom_limits = None

        # build UI
        self.init_ui()

        # set defaults
        self.exposure_slider.setValue(100)
        self.gain_slider.setValue(50)
        self.gamma_slider.setValue(100)

        # timer: 100 ms interval
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_image_and_fit)
        self.timer.start(100)

    def init_ui(self):
        main = QWidget()
        self.setCentralWidget(main)
        layout = QHBoxLayout(main)

        # LEFT: controls + live/pause
        left = QVBoxLayout()
        box = QGroupBox("Camera Controls")
        bl = QVBoxLayout()

        # Exposure
        hl = QHBoxLayout()
        hl.addWidget(QLabel("Exposure (ms)"))
        self.exposure_slider = QSlider(Qt.Horizontal)
        self.exposure_slider.setRange(1, 10000)
        self.exposure_slider.valueChanged.connect(self.set_exposure)
        hl.addWidget(QLabel("1"))
        hl.addWidget(self.exposure_slider)
        hl.addWidget(QLabel("10000"))
        bl.addLayout(hl)

        # Gain
        hl2 = QHBoxLayout()
        hl2.addWidget(QLabel("Gain"))
        self.gain_slider = QSlider(Qt.Horizontal)
        self.gain_slider.setRange(0, 100)  # per your request: 0..100
        self.gain_slider.valueChanged.connect(self.set_gain)
        hl2.addWidget(QLabel("0"))
        hl2.addWidget(self.gain_slider)
        hl2.addWidget(QLabel("100"))
        bl.addLayout(hl2)

        # Gamma
        hl3 = QHBoxLayout()
        hl3.addWidget(QLabel("Gamma"))
        self.gamma_slider = QSlider(Qt.Horizontal)
        self.gamma_slider.setRange(1, 1000)
        self.gamma_slider.valueChanged.connect(self.set_gamma)
        hl3.addWidget(QLabel("0.01"))
        hl3.addWidget(self.gamma_slider)
        hl3.addWidget(QLabel("10.0"))
        bl.addLayout(hl3)

        # ROI toggle
        self.roi_checkbox = QCheckBox("Enable ROI Selection")
        self.roi_checkbox.setChecked(True)
        self.roi_checkbox.toggled.connect(self.toggle_roi_selection)
        bl.addWidget(self.roi_checkbox)

        # Save directory button
        self.dir_btn = QPushButton("Set Save Directory")
        self.dir_btn.clicked.connect(self.select_save_dir)
        bl.addWidget(self.dir_btn)

        # Save frame button
        self.save_btn = QPushButton("Save Frame & Profiles")
        self.save_btn.clicked.connect(lambda: save_current_image(self))
        bl.addWidget(self.save_btn)

        box.setLayout(bl)
        left.addWidget(box)

        # Tabs: Live / Pause
        self.tab_widget = QTabWidget()
        self.live_widget = QWidget()
        self.pause_widget = QWidget()
        self.tab_widget.addTab(self.live_widget, "Live")
        self.tab_widget.addTab(self.pause_widget, "Pause")
        self.tab_widget.currentChanged.connect(self.tab_changed)

        # Live canvas
        self.canvas_2d_live = FigureCanvas(plt_f := (__import__('matplotlib').pyplot.Figure()))
        self.ax2d_live = self.canvas_2d_live.figure.subplots()
        self.ax2d_live.set_title("Live View - Select Square ROI")
        live_layout = QVBoxLayout(self.live_widget)
        live_layout.addWidget(self.canvas_2d_live)
        self.toolbar_live = NavigationToolbar(self.canvas_2d_live, self.live_widget)
        live_layout.addWidget(self.toolbar_live)

        # Connect toolbar actions to update zoom limits
        self.canvas_2d_live.mpl_connect('button_press_event', self.update_zoom_limits)
        self.canvas_2d_live.mpl_connect('button_release_event', self.update_zoom_limits)
        self.canvas_2d_live.mpl_connect('scroll_event', self.update_zoom_limits)
        self.original_home = self.toolbar_live.home
        self.toolbar_live.home = self.reset_zoom

        # Pause canvas
        self.canvas_2d_pause = FigureCanvas(plt_f := (__import__('matplotlib').pyplot.Figure()))
        self.ax2d_pause = self.canvas_2d_pause.figure.subplots()
        self.ax2d_pause.set_title("Paused View")
        pause_layout = QVBoxLayout(self.pause_widget)
        pause_layout.addWidget(self.canvas_2d_pause)
        self.toolbar_pause = NavigationToolbar(self.canvas_2d_pause, self.pause_widget)
        pause_layout.addWidget(self.toolbar_pause)
        self.toolbar_pause.home = self.reset_zoom

        left.addWidget(self.tab_widget)
        layout.addLayout(left, 1)

        # RIGHT: profiles
        right = QVBoxLayout()
        self.canvas = FigureCanvas(__import__('matplotlib').pyplot.Figure())
        fig = self.canvas.figure
        self.ax_h = fig.add_subplot(2, 1, 1)
        self.ax_h.set_title("Horizontal Profile & Fit")
        self.ax_v = fig.add_subplot(2, 1, 2)
        self.ax_v.set_title("Vertical Profile & Fit")
        fig.tight_layout()
        right.addWidget(self.canvas)
        layout.addLayout(right, 1)

        # RectangleSelector for ROI on live axis
        self.RS = RectangleSelector(self.ax2d_live, self.on_select_roi,
                                    minspanx=5, minspany=5,
                                    useblit=True, button=1,
                                    spancoords='pixels', interactive=True)

    def toggle_roi_selection(self, state):
        self.RS.set_active(state)

    def on_select_roi(self, eclick, erelease):
        # validate coords
        if None in (eclick.xdata, eclick.ydata, erelease.xdata, erelease.ydata):
            return

        res = compute_square_roi(eclick.xdata, eclick.ydata, erelease.xdata, erelease.ydata, self.width, self.height)
        if not res:
            return
        x_min, y_min, x_max, y_max = res
        self.roi = (x_min, y_min, x_max, y_max)

        # update patches
        if self.roi_rect_live:
            self.roi_rect_live.set_xy((x_min, y_min))
            self.roi_rect_live.set_width(x_max - x_min)
            self.roi_rect_live.set_height(y_max - y_min)
        else:
            self.roi_rect_live = Rectangle((x_min, y_min), x_max - x_min, y_max - y_min,
                                           edgecolor='red', facecolor='none', linewidth=1)
            self.ax2d_live.add_patch(self.roi_rect_live)

        if self.roi_rect_pause:
            self.roi_rect_pause.set_xy((x_min, y_min))
            self.roi_rect_pause.set_width(x_max - x_min)
            self.roi_rect_pause.set_height(y_max - y_min)
        else:
            self.roi_rect_pause = Rectangle((x_min, y_min), x_max - x_min, y_max - y_min,
                                            edgecolor='red', facecolor='none', linewidth=1)
            self.ax2d_pause.add_patch(self.roi_rect_pause)

        self.canvas_2d_live.draw()
        self.canvas_2d_pause.draw()

    def select_save_dir(self):
        dirpath = QFileDialog.getExistingDirectory(self, "Select Save Directory", os.getcwd())
        if dirpath:
            self.save_dir = dirpath
            QMessageBox.information(self, "Save Directory", f"Files will be saved to:\n{self.save_dir}")

    def set_exposure(self):
        try:
            val = float(self.exposure_slider.value())
            self.camera.set_exposure(val)
        except Exception as e:
            print("set_exposure error:", e)

    def set_gain(self):
        try:
            val = int(self.gain_slider.value())
            self.camera.set_gain(val)
        except Exception as e:
            print("set_gain error:", e)

    def set_gamma(self):
        try:
            val = int(self.gamma_slider.value())
            self.camera.set_gamma(val)
        except Exception as e:
            print("set_gamma error:", e)

    def tab_changed(self, index):
        if index == 0:  # live
            if not self.timer.isActive():
                self.timer.start(100)
        else:
            if self.timer.isActive():
                self.timer.stop()
            if self.current_image is not None:
                self.update_image_and_fit()

    def update_zoom_limits(self, event):
        if self.tab_widget.currentIndex() == 0:
            if event.name in ['button_press_event', 'button_release_event', 'scroll_event']:
                xlim = self.ax2d_live.get_xlim()
                ylim = self.ax2d_live.get_ylim()
                self.zoom_limits = (xlim[0], xlim[1], ylim[0], ylim[1])

    def reset_zoom(self):
        self.zoom_limits = None
        try:
            if self.tab_widget.currentIndex() == 0:
                self.toolbar_live._views.clear()
                self.original_home(self.canvas_2d_live)
            else:
                self.toolbar_pause._views.clear()
                self.original_home(self.canvas_2d_pause)
        except Exception:
            pass
        self.update_image_and_fit(force_reset=True)

    def update_image_and_fit(self, force_reset=False):
        # capture frame
        try:
            frame = self.camera.freeze_and_get_frame()
            self.current_image = frame
        except Exception as e:
            # if freeze fails, just skip
            print("Frame capture error:", e)
            return

        if self.tab_widget.currentIndex() == 0:
            ax = self.ax2d_live
            canvas = self.canvas_2d_live
        else:
            ax = self.ax2d_pause
            canvas = self.canvas_2d_pause

        # draw image
        draw_image_axis(ax, self.current_image, roi=self.roi,
                        title=('Live' if self.tab_widget.currentIndex() == 0 else 'Paused'),
                        zoom_limits=self.zoom_limits if self.tab_widget.currentIndex() == 0 and not force_reset else None)
        canvas.draw()

        # profile extraction
        try:
            if self.roi:
                x0, y0, x1, y1 = self.roi
                region = self.current_image[y0:y1, x0:x1]
                if region.size == 0:
                    return
                cy, cx = region.shape[0] // 2, region.shape[1] // 2
                row = region[cy, :].astype(np.float64)
                col = region[:, cx].astype(np.float64)
            else:
                row = self.current_image[self.height // 2, :].astype(np.float64)
                col = self.current_image[:, self.width // 2].astype(np.float64)
        except Exception as e:
            print("ROI/profile extraction error:", e)
            return

        x = np.arange(row.size)
        y = np.arange(col.size)

        fit_h, width_h = safe_fit(row, x)
        fit_v, width_v = safe_fit(col, y)

        self.current_row, self.current_col = row, col
        self.current_fit_h, self.current_fit_v = fit_h, fit_v
        self.current_width_h, self.current_width_v = width_h, width_v

        # update profile plots
        plot_profiles(self.ax_h, self.ax_v, row, col, fit_h, fit_v, width_h, width_v)
        self.canvas.draw()

    def closeEvent(self, event):
        try:
            self.camera.release()
        except Exception:
            pass
        event.accept()
