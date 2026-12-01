# -*- coding: utf-8 -*-
"""
설정 바 (OpenCV 기본 트랙바)

  - 목록의 문자열(그룹 제목)은 코드 정리용이며 화면에는 표시하지 않습니다.
  - 트랙바는 목록 순서대로 (그룹끼리 모여서) 생성됩니다.

사용법:
    items = [
        "Camera direction",                       # 문자열 = 그룹 제목
        ("servo_1_angle", "Cam Pan", 95, 180),    # (키, 이름, 기본값, 최대값)
    ]
    panel = SettingsPanel("Camera Settings", items)
    while True:
        params = panel.all()
        cv2.imshow("Raspbot Dashboard", panel.compose(dashboard))
"""

import cv2

class SettingsPanel:
    # 트랙바는 창에 직접 붙으므로 대시보드 옆에 추가되는 폭은 없음
    WIDTH = 0

    def __init__(self, window_name, items):
        self.win = window_name
        self.sliders = {}  # 키 → (트랙바 이름, 최대값)
        cv2.namedWindow(self.win, cv2.WINDOW_NORMAL)

        for item in items:
            if isinstance(item, str):
                continue  # 그룹 제목은 코드 정리용 (화면에는 표시하지 않음)
            key, label, default, maximum = item
            cv2.createTrackbar(label, self.win, int(default), int(maximum), lambda _x: None)
            self.sliders[key] = (label, int(maximum))

        self.height = 0

    # ── 값 읽기/쓰기 ──
    def get(self, key):
        return cv2.getTrackbarPos(self.sliders[key][0], self.win)

    def set(self, key, value):
        label, maximum = self.sliders[key]
        cv2.setTrackbarPos(label, self.win, int(max(0, min(value, maximum))))

    def all(self):
        return {key: self.get(key) for key in self.sliders}

    def compose(self, image):
        """트랙바는 창에 직접 붙어 있으므로 이미지는 그대로 반환"""
        return image
