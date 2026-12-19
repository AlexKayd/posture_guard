"""
overlay.py — Полупрозрачное РАЗМЫТОЕ окно поверх всех окон.

Когда человек сутулится слишком долго:
1. Делаем скриншот текущего экрана
2. Размываем его через Gaussian Blur
3. Показываем размытое изображение поверх всех окон
4. ПЛАВНО появляемся (анимация прозрачности)

Когда человек выпрямляется:
1. ПЛАВНО исчезаем (анимация прозрачности)
2. Закрываем оверлей

Важно: оверлей пропускает клики мыши,
поэтому человек может продолжать работать.
"""

from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout, QApplication
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PyQt5.QtGui import QFont, QPixmap, QImage
from PIL import Image, ImageFilter
import numpy as np


class OverlayWindow(QWidget):
    """Полноэкранное окно с размытием и плавной анимацией."""

    def __init__(self):
        super().__init__()

        # ─── Настройки окна ───
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        # Прозрачно для мыши — клики проходят сквозь
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

        # Растягиваем на весь экран
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen)

        # Начальная прозрачность = 0 (невидимо)
        self.setWindowOpacity(0.0)

        # ─── QLabel для размытого изображения ───
        self.label = QLabel(self)
        self.label.setGeometry(self.rect())
        self.label.setAlignment(Qt.AlignCenter)

        # ─── Надпись поверх размытия ───
        self.text_label = QLabel("⚠️  Выпрями спину!  ⚠️", self)
        self.text_label.setGeometry(self.rect())
        self.text_label.setAlignment(Qt.AlignCenter)
        self.text_label.setFont(QFont("Arial", 36, QFont.Bold))
        self.text_label.setStyleSheet(
            "color: rgba(255, 165, 0, 255);"
            "background: transparent;"
            "text-shadow: "
            "-2px -2px 0 #000, "
            "2px -2px 0 #000, "
            "-2px 2px 0 #000, "
            "2px 2px 0 #000, "
            "0px -2px 0 #000, "
            "0px 2px 0 #000, "
            "-2px 0px 0 #000, "
            "2px 0px 0 #000;"
        )
        self.text_label.hide()  # Скрываем до активации

        # ─── Анимация прозрачности ───
        self.animation = QPropertyAnimation(self, b"windowOpacity")
        self.animation.setDuration(800)  # 800 мс — плавное появление/исчезновение
        self.animation.setEasingCurve(QEasingCurve.InOutQuad)

        # Таймер для обновления размера при изменении экрана
        self.hide()

    def _capture_and_blur_screen(self):
        """
        Делает скриншот экрана и размывает его.
        Возвращает QPixmap с размытым изображением.
        """
        # Захватываем весь экран
        screen = QApplication.primaryScreen()
        screenshot = screen.grabWindow(0)

        # Конвертируем QPixmap → QImage → PIL Image
        qimage = screenshot.toImage().convertToFormat(QImage.Format_RGB888)
        width = qimage.width()
        height = qimage.height()

        # Получаем байты из QImage
        ptr = qimage.bits()
        # В PyQt5 bits() возвращает sip.voidptr, нужен bytes
        byte_data = ptr.asstring(qimage.byteCount())

        # Создаём PIL Image
        pil_image = Image.frombytes("RGB", (width, height), byte_data)

        # Применяем размытие (сильное — для эффекта)
        blurred = pil_image.filter(ImageFilter.GaussianBlur(radius=25))

        # Конвертируем обратно в QPixmap
        # PIL → bytes → QImage → QPixmap
        blurred_bytes = blurred.tobytes()
        qimage_blurred = QImage(
            blurred_bytes, width, height,
            width * 3, QImage.Format_RGB888
        )
        pixmap = QPixmap.fromImage(qimage_blurred)

        return pixmap

    def show_warning(self):
        """Показать размытие с плавной анимацией появления."""
        # Делаем скриншот и размываем
        blurred_pixmap = self._capture_and_blur_screen()

        # Устанавливаем размытое изображение в label
        self.label.setPixmap(blurred_pixmap)
        self.label.setScaledContents(True)
        self.label.setGeometry(self.rect())

        # Показываем текст поверх
        self.text_label.show()
        self.text_label.raise_()

        # Показываем окно
        self.show()
        self.raise_()

        # Запускаем анимацию появления: прозрачность 0 → 0.85
        self.animation.stop()
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(0.85)
        self.animation.start()

    def hide_warning(self):
        """Скрыть размытие с плавной анимацией исчезновения."""
        # Запускаем анимацию исчезновения: прозрачность → 0
        self.animation.stop()
        self.animation.setStartValue(self.windowOpacity())
        self.animation.setEndValue(0.0)
        self.animation.start()

        # После завершения анимации — скрываем окно
        QTimer.singleShot(850, self._cleanup_after_hide)

    def _cleanup_after_hide(self):
        """Очистка после завершения анимации скрытия."""
        self.hide()
        self.text_label.hide()
        self.label.clear()

    def resizeEvent(self, event):
        """Обновляем размеры элементов при изменении окна."""
        super().resizeEvent(event)
        self.label.setGeometry(self.rect())
        self.text_label.setGeometry(self.rect())