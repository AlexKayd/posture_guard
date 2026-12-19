"""
detector.py — Захват видео с камеры и определение позы через MediaPipe.
Версия для MediaPipe 1.0.1+ (новый API с tasks).
"""

import os
import cv2
import mediapipe as mp
from core.calculator import calculate_posture_score

# Новый API MediaPipe
BaseOptions = mp.tasks.BaseOptions
PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
VisionRunningMode = mp.tasks.vision.RunningMode


class PoseDetector:
    """Класс для определения позы человека через веб-камеру."""

    def __init__(self, camera_index=0, min_det_conf=0.5, min_track_conf=0.5):
        # Путь к файлу модели (должен лежать в корне проекта)
        model_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "pose_landmarker_lite.task"
        )

        if not os.path.exists(model_path):
            print("⚠️ ОШИБКА: Не найден файл модели!")
            print(f"   Ожидался по пути: {model_path}")
            print("   Скачай его по ссылке:")
            print("   https://storage.googleapis.com/mediapipe-models/")
            print("   pose_landmarker/pose_landmarker_lite/float16/latest/")
            print("   pose_landmarker_lite.task")
            raise FileNotFoundError(f"Model not found: {model_path}")

        # Создаём опции для landmarker'а
        self.options = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path),
            running_mode=VisionRunningMode.VIDEO,
            min_pose_detection_confidence=min_det_conf,
            min_pose_presence_confidence=min_track_conf,
            min_tracking_confidence=min_track_conf,
            num_poses=1
        )

        # Создаём landmarker
        self.landmarker = PoseLandmarker.create_from_options(self.options)

        # Открываем веб-камеру
        self.cap = cv2.VideoCapture(camera_index)

        if not self.cap.isOpened():
            print("⚠️ ОШИБКА: Не удалось открыть камеру!")
            print("   Попробуй изменить CAMERA_INDEX в config.py")

        # Счётчик кадров для VIDEO-режима
        self.frame_counter = 0

    def get_score(self):
        """
        Берёт один кадр с камеры и считает скор осанки.

        Возвращает:
            score — число (чем больше, тем ровнее) или None
        """
        success, frame = self.cap.read()
        if not success:
            return None

        # MediaPipe работает с RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Конвертируем в формат MediaPipe Image
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # Прогоняем через landmarker (VIDEO-режим требует timestamp)
        self.frame_counter += 1
        timestamp_ms = self.frame_counter * 33  # ~30 FPS
        results = self.landmarker.detect_for_video(mp_image, timestamp_ms)

        # Если поза найдена
        if results.pose_landmarks and len(results.pose_landmarks) > 0:
            landmarks = results.pose_landmarks[0]
            score = calculate_posture_score(landmarks)
            return score

        return None

    def release(self):
        """Освобождает камеру и закрывает модель."""
        self.cap.release()
        self.landmarker.close()