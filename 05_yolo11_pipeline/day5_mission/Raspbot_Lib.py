#!/usr/bin/env python3
# coding: utf-8
"""
Raspbot V2 제조사 라이브러리 (Yahboom) — 한국어 주석판

  ■ 이 파일의 역할
    라즈베리파이 ↔ Raspbot 확장보드를 I2C 로 연결해서 모터 · 서보 · LED 바 · 부저 ·
    적외선 · 초음파를 제어합니다. 5차시 코드는 day5_drive.py 에서 Raspbot() 하나만 만들어 씁니다.

  ■ 동작 원리
    확장보드 I2C 주소(0x2B)의 "레지스터 번호"에 [값, 값, ...] 을 써 넣으면 보드가 그대로 실행합니다.
      0x01 모터 · 0x02 서보 · 0x03 LED 전체 · 0x04 LED 하나 · 0x05 적외선 ·
      0x06 부저 · 0x07 초음파 · 0x08 LED 밝기 전체 · 0x09 LED 밝기 하나
    읽기: 0x0a 라인 센서 · 0x0c 적외선 리모컨 값 · 0x1a/0x1b 초음파 거리(하위/상위 바이트)

  ■ 5차시에서 쓰는 함수
    Ctrl_Muto(모터) · Ctrl_Servo(서보) · Ctrl_BEEP_Switch(부저) · Ctrl_WQ2812_ALL(LED 바)

  ※ 제조사 코드는 그대로 두고 주석만 한국어로 바꿨습니다. (코드 동작은 원본과 같음)
"""

import smbus
import time, random
import math

PI5Car_I2CADDR = 0x2B  # 확장보드 I2C 주소


class Raspbot:

    def get_i2c_device(self, address, i2c_bus):
        """I2C 버스를 열어 확장보드와 통신할 장치 객체를 돌려준다.
        address 는 self._addr 에 저장해 두고, 이후 모든 읽기 · 쓰기에 쓴다.
        i2c_bus 가 None 이면 1번 버스(라즈베리파이 기본 GPIO I2C)를 쓴다.
        """
        self._addr = address
        if i2c_bus is None:
            return smbus.SMBus(1)
        else:
            return smbus.SMBus(i2c_bus)

    def __init__(self):
        """Raspbot 객체를 만들 때 I2C 1번 버스로 확장보드(0x2B)에 연결한다.
        라즈베리파이가 아니면(smbus 없음) import 단계에서, 보드가 꺼져 있으면 여기서 오류가 난다.
        5차시 코드는 day5_drive.py 에서 한 번만 만들어 bot 으로 같이 쓴다.
        """
        # I2C 장치 만들기
        self._device = self.get_i2c_device(PI5Car_I2CADDR, 1)

    # ---------- 데이터 쓰기 ----------
    def write_u8(self, reg, data):
        """레지스터 reg 에 1바이트 data 를 쓴다.
        I2C 통신이 실패해도 프로그램을 멈추지 않고 오류 메시지만 출력한다.
        (Ctrl_ 함수들은 이 함수 대신 write_array 를 쓴다)
        """
        try:
            self._device.write_byte_data(self._addr, reg, data)
        except:
            print("write_u8 I2C error")

    def write_reg(self, reg):
        """레지스터 번호 reg 만 1바이트로 보낸다 (값 없이 '어느 레지스터' 만 지정).
        읽기 전에 위치를 지정하는 용도로 쓰는 저수준 함수다.
        실패하면 오류 메시지만 출력한다 (메시지 이름이 write_u8 로 되어 있음).
        """
        try:
            self._device.write_byte(self._addr, reg)
        except:
            print("write_u8 I2C error")

    def write_array(self, reg, data):
        """레지스터 reg 에 여러 바이트 리스트 data 를 한 번에 쓴다.
        모든 Ctrl_ 함수(모터 · 서보 · LED · 부저 등)가 결국 이 함수로 보드에 명령을 보낸다.
        실패하면 오류 메시지만 출력하고 계속 진행한다 (그래서 모터가 안 멈출 수도 있음에 주의).
        """
        try:
            # self._device.write_block_data(self._addr, reg, data)
            self._device.write_i2c_block_data(self._addr, reg, data)
        except:
            print("write_array I2C error")

    # ---------- 데이터 읽기 ----------
    def read_data_byte(self):
        """보드에서 1바이트를 읽으려는 함수.
        주의: 원본 코드가 read 가 아니라 write_byte 를 호출하고 있어 실제로는 값을 읽지 못한다.
        5차시 코드에서는 쓰지 않는다. 값을 읽을 때는 read_data_array 를 쓴다.
        """
        try:
            buf = self._device.write_byte(self._addr)
            return buf
        except:
            print("read_u8 I2C error")

    def read_data_array(self, reg, len):
        """레지스터 reg 부터 len 바이트를 읽어 리스트로 돌려준다.
        예: 0x0a 라인 센서(1바이트), 0x0c 적외선 리모컨(1바이트), 0x1a/0x1b 초음파 거리.
        실패하면 오류 메시지를 출력하고 None 을 돌려준다.
        """
        try:
            buf = self._device.read_i2c_block_data(self._addr, reg, len)
            return buf
        except:
            print("read_u8 I2C error")

    # ---------- 모터 제어 (방향 + 속도 따로) ----------
    def Ctrl_Car(self, motor_id, motor_dir, motor_speed):
        """모터 하나를 방향과 속도를 따로 주어 돌린다 (레지스터 0x01).
        motor_id: 0 왼앞(L1), 1 왼뒤(L2), 2 오른앞(R1), 3 오른뒤(R2) / motor_dir: 0 전진, 1 후진.
        motor_speed 는 0~255 로 잘라서 보낸다. 5차시 코드는 이 함수 대신 Ctrl_Muto 를 쓴다.
        """
        try:
            if (motor_dir != 1) and (motor_dir != 0):  # 방향 값이 잘못되면 전진(0)으로
                motor_dir = 0
            if motor_speed > 255:
                motor_speed = 255
            elif motor_speed < 0:
                motor_speed = 0

            reg = 0x01
            data = [motor_id, motor_dir, motor_speed]
            self.write_array(reg, data)
        except:
            print("Ctrl_Car I2C error")

    # ---------- 모터 제어 (부호로 전진/후진, -255~255) ----------
    def Ctrl_Muto(self, motor_id, motor_speed):
        """모터 하나를 -255~255 속도로 돌린다. 양수 = 전진, 음수 = 후진 (레지스터 0x01).
        내부에서 부호를 방향(0/1)으로, 절댓값을 속도로 바꿔 Ctrl_Car 와 같은 형식으로 보낸다.
        5차시 day5_drive.set_wheels 가 바퀴 4개에 대해 이 함수를 부른다.
        """
        try:

            if motor_speed > 255:
                motor_speed = 255
            if motor_speed < -255:
                motor_speed = -255
            if motor_speed < 0 and motor_speed >= -255:  # 속도가 음수면 후진
                motor_dir = 1
            else:
                motor_dir = 0
            reg = 0x01
            data = [motor_id, motor_dir, abs(motor_speed)]
            self.write_array(reg, data)
        except:
            print("Ctrl_Car I2C error")

    # ---------- 서보(카메라 각도) 제어 ----------
    def Ctrl_Servo(self, id, angle):
        """서보 id 를 angle 도로 돌린다 (레지스터 0x02). id 1 = 카메라 좌우, id 2 = 카메라 상하.
        원래 의도는 0~180도, 2번(상하)은 최대 110도로 제한하는 것이다.
        주의: 제한을 data 를 만든 "뒤에" 해서 실제로는 적용되지 않는다 → 범위 밖 값을 넣지 말 것 (트랙바가 범위를 지켜 줌).
        """
        try:
            reg = 0x02
            data = [id, angle]
            if angle < 0:
                angle = 0
            elif angle > 180:
                angle = 180
            if id == 2 and angle > 110:
                angle = 110
            self.write_array(reg, data)
        except:
            print("Ctrl_Servo I2C error")

    # ---------- LED 바 전체 ----------
    def Ctrl_WQ2812_ALL(self, state, color):
        """LED 바(14개) 전체를 한 색으로 켜거나 끈다 (레지스터 0x03).
        state: 1 켜기, 0 끄기 / color: 0 빨강, 1 초록, 2 파랑, 3 노랑, 4 보라, 5 청록, 6 흰색.
        5차시 day5_drive.set_led 가 상태(GO/STOP/PARK/PAUSE)에 맞춰 부른다. (state 제한도 data 뒤라 실제 적용 안 됨)
        """
        try:
            reg = 0x03
            data = [state, color]
            if state < 0:
                state = 0
            elif state > 1:
                state = 1
            self.write_array(reg, data)
        except:
            print("Ctrl_WQ2812 I2C error")

    # ---------- LED 하나 ----------
    def Ctrl_WQ2812_Alone(self, number, state, color):
        """LED 바에서 number 번 LED 하나만 켜거나 끈다 (레지스터 0x04).
        state: 1 켜기, 0 끄기 / color: Ctrl_WQ2812_ALL 과 같은 색 번호 (0~6).
        LightShow 의 흐르는 불빛 · 반짝임 효과가 이 함수를 반복해서 부른다.
        """
        try:
            reg = 0x04
            data = [number, state, color]
            if state < 0:
                state = 0
            elif state > 1:
                state = 1
            self.write_array(reg, data)
        except:
            print("Ctrl_WQ2812_Alone I2C error")

    # ---------- LED 밝기 전체 (RGB) ----------
    def Ctrl_WQ2812_brightness_ALL(self, R, G, B):
        """LED 바 전체를 R, G, B 밝기(각 0~255)로 직접 정해 켠다 (레지스터 0x08).
        색 번호(0~6) 대신 원하는 색을 섞을 수 있고, 숨쉬기 효과처럼 밝기를 서서히 바꿀 때 쓴다.
        주의: 255 제한이 data 를 만든 뒤라 실제로는 적용되지 않는다 → 0~255 안의 값만 넣을 것.
        """
        try:
            reg = 0x08
            data = [R, G, B]
            if R > 255:
                R = 255
            if G > 255:
                G = 255
            if B > 255:
                B = 255
            self.write_array(reg, data)
        except:
            print("Ctrl_WQ2812 I2C error")

    # ---------- LED 하나 밝기 (RGB) ----------
    def Ctrl_WQ2812_brightness_Alone(self, number, R, G, B):
        """LED 바에서 number 번 LED 하나를 R, G, B 밝기(각 0~255)로 켠다 (레지스터 0x09).
        LightShow.gradient_light(그라데이션 효과)가 LED 를 하나씩 바꿀 때 쓴다.
        주의: 255 제한이 data 를 만든 뒤라 실제로는 적용되지 않는다.
        """
        try:
            reg = 0x09
            data = [number, R, G, B]
            if R > 255:
                R = 255
            if G > 255:
                G = 255
            if B > 255:
                B = 255
            self.write_array(reg, data)
        except:
            print("Ctrl_WQ2812_Alone I2C error")

    # ---------- 적외선 리모컨 수신 ON/OFF ----------
    def Ctrl_IR_Switch(self, state):
        """적외선 리모컨 수신 기능을 켜거나(1) 끈다(0) (레지스터 0x05).
        켜 둔 뒤 read_data_array(0x0c, 1) 로 리모컨에서 누른 버튼 값을 읽는다.
        5차시 코드에서는 쓰지 않는다.
        """
        try:
            reg = 0x05
            data = [state]
            if state < 0:
                state = 0
            elif state > 1:
                state = 1
            self.write_array(reg, data)
        except:
            print("Ctrl_IR_Switch I2C error")

    # ---------- 부저 ON/OFF ----------
    def Ctrl_BEEP_Switch(self, state):
        """부저를 켜거나(1) 끈다(0) (레지스터 0x06).
        켜면 끌 때까지 계속 울리므로, "삐익" 은 켜기 → 잠깐 기다림 → 끄기 로 만든다.
        5차시 05 · 04 의 beep() 과 06 의 beep_worker, 종료 시 shutdown 이 부른다.
        """
        try:
            reg = 0x06
            data = [state]
            if state < 0:
                state = 0
            elif state > 1:
                state = 1
            self.write_array(reg, data)
        except:
            print("Ctrl_BEEP_Switch I2C error")

    # ---------- 초음파 거리 측정 ON/OFF ----------
    def Ctrl_Ulatist_Switch(self, state):
        """초음파 거리 측정을 켜거나(1) 끈다(0) (레지스터 0x07).
        켜 둔 뒤 0x1b(상위) · 0x1a(하위) 바이트를 읽어 (상위 << 8 | 하위) 로 거리(mm)를 구한다.
        5차시 코드에서는 쓰지 않는다 (장애물은 YOLO 의 car 로 판단).
        """
        try:
            reg = 0x07
            data = [state]
            if state < 0:
                state = 0
            elif state > 1:
                state = 1
            self.write_array(reg, data)
        except:
            print("Ctrl_getDis_Switch I2C error")


# ---------- LED 바 특수 효과 ----------
class LightShow:

    def __init__(self):
        """LED 특수 효과용 객체를 만든다. LED 개수는 14개.
        내부에서 Raspbot() 을 하나 더 만들어 LED 를 제어한다.
        running 이 False 가 되면(stop 호출) 실행 중인 효과가 끝난다. 5차시 코드에서는 쓰지 않는다.
        """
        self.num_lights = 14
        self.last_val = 0
        self.MAX_TIME = 999999
        self.bot = Raspbot()
        self.running = True

    def execute_effect(self, effect_name, effect_duration, speed, current_color):
        """효과 이름으로 해당 효과 함수를 골라 effect_duration 초 동안 실행한다.
        effect_name: 'river' 흐르는 불빛, 'breathing' 숨쉬기, 'gradient' 그라데이션,
        'random_running' 무작위 색, 'starlight' 반짝임. Ctrl+C 를 누르면 LED 를 끄고 멈춘다.
        """
        try:
            if effect_name == "river":
                self.run_river_light(effect_duration, speed)
            elif effect_name == "breathing":
                self.breathing_light(effect_duration, speed, current_color)
            elif effect_name == "gradient":
                self.gradient_light(effect_duration, speed)
            elif effect_name == "random_running":
                self.random_running_light(effect_duration, speed)
            elif effect_name == "starlight":
                self.starlight_shimmer(effect_duration, speed)
            else:
                print("Unknown effect name.")
        except KeyboardInterrupt:
            self.turn_off_all_lights()
            self.running = False

    def turn_off_all_lights(self):
        """LED 바 전체를 끈다.
        모든 효과 함수가 끝날 때, 그리고 Ctrl+C 로 멈출 때 부른다.
        사용: Ctrl_WQ2812_ALL(0, 0)
        """
        self.bot.Ctrl_WQ2812_ALL(0, 0)

    def run_river_light(self, effect_duration, speed):
        """흐르는 불빛: LED 3개를 한 칸씩 옆으로 옮기며 켜서 물이 흐르는 것처럼 보이게 한다.
        한 바퀴를 돌 때마다 색을 0~6 순서로 바꾼다. speed 는 한 칸 옮길 때 쉬는 시간(초).
        effect_duration 초가 지나거나 running 이 False 가 되면 끝나고 LED 를 끈다.
        """
        # speed = 0.01
        colors = [0, 1, 2, 3, 4, 5, 6]
        color_index = 0
        end_time = time.time()
        while self.running and time.time() - end_time < effect_duration:
            for i in range(self.num_lights - 2):
                self.bot.Ctrl_WQ2812_Alone(i, 1, colors[color_index])
                self.bot.Ctrl_WQ2812_Alone(i + 1, 1, colors[color_index])
                self.bot.Ctrl_WQ2812_Alone(i + 2, 1, colors[color_index])
                time.sleep(speed)
                self.bot.Ctrl_WQ2812_ALL(0, 0)
                time.sleep(speed)
            color_index = (color_index + 1) % len(colors)
        self.turn_off_all_lights()

    def breathing_light(self, effect_duration, speed, current_color):
        """숨쉬기: 한 가지 색의 밝기를 0 → 255 → 0 으로 서서히 바꾼다.
        current_color(0~6)를 R, G, B 조합으로 바꾸고, 밝기를 2씩 올렸다 내린다.
        effect_duration 초가 지나거나 running 이 False 가 되면 끝나고 LED 를 끈다.
        """
        breath_direction = 0
        breath_count = 0
        end_time = time.time()

        while self.running and time.time() - end_time < effect_duration:

            if current_color == 0:  # 빨강
                r, g, b = breath_count, 0, 0
            elif current_color == 1:  # 초록
                r, g, b = 0, breath_count, 0
            elif current_color == 2:  # 파랑
                r, g, b = 0, 0, breath_count
            elif current_color == 3:  # 노랑
                r, g, b = breath_count, breath_count, 0
            elif current_color == 4:  # 보라
                r, g, b = breath_count, 0, breath_count
            elif current_color == 5:  # 청록
                r, g, b = 0, breath_count, breath_count
            elif current_color == 6:  # 흰색
                r, g, b = breath_count, breath_count, breath_count
            else:
                r, g, b = 0, 0, 0  # 잘못된 색 번호면 꺼짐(검정)

            self.bot.Ctrl_WQ2812_brightness_ALL(r, g, b)
            time.sleep(speed)

            if breath_direction == 0:
                breath_count += 2
                if breath_count >= 255:
                    breath_count = 255
                    breath_direction = 1
            else:
                breath_count -= 2
                if breath_count < 0:
                    breath_direction = 0
                    breath_count = 0
        self.turn_off_all_lights()

    def random_running_light(self, effect_duration, speed):
        """무작위 색: LED 14개를 각각 0~6 중 무작위 색으로 켜는 것을 speed 초마다 반복한다.
        effect_duration 초가 지나거나 running 이 False 가 되면 끝난다.
        끝나면 turn_off_all_lights 로 LED 를 끈다.
        """
        # on_time = 0.01
        # off_time = 0.01
        end_time = time.time()
        while self.running and time.time() - end_time < effect_duration:
            for i in range(self.num_lights):
                color = random.randint(0, 6)
                self.bot.Ctrl_WQ2812_Alone(i, 1, color)
            time.sleep(speed)
        self.turn_off_all_lights()

    def starlight_shimmer(self, effect_duration, speed):
        """반짝임: 색 하나마다 1초 동안, 무작위로 고른 LED 1~7개만 켰다 껐다 반복한다.
        색은 0~6 순서로 바뀌고, speed 는 한 번 반짝일 때 쉬는 시간(초)이다.
        effect_duration 초가 지나거나 running 이 False 가 되면 끝나고 LED 를 끈다.
        """
        min_lights_on = 1
        max_lights_on = 7
        colors = [0, 1, 2, 3, 4, 5, 6]
        end_time = time.time()
        while self.running and time.time() - end_time < effect_duration:
            for color in colors:
                start_time = time.time()
                while time.time() - start_time < 1:
                    for i in range(self.num_lights):
                        self.bot.Ctrl_WQ2812_Alone(i, 0, 0)
                    lights_on = random.sample(
                        range(self.num_lights),
                        k=random.randint(min_lights_on, max_lights_on),
                    )
                    for i in lights_on:
                        self.bot.Ctrl_WQ2812_Alone(i, 1, color)
                    time.sleep(speed)
                for i in range(self.num_lights):
                    self.bot.Ctrl_WQ2812_Alone(i, 0, 0)
        self.turn_off_all_lights()

    def gradient_light(self, effect_duration, speed):
        """그라데이션: 무작위 RGB 색을 하나 만들어 LED 를 한쪽 끝부터 하나씩 그 색으로 채운다.
        다 채우면 새 색으로 반대 방향부터 다시 채우기를 반복한다 (grad_color 0→1→2→3→0 단계).
        색은 rgb_remix · rgb_remix_u8 로 너무 비슷하거나 흐린 색이 나오지 않게 섞는다.
        """
        grad_color = 0
        grad_index = 0
        end_time = time.time()

        while self.running and time.time() - end_time < effect_duration:
            if grad_color % 2 == 0:
                gt_red = random.randint(0, 255)
                gt_green = random.randint(0, 255)
                gt_blue = random.randint(0, 255)

                gt_green = self.rgb_remix(gt_green)
                gt_red, gt_green, gt_blue = self.rgb_remix_u8(gt_red, gt_green, gt_blue)
                grad_color += 1

            if grad_color == 1:
                if grad_index < 14:
                    number = (grad_index % 14) + 1  # 1번부터 시작하도록 +1
                    self.bot.Ctrl_WQ2812_brightness_Alone(
                        number, gt_red, gt_green, gt_blue
                    )
                    grad_index += 1
                if grad_index >= 14:
                    grad_color = 2
                    grad_index = 0

            elif grad_color == 3:
                if grad_index < 14:
                    number = (14 - grad_index) % 14  # 반대 방향으로 채우기
                    self.bot.Ctrl_WQ2812_brightness_Alone(
                        number, gt_red, gt_green, gt_blue
                    )
                    grad_index += 1
                if grad_index >= 14:
                    grad_color = 0
                    grad_index = 0

            time.sleep(speed)

        self.turn_off_all_lights()

    def rgb_remix(self, val):
        """새 색 값이 직전 값과 너무 비슷하면 섞어서 다른 값으로 바꾼다.
        결과를 last_val 에 기억해 두고 다음 호출 때 비교한다 (0~254).
        gradient_light 가 초록 값을 만들 때 쓴다.
        """
        if abs(val - self.last_val) < val % 30:
            val = (val + self.last_val) % 255
        self.last_val = val % 255
        return self.last_val

    def rgb_remix_u8(self, r, g, b):
        """R, G, B 가 모두 50 보다 크면(흰색에 가까운 흐린 색) 하나를 무작위로 0 으로 만든다.
        그래서 그라데이션 색이 더 진하고 선명해진다.
        gradient_light 가 새 색을 만들 때 쓴다.
        """
        if r > 50 and g > 50 and b > 50:
            index = random.randint(0, 2)
            if index == 0:
                r = 0
            elif index == 1:
                g = 0
            elif index == 2:
                b = 0
        return r, g, b

    def calculate_breath_color(self, color_code, breath_count):
        """색 번호와 밝기로 숨쉬기 색을 계산하려던 함수.
        주의: 색마다 돌려주는 값의 개수가 3개 또는 4개로 섞여 있어 그대로 쓰면 오류가 날 수 있다.
        이 파일 안에서도 쓰이지 않는다 (breathing_light 는 직접 계산함).
        """
        max_brightness = 255
        if color_code == 0:  # 빨강
            return max_brightness, breath_count, 0
        elif color_code == 1:  # 초록
            return max_brightness, 0, breath_count
        elif color_code == 2:  # 파랑
            return max_brightness, 0, 0, breath_count
        elif color_code == 3:  # 노랑
            return max_brightness, breath_count, breath_count, 0
        elif color_code == 4:  # 보라
            return max_brightness, breath_count, 0, breath_count
        elif color_code == 5:  # 청록
            return max_brightness, 0, breath_count, breath_count
        elif color_code == 6:  # 흰색
            return max_brightness, breath_count, breath_count, breath_count
        else:
            return 0, 0, 0  # 잘못된 색 번호면 꺼짐(검정)

    def stop(self):
        """실행 중인 LED 효과를 멈추라고 알린다 (running = False).
        각 효과 함수의 while 루프가 다음 확인 때 빠져나오고 LED 를 끈다.
        다른 쓰레드에서 효과를 멈출 때 쓴다.
        """
        self.running = False


# ======================================================================
# 테스트 예제 (필요한 부분의 # 을 지우고 실행)
# ======================================================================
# car = Raspbot()

# 라인(바닥) 센서 읽기: 1바이트, 아래 4비트가 센서 4개
# track =car.read_data_array(0x0a,1)
# track = int(track[0])
# x1 = (track>>3)&0x01
# x2 = (track>>2)&0x01
# x3 = (track>>1)&0x01
# x4 = (track)&0x01
# print(track,x1,x2,x3,x4)


# 초음파 거리 읽기: 상위(0x1b) · 하위(0x1a) 2바이트 → mm
# car.Ctrl_Ulatist_Switch(1)  # 켜기
# time.sleep(1)
# diss_H =car.read_data_array(0x1b,1)[0]
# diss_L =car.read_data_array(0x1a,1)[0]
# dis = diss_H<< 8 | diss_L
# print(dis+"mm")
# car.Ctrl_Ulatist_Switch(0)  # 끄기

# 적외선 리모컨 값 읽기
# car.Ctrl_IR_Switch(1)
# time.sleep(3)
# data =car.read_data_array(0x0c,1)
# print(data)
# car.Ctrl_IR_Switch(0)


# 부저 테스트
# car.Ctrl_BEEP_Switch(1)
# time.sleep(1)
# car.Ctrl_BEEP_Switch(0)
# time.sleep(1)


# 모터 테스트
# car.Ctrl_Car(0,0,150) # L1(왼앞) 전진 속도 150
# car.Ctrl_Car(1,0,150) # L2(왼뒤) 전진 속도 150
# car.Ctrl_Car(2,0,150) # R1(오른앞) 전진 속도 150
# car.Ctrl_Car(3,0,150) # R2(오른뒤) 전진 속도 150
# time.sleep(1)
# car.Ctrl_Car(0,1,50) # L1 후진 속도 50
# time.sleep(1)
# car.Ctrl_Car(0,0,0) # L1 정지
# car.Ctrl_Car(1,0,0) # L2 정지
# car.Ctrl_Car(2,0,0) # R1 정지
# car.Ctrl_Car(3,0,0) # R2 정지


# 서보 테스트
# car.Ctrl_Servo(1,0) # 1번(좌우) 0도
# car.Ctrl_Servo(2,180) # 2번(상하) 180도
# time.sleep(1)
# car.Ctrl_Servo(1,180) # 1번 180도
# car.Ctrl_Servo(2,0) # 2번 0도
# time.sleep(1)

# LED 바 전체 테스트
# car.Ctrl_WQ2812_ALL(1,0) # 빨강
# time.sleep(1)
# car.Ctrl_WQ2812_ALL(1,1) # 초록
# time.sleep(1)
# car.Ctrl_WQ2812_ALL(1,2) # 파랑
# time.sleep(1)
# car.Ctrl_WQ2812_ALL(1,3) # 노랑
# time.sleep(1)
# car.Ctrl_WQ2812_ALL(0,0) # 끄기

# LED 하나 테스트
# car.Ctrl_WQ2812_Alone(1,1,0) # 1번 빨강
# time.sleep(1)
# car.Ctrl_WQ2812_Alone(2,1,3) # 2번 노랑
# time.sleep(1)
# car.Ctrl_WQ2812_Alone(1,0,3) # 1번 끄기
# time.sleep(1)
# car.Ctrl_WQ2812_Alone(10,1,2) # 10번 파랑
# time.sleep(1)
# car.Ctrl_WQ2812_ALL(0,0) # 끄기

# LED 밝기 테스트 (전체, 빨강을 0 → 255 로 서서히)
# for i in range(255):
#     car.Ctrl_WQ2812_brightness_ALL(i,0,0)
#     time.sleep(0.01)
