from PyQt6.QtWidgets import QMainWindow, QApplication, QSystemTrayIcon

from openfreebuds import IOpenFreebuds
from openfreebuds_qt.utils.updater.service import OfbQtUpdaterService


class IOfbMainWindow(QMainWindow):
    def bring_to_front(self):
        """Restore a minimized/hidden window, including after monitor changes."""
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        screens = QApplication.screens()
        if screens and not any(self.frameGeometry().intersects(s.availableGeometry()) for s in screens):
            self.move(screens[0].availableGeometry().center() - self.rect().center())
        self.raise_()
        self.activateWindow()

    async def boot(self):
        raise NotImplementedError("Not implemented")


class IOfbTrayIcon(QSystemTrayIcon):
    """
    Generic model for OpenFreebuds Tray Icon
    """

    async def boot(self):
        raise NotImplementedError("Not implemented")

    async def close(self):
        raise NotImplementedError("Not implemented")


class IOfbQtApplication(QApplication):
    qt_app: QApplication = super(QApplication)
    main_window: IOfbMainWindow
    ofb: IOpenFreebuds
    tray: IOfbTrayIcon
    updater_service: OfbQtUpdaterService

    async def exit(self, ret_code: int = 0):
        raise NotImplementedError("Not implemented")
