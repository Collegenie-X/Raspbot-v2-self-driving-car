#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
[5차시] 속도 정밀 측정기 — 단계별 시간을 따로 재서 "어디가 느린지" 와 "최대 몇 FPS 가능한지" 를 계산

  ■ 왜 필요한가
    화면의 FPS 하나로는 카메라가 느린지, YOLO 가 느린지, 화면 그리기가 느린지 알 수 없습니다.
    이 파일은 모터를 움직이지 않고 아래 단계를 하나씩 여러 번 재서 평균 · 중간값 · 상위 95% · 최악 값을 보여 줍니다.
    ★ 보수적 측정: 최대 FPS 계산은 평균이 아닌 95% 시간을 쓰고, 화면 그리기 시간을 항상 포함합니다.
      ⑤ 에서는 실제로 쓰레드를 함께 돌려 CPU 를 나눠 쓰는 영향까지 잽니다.

      ① 카메라   : cap.read() 로 새 프레임이 1초에 몇 장 오나 (기본 설정 / MJPG + 30fps 요청 비교)
      ② 차선     : D.process_lane(frame)
      ③ YOLO     : D.detect(det, frame)
      ④ 화면     : D.dashboard(...) 만들기 + D.show + cv2.waitKey(1)

    그리고 이 숫자로 04 · 05 · 06 이 이론상 최대 몇 FPS 까지 가능한지 계산합니다.

  ■ 20 FPS 를 넘으려면
    06 · 07 의 차선 판단 속도는 "카메라 FPS" 를 넘을 수 없습니다 (새 프레임이 있어야 새로 판단).
    많은 USB 카메라는 어두우면 노출 시간이 길어져 15fps 로 떨어지고, 기본 형식(YUYV)에서는 30fps 가 안 나오기도 합니다.
    → ① 결과에서 MJPG + 30fps 요청이 더 빠르면 그 설정을 쓰는 것이 가장 효과가 큽니다.

  실행:  python3 speed_test.py            (화면 설정은 config.py 를 따름)
         python3 speed_test.py --seconds 5 (카메라 측정 시간, 기본 3초)
  ※ 모터는 움직이지 않습니다. 결과는 터미널에 표로 출력됩니다.
"""
import sys
import threading
import time

import cv2
import numpy as np

import config as C
import day5_drive as D


def stats(ms):
    """밀리초 목록 → (평균, 중간값, 상위 95%, 최악)."""
    a = np.array(ms, dtype=float)
    return a.mean(), np.median(a), np.percentile(a, 95), a.max()


def row(name, ms):
    mean, med, p95, worst = stats(ms)
    print(f"  {name:<22} 평균 {mean:7.1f}ms  중간 {med:7.1f}  95% {p95:7.1f}  최악 {worst:7.1f}"
          f"   → 이것만 하면 {1000 / max(p95, 1e-6):6.1f} FPS (95% 기준)")
    return p95                            # ★ 보수적: 평균 대신 상위 95% 값으로 계산


def time_it(fn, n):
    """fn 을 n 번 실행하며 한 번마다 걸린 시간(ms) 목록을 돌려준다 (첫 3번은 준비 운동으로 버림)."""
    for _ in range(3):
        fn()
    out = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t0) * 1000)
    return out


def camera_rate(cap, seconds):
    """seconds 초 동안 cap.read() 성공 횟수와 read 한 번의 시간 목록."""
    for _ in range(5):                    # 노출 · 버퍼 안정화
        cap.read()
    n, ms, t_end = 0, [], time.perf_counter() + seconds
    t_start = time.perf_counter()
    while time.perf_counter() < t_end:
        t0 = time.perf_counter()
        ok, frame = cap.read()
        ms.append((time.perf_counter() - t0) * 1000)
        n += bool(ok and D.frame_ok(frame))
    return n / (time.perf_counter() - t_start), ms


def fourcc_name(cap):
    v = int(cap.get(cv2.CAP_PROP_FOURCC))
    return "".join(chr((v >> 8 * i) & 0xFF) for i in range(4)) if v else "?"


def main():
    seconds = float(sys.argv[sys.argv.index("--seconds") + 1]) if "--seconds" in sys.argv else 3.0
    print(f"\n[설정] 해상도 {C.CAM_W}x{C.CAM_H}, 화면 {'ON' if C.SHOW_SCREEN else 'OFF'} "
          f"x{C.SCREEN_SCALE} 칸 {C.SCREEN_PANELS}, YOLO_EVERY {C.YOLO_EVERY}")

    # ① 카메라 -------------------------------------------------------
    print("\n■ ① 카메라 (cap.read 로 새 프레임이 1초에 몇 장 오나)")
    cap = D.open_camera()
    D.apply_camera(cap)
    cam_fps, cam_ms = camera_rate(cap, seconds)
    print(f"  기본 설정        : {cam_fps:5.1f} FPS  (형식 {fourcc_name(cap)}, 카메라가 알려 준 FPS {cap.get(cv2.CAP_PROP_FPS):.0f})")
    try:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAM_W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAM_H)
        mj_fps, _ = camera_rate(cap, seconds)
        print(f"  MJPG + 30fps 요청: {mj_fps:5.1f} FPS  (형식 {fourcc_name(cap)})")
        if mj_fps > cam_fps * 1.15:
            print("  → MJPG 가 더 빠름: day5_drive.open_camera 에 같은 cap.set 2줄을 넣으면 카메라 FPS 가 올라갑니다.")
        cam_fps = max(cam_fps, mj_fps)
    except Exception as e:
        print("  MJPG 설정 실패:", e)
    if cam_fps < 20:
        print("  → 20 FPS 미만: 조명을 밝게 하거나 CAM_BRIGHTNESS · CAM_GAIN 을 올려 보세요 (어두우면 노출이 길어져 느려짐).")

    ok, frame = cap.read()
    if not ok or not D.frame_ok(frame):
        print("\n카메라 프레임이 없어 ②~④ 는 검은 화면으로 잽니다.")
        frame = np.zeros((C.CAM_H, C.CAM_W, 3), np.uint8)

    # ② 차선 · ③ YOLO · ④ 화면 ---------------------------------------
    print("\n■ ②~④ 단계별 시간 (같은 프레임으로 반복)")
    lane = row("② 차선 process_lane", time_it(lambda: D.process_lane(frame), 100))

    det = D.load_detector()
    if det is not None:
        yolo = row("③ YOLO detect", time_it(lambda: D.detect(det, frame), 30))
    else:
        yolo = 0.0
        print("  ③ YOLO detect          모델 없음 → 0 으로 계산")

    direction, views, sums = D.process_lane(frame)
    found, boxes = D.detect(det, frame) if det is not None else ({}, [])
    win = "speed_test.py"
    D.open_window(win)

    img = D.dashboard(frame, views, boxes, direction, sums, "GO", True, 0.0, True)
    t_db = row("④-1 dashboard 만들기", time_it(
        lambda: D.dashboard(frame, views, boxes, direction, sums, "GO", True, 0.0, True), 50))
    t_im = row("④-2 imshow (D.show)", time_it(lambda: D.show(win, img), 50))
    t_wk = row("④-3 waitKey(1)", time_it(lambda: cv2.waitKey(1), 50))
    screen = t_db + t_im + t_wk
    print(f"  {'④ 화면 합계':<20} {screen:7.1f}ms (95% 기준, 그리기 + imshow + waitKey)")
    print(f"\n  ★ 한 프레임 전체 (차선 + 화면) = {lane:.1f} + {screen:.1f} = {lane + screen:.1f}ms"
          f"  → 최대 {1000 / max(lane + screen, 1e-6):.1f} FPS  (YOLO 는 06 · 07 에선 따로, 04 · 05 에선 더해짐)")

    # 이론상 최대 FPS ------------------------------------------------
    #   ★ 보수적: 각 단계는 "평균" 이 아니라 "95%" 시간, 화면 그리기 시간도 항상 포함
    cam_ms_per = 1000 / max(cam_fps, 1e-6)
    work = lane + screen
    print("\n■ 이론상 최대 FPS — 보수적 (단계별 95% 시간 합, 화면 그리기 포함)")
    f04 = 1000 / max(cam_ms_per + work + yolo, 1e-6)
    every = max(int(C.YOLO_EVERY), 1)
    f05_avg = 1000 / max(cam_ms_per + work + yolo / every, 1e-6)
    f05_worst = 1000 / max(cam_ms_per + work + yolo, 1e-6)
    f06 = min(cam_fps, 1000 / max(work, 1e-6))
    yolo_fps = 1000 / yolo if yolo else 0.0
    print(f"  04 (매 프레임 YOLO, 순서대로)       : {f04:5.1f} FPS")
    print(f"  05 (YOLO {every}프레임마다, 순서대로)     : 평균 {f05_avg:5.1f} FPS, YOLO 바퀴는 {f05_worst:5.1f} FPS 로 멈칫")
    print(f"  06 · 07 (쓰레드)                   : {f06:5.1f} FPS  (카메라 {cam_fps:.1f} 와 처리 {1000 / max(work, 1e-6):.1f} 중 작은 값)")
    print(f"  06 · 07 의 YOLO 결과 갱신           : 약 {yolo_fps:5.1f} 번/초 (쓰레드끼리 CPU 를 나눠 쓰면 조금 더 느려짐)")
    print("\n  ※ 실제 주행 값은 07 상태바의 LOOP · CAM · YOLO 와 비교하세요."
          "\n  ※ 06 · 07 이 20 FPS 를 넘으려면 ① 카메라 FPS 가 먼저 20 을 넘어야 합니다.")

    # ⑤ 실제 동시 실행 (06 · 07 과 같은 구조) ---------------------------------
    real_run(cap, det, win, seconds * 2)

    cap.release()
    cv2.destroyAllWindows()


def real_run(cap, det, win, seconds):
    """06 · 07 처럼 카메라 · YOLO 쓰레드를 실제로 돌리면서, 메인이 새 프레임마다
    [차선 → 화면 그리기 → waitKey] 를 끝까지 한 횟수와 한 바퀴 시간을 잰다 (모터 없음).
    쓰레드끼리 CPU 를 나눠 쓰는 영향까지 들어가므로 이론값보다 정직한 숫자다.
    """
    print(f"\n■ ⑤ 실제 동시 실행 {seconds:.0f}초 (카메라 + YOLO 쓰레드 + 메인, 그리기 포함)")
    stop, lock = threading.Event(), threading.Lock()
    sh = {"frame": None, "t": 0.0, "boxes": [], "cam": 0, "yolo": 0}

    def cam():
        while not stop.is_set():
            ok, f = cap.read()
            if ok and D.frame_ok(f):
                with lock:
                    sh["frame"], sh["t"] = f, time.perf_counter()
                    sh["cam"] += 1

    def yolo():
        while not stop.is_set() and det is not None:
            with lock:
                f = None if sh["frame"] is None else sh["frame"].copy()
            if f is None:
                time.sleep(0.01)
                continue
            _, b = D.detect(det, f)
            with lock:
                sh["boxes"] = b
                sh["yolo"] += 1

    threads = [threading.Thread(target=cam, daemon=True), threading.Thread(target=yolo, daemon=True)]
    for t in threads:
        t.start()
    time.sleep(1.0)                                    # 준비 운동
    with lock:
        sh["cam"] = sh["yolo"] = 0
    cycles, last_t = [], 0.0
    parts = {"차선": [], "dashboard": [], "imshow": [], "waitKey": []}
    t_start = time.perf_counter()
    while time.perf_counter() - t_start < seconds:
        with lock:
            new = sh["frame"] is not None and sh["t"] != last_t
            f, last_t, boxes = (sh["frame"].copy(), sh["t"], list(sh["boxes"])) if new else (None, last_t, [])
        if not new:
            cv2.waitKey(1)
            continue
        t0 = time.perf_counter()
        d, v, su = D.process_lane(f)
        t1 = time.perf_counter()
        img = D.dashboard(f, v, boxes, d, su, "GO", True, 0.0, True)
        t2 = time.perf_counter()
        D.show(win, img)
        t3 = time.perf_counter()
        cv2.waitKey(1)
        t4 = time.perf_counter()
        for k, a, b in (("차선", t0, t1), ("dashboard", t1, t2), ("imshow", t2, t3), ("waitKey", t3, t4)):
            parts[k].append((b - a) * 1000)
        cycles.append((t4 - t0) * 1000)       # ★ 한 프레임 전체 = 차선 + 그리기 + imshow + waitKey
    el = time.perf_counter() - t_start
    stop.set()
    for t in threads:
        t.join(timeout=1.0)
    with lock:
        cam_n, yolo_n = sh["cam"], sh["yolo"]
    print(f"  카메라  : {cam_n / el:5.1f} FPS")
    print(f"  LOOP    : {len(cycles) / el:5.1f} FPS  (새 프레임을 그리기까지 끝낸 횟수)")
    if cycles:
        for k, v in parts.items():
            row(f"  {k}", v)
        row("  ★ 한 프레임 전체", cycles)
    print(f"  YOLO    : {yolo_n / el:5.1f} 번/초")
    print("  → 이 값이 07 상태바의 LOOP · CAM · YOLO 와 비슷해야 정상입니다. 이론값과 차이 = CPU 나눠 쓰기 영향.")


if __name__ == "__main__":
    main()
