"""
@Copyright (C): 2015-2024, Shenzhen Yahboom Tech
@Author: clhchan
@Date: 2024-07-25
@Modified: 2025-11-28 (한글 주석 적용)
"""

import cv2
import ipywidgets.widgets as widgets
import threading
import time
import enum

# 주피터 노트북용 이미지 위젯 생성
image_widget = widgets.Image(format="jpeg", width=640, height=480)


def bgr8_to_jpeg(value, quality=75):
    """OpenCV 이미지(BGR)를 JPEG 포맷으로 변환"""
    return bytes(cv2.imencode(".jpg", value)[1])


# 카메라 초기화 (디바이스 번호 0번: /dev/video0)
image = cv2.VideoCapture(0)

# 해상도 설정
width = 640
height = 480
image.set(cv2.CAP_PROP_FRAME_WIDTH, width)  # 이미지 너비 설정
image.set(cv2.CAP_PROP_FRAME_HEIGHT, height)  # 이미지 높이 설정

# 추가 설정 (주석 처리됨 - 필요시 활성화)
# image.set(3, 600)       # 너비 설정 (숫자 코드 사용)
# image.set(4, 500)       # 높이 설정
# image.set(5, 30)        # 프레임 레이트(FPS) 설정
# image.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc('M', 'J', 'P', 'G')) # 코덱 설정
# image.set(cv2.CAP_PROP_BRIGHTNESS, 40) # 밝기 설정 (-64 ~ 64, 기본값 0.0)
# image.set(cv2.CAP_PROP_CONTRAST, 50)   # 대비 설정 (-64 ~ 64, 기본값 2.0)
# image.set(cv2.CAP_PROP_EXPOSURE, 156)  # 노출 설정 (1.0 ~ 5000, 기본값 156.0)

# 첫 번째 프레임 읽기 및 테스트
ret, frame = image.read()  # 카메라 데이터 읽기
if ret:
    image_widget.value = bgr8_to_jpeg(frame)

# 실행 환경 판별: 주피터 노트북이면 위젯, 터미널이면 cv2.imshow 창 사용
IN_JUPYTER = "display" in globals()

try:
    if IN_JUPYTER:
        display(image_widget)  # 카메라 컴포넌트 화면에 표시
    else:
        print("[INFO] Terminal mode: showing camera in an OpenCV window. Press 'q' or ESC to quit.")
        if not image.isOpened():
            print("[ERROR] Camera not opened. Check /dev/video0 connection.")

    while True:
        ret, frame = image.read()
        if not ret:
            time.sleep(0.010)
            continue

        if IN_JUPYTER:
            image_widget.value = bgr8_to_jpeg(frame)
            time.sleep(0.010)
        else:
            cv2.imshow("Camera Test", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):  # q 또는 ESC로 종료
                break

except KeyboardInterrupt:
    print(" Program terminated! ")

finally:
    image.release()  # 카메라 자원 해제
    if not IN_JUPYTER:
        cv2.destroyAllWindows()
