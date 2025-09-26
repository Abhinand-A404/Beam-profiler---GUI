from ctypes import *
from PyQt5.QtWidgets import QMessageBox
from ..utils.constants import *

# change this path to your actual dll path if you prefer hard-coding here
import os

DLL_PATH = os.path.join(
    os.path.dirname(__file__),
    "..", "drivers", "uc480_64.dll"
)
DLL_PATH = os.path.abspath(DLL_PATH)

import numpy as np
import time

class SimulatedCamera:
    """Fake CCD camera for testing GUI without hardware."""
    def __init__(self, width=640, height=480):
        self.width = width
        self.height = height
        self.exposure = 10
        self.gain = 0
        self.gamma = 1.0

    def set_exposure(self, value):
        self.exposure = value

    def set_gain(self, value):
        self.gain = value

    def set_gamma(self, value):
        self.gamma = value / 100.0  # mimic scaling

    def get_frame(self):
        """Generate a fake image with Gaussian spot + noise."""
        x = np.linspace(-3, 3, self.width)
        y = np.linspace(-3, 3, self.height)
        X, Y = np.meshgrid(x, y)
        sigma = 0.5 + self.exposure / 5000
        spot = np.exp(-(X**2 + Y**2) / (2 * sigma**2)) * 255
        noise = np.random.normal(0, 15, (self.height, self.width))
        frame = (spot + noise + self.gain).clip(0, 255).astype(np.uint8)
        time.sleep(0.05)  # simulate capture delay
        return frame


class SENSORINFO(Structure):
    _fields_ = [
        ("SensorID", c_ushort),
        ("strSensorName", c_char * 32),
        ("nColorMode", c_char),
        ("nMaxWidth", c_uint),
        ("nMaxHeight", c_uint),
        ("bMasterGain", c_int),
        ("bRGain", c_int),
        ("bGGain", c_int),
        ("bBGain", c_int),
        ("bGlobShutter", c_int),
        ("wPixelSize", c_ushort),
        ("nUpperLeftBayerPixel", c_char),
        ("Reserved", c_char * 13),
    ]


class CCDCamera:
    def __init__(self, dll_path=DLL_PATH):
        # load DLL
        try:
            self.sdk = cdll.LoadLibrary(dll_path)
        except OSError as e:
            QMessageBox.critical(None, "DLL Load Error", f"Failed to load SDK DLL:\n{dll_path}\n{e}")
            raise

        # set function prototypes (as needed)
        funcs = [
            ('is_InitCamera', [POINTER(c_int), c_void_p], c_int),
            ('is_ExitCamera', [c_int], c_int),
            ('is_GetSensorInfo', [c_int, POINTER(SENSORINFO)], c_int),
            ('is_SetColorMode', [c_int, c_int], c_int),
            ('is_SetDisplayMode', [c_int, c_int], c_int),
            ('is_SetImageAOI', [c_int, c_int, c_int, c_int, c_int], c_int),
            ('is_AllocImageMem', [c_int, c_int, c_int, c_int, POINTER(c_void_p), POINTER(c_int)], c_int),
            ('is_SetImageMem', [c_int, c_void_p, c_int], c_int),
            ('is_FreeImageMem', [c_int, c_void_p, c_int], c_int),
            ('is_Exposure', [c_int, c_int, POINTER(c_double), c_int], c_int),
            ('is_SetHardwareGain', [c_int, c_int, c_int, c_int, c_int], c_int),
            ('is_FreezeVideo', [c_int, c_int], c_int),
            ('is_GetImageMem', [c_int], c_void_p),
            ('is_SetGamma', [c_int, c_int], c_int)
        ]
        for name, args, rest in funcs:
            try:
                f = getattr(self.sdk, name)
                f.argtypes = args
                f.restype = rest
            except AttributeError:
                # some SDKs might have different names or missing functions
                pass

        # initialize
        self.hCam = c_int(0)
        if getattr(self.sdk, 'is_InitCamera')(byref(self.hCam), None) != IS_SUCCESS:
            QMessageBox.critical(None, "Camera Error", "is_InitCamera failed")
            raise RuntimeError("Camera init failed")

        # sensor info
        sensor = SENSORINFO()
        if getattr(self.sdk, 'is_GetSensorInfo')(self.hCam, byref(sensor)) == IS_SUCCESS:
            self.width, self.height = int(sensor.nMaxWidth), int(sensor.nMaxHeight)
        else:
            self.width, self.height = 640, 480

        # set color mode & display mode
        if hasattr(self.sdk, 'is_SetColorMode'):
            self.sdk.is_SetColorMode(self.hCam, IS_CM_MONO8)
        if hasattr(self.sdk, 'is_SetDisplayMode'):
            self.sdk.is_SetDisplayMode(self.hCam, IS_SET_DM_DIB)

        # AOI (full sensor)
        if hasattr(self.sdk, 'is_SetImageAOI'):
            self.sdk.is_SetImageAOI(self.hCam, 0, 0, self.width, self.height)

        # allocate image memory
        self.mem_ptr = c_void_p()
        self.mem_id = c_int()
        if hasattr(self.sdk, 'is_AllocImageMem'):
            if self.sdk.is_AllocImageMem(self.hCam, self.width, self.height, 8, byref(self.mem_ptr), byref(self.mem_id)) != IS_SUCCESS:
                QMessageBox.critical(None, "Memory Error", "is_AllocImageMem failed")
                raise RuntimeError("Memory alloc failed")
            # set the memory
            self.sdk.is_SetImageMem(self.hCam, self.mem_ptr, self.mem_id)

    def set_exposure(self, ms: float):
        """Set exposure in milliseconds."""
        if hasattr(self.sdk, 'is_Exposure'):
            exp = c_double(ms)
            self.sdk.is_Exposure(self.hCam, IS_EXPOSURE_CMD_SET_EXPOSURE, byref(exp), sizeof(c_double))

    def set_gain(self, gain_val: int):
        """Set hardware gain (master)."""
        if hasattr(self.sdk, 'is_SetHardwareGain'):
            self.sdk.is_SetHardwareGain(self.hCam, int(gain_val), 0, 0, 0)

    def set_gamma(self, gamma_val: int):
        if hasattr(self.sdk, 'is_SetGamma'):
            self.sdk.is_SetGamma(self.hCam, c_int(gamma_val))

    def freeze_and_get_frame(self):
        """Freeze (grab) a frame and return a numpy array (height x width)."""
        if hasattr(self.sdk, 'is_FreezeVideo'):
            if self.sdk.is_FreezeVideo(self.hCam, IS_WAIT) != IS_SUCCESS:
                raise RuntimeError("FreezeVideo failed")
        # get pointer
        ptr_value = self.mem_ptr.value
        if not ptr_value:
            raise RuntimeError("Null memory pointer")
        buf = (c_ubyte * (self.width * self.height)).from_address(ptr_value)
        arr = (c_ubyte * (self.width * self.height)).from_address(ptr_value)
        # convert to numpy
        import numpy as np
        np_img = np.ctypeslib.as_array(buf).reshape((self.height, self.width)).copy()
        return np_img

    def release(self):
        """Free memory and exit camera."""
        if hasattr(self.sdk, 'is_FreeImageMem') and self.mem_ptr:
            try:
                self.sdk.is_FreeImageMem(self.hCam, self.mem_ptr, self.mem_id)
            except Exception:
                pass
        if hasattr(self.sdk, 'is_ExitCamera'):
            try:
                self.sdk.is_ExitCamera(self.hCam)
            except Exception:
                pass
