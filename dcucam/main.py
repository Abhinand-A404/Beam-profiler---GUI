import sys
from PyQt5.QtWidgets import QApplication
from .gui.app_window import CCDCameraGUI

if __name__ == '__main__':
    app = QApplication(sys.argv)
    gui = CCDCameraGUI()
    gui.show()
    sys.exit(app.exec_())
