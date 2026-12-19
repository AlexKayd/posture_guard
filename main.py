"""
main.py — Главный файл программы PostureGuard.

Теперь с КАЛИБРОВКОЙ:
1. Садишься ровно
2. Нажимаешь "📏 Запомнить мою норму"
3. Программа запоминает твой эталонный скор
4. Дальше сравнивает текущий скор с эталоном
"""
import os
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

import sys
import time

from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout,
    QPushButton
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont

from config import (
    POSTURE_DROP_PERCENT, BAD_POSTURE_SECONDS, FPS,
    CAMERA_INDEX, MIN_DETECTION_CONFIDENCE, MIN_TRACKING_CONFIDENCE
)
from core.detector import PoseDetector
from ui.overlay import OverlayWindow


class MainWindow(QWidget):
    """Главное окно программы с информацией о позе."""

    def __init__(self):
        super().__init__()

        self.setWindowTitle("🛡️Проверка осанки")
        self.setFixedSize(600, 420)

        # ─── Детектор позы ───
        self.detector = PoseDetector(
            camera_index=CAMERA_INDEX,
            min_det_conf=MIN_DETECTION_CONFIDENCE,
            min_track_conf=MIN_TRACKING_CONFIDENCE
        )

        # ─── Переменные ───
        self.baseline_score = None      # Эталонный скор (после калибровки)
        self.bad_posture_start = None   # Когда началась плохая поза
        self.is_warning = False         # Показываем ли предупреждение

        # ─── Элементы интерфейса ───

        # title = QLabel("🛡️ Проверка осанки")
        # title.setFont(QFont("Arial", 18, QFont.Bold))
        # title.setAlignment(Qt.AlignCenter)

        # Текущий скор
        self.score_label = QLabel("Осанка: --")
        self.score_label.setFont(QFont("Arial", 26, QFont.Bold))
        self.score_label.setAlignment(Qt.AlignCenter)

        # Статус
        self.status_label = QLabel("⚙️ Откалибруй свою осанку")
        self.status_label.setFont(QFont("Arial", 14))
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("color: orange;")

        # Подсказка
        # self.hint_label = QLabel(
        #     f"Порог падения: {POSTURE_DROP_PERCENT}% | "
        #     f"Время: {BAD_POSTURE_SECONDS} сек"
        # )
        # self.hint_label.setFont(QFont("Arial", 10))
        # self.hint_label.setAlignment(Qt.AlignCenter)
        # self.hint_label.setStyleSheet("color: gray;")

        # Кнопка калибровки
        self.calibrate_btn = QPushButton("📏 Запомнить мою норму")
        self.calibrate_btn.setFont(QFont("Arial", 14, QFont.Bold))
        self.calibrate_btn.setFixedHeight(50)
        self.calibrate_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; border-radius: 8px;"
        )
        self.calibrate_btn.clicked.connect(self.calibrate)

        # Кнопка выхода
        self.quit_btn = QPushButton("Выход")
        self.quit_btn.setFont(QFont("Arial", 13))
        self.quit_btn.setFixedHeight(40)
        self.quit_btn.clicked.connect(self.quit_app)

        # ─── Layout ───
        layout = QVBoxLayout()
        # layout.addWidget(title)
        layout.addSpacing(10)
        layout.addWidget(self.score_label)
        layout.addWidget(self.status_label)
        # layout.addWidget(self.hint_label)
        layout.addSpacing(15)
        layout.addWidget(self.calibrate_btn)
        layout.addWidget(self.quit_btn)
        self.setLayout(layout)

        # ─── Оверлей ───
        self.overlay = OverlayWindow()

        # ─── Таймер ───
        self.timer = QTimer()
        self.timer.timeout.connect(self.check_posture)
        self.timer.start(1000 // FPS)

    def calibrate(self):
        """
        Запоминает текущий скор как эталон (норму).
        Пользователь должен сидеть РОВНО, нажимая эту кнопку.
        """
        score = self.detector.get_score()
        if score is None:
            self.status_label.setText("❌ Не вижу тебя! Сядь в кадр.")
            self.status_label.setStyleSheet("color: red;")
            return

        self.baseline_score = score
        self.status_label.setText("✅ Норма запомнена!")
        self.status_label.setStyleSheet("color: green; font-weight: bold;")
        self.calibrate_btn.setText(
            f"✅ Норма: {score:.2f} (нажми, чтобы обновить)"
        )
        self.bad_posture_start = None
        if self.is_warning:
            self._hide_warning()

    def check_posture(self):
        """Проверяет позу FPS раз в секунду."""

        score = self.detector.get_score()

        if score is None:
            self.score_label.setText("Осанка: не обнаружена")
            self.bad_posture_start = None
            if self.is_warning:
                self._hide_warning()
            return

        # Обновляем отображение текущего скора
        self.score_label.setText(f"Твоя осанка: {score:.2f}")

        # Если ещё не откалиброваны — не проверяем
        if self.baseline_score is None:
            return

        # ─── Считаем, насколько упал скор относительно эталона ───
        # Например: baseline = 1.5, current = 1.0
        # Падение = (1.5 - 1.0) / 1.5 * 100% = 33%
        drop_percent = (
            (self.baseline_score - score) / self.baseline_score * 100
        )

        if drop_percent > POSTURE_DROP_PERCENT:
            # Скор упал больше порога → плохая поза
            if self.bad_posture_start is None:
                self.bad_posture_start = time.time()
            else:
                elapsed = time.time() - self.bad_posture_start
                if elapsed >= BAD_POSTURE_SECONDS and not self.is_warning:
                    self._show_warning(drop_percent)
        else:
            # Скор в норме
            self.bad_posture_start = None
            if self.is_warning:
                self._hide_warning()

    def _show_warning(self, drop_percent):
        """Показать предупреждение."""
        self.is_warning = True
        self.status_label.setText(
            f"⚠️ Сутулишься!"
        )
        self.status_label.setStyleSheet("color: red; font-weight: bold;")
        self.overlay.show_warning()

    def _hide_warning(self):
        """Скрыть предупреждение."""
        self.is_warning = False
        self.status_label.setText("✅ Осанка в норме")
        self.status_label.setStyleSheet("color: green;")
        self.overlay.hide_warning()

    def quit_app(self):
        """Корректно закрыть всё."""
        self.timer.stop()
        self.detector.release()
        self.overlay.close()
        QApplication.quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())