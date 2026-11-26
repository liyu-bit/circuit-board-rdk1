"""
步骤一辅助工具：摄像头视频源检测与物理视角对齐辅助 (Camera Setup & Visual Alignment Tool) - 优化版

【核心改进】：
1. 默认优先尝试索引 1 (手机/外接摄像头)，避免默认被电脑内置前置摄像头抢占！
2. 支持命令行直接指定设备索引，例如: python step1_camera_setup.py 1
3. 运行中按【空格键】或【TAB键】立即循环轮换下一个摄像头设备，按 '0','1','2' 直接指定。
4. 界面顶部醒目显示当前摄像头序号与可用设备列表。
"""

import sys
import time
import cv2
import numpy as np

def scan_cameras(max_tested=4):
    """扫描系统当前可用的摄像头序号"""
    available = []
    print("[INFO] 正在扫描系统可用摄像头设备...")
    for index in range(max_tested):
        # 尝试使用 CAP_MSMF 或 CAP_DSHOW
        cap = cv2.VideoCapture(index)
        if cap.isOpened():
            ret, _ = cap.read()
            if ret:
                available.append(index)
            cap.release()
    return available

def open_camera(source):
    """鲁棒地打开摄像头设备"""
    # 先尝试直接索引打开
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        # 再尝试 DirectShow 后端打开
        if isinstance(source, int):
            cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
    if cap.isOpened():
        # 设置常见高清分辨率
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    return cap

def main():
    print("=" * 65)
    print("  【步骤一】物理环境搭建与摄像头对齐辅助工具 (v1.1 自动多镜头切换版)")
    print("=" * 65)

    # 1. 检查是否有命令行参数指定设备索引
    if len(sys.argv) > 1:
        arg = sys.argv[1].strip()
        if arg.isdigit():
            current_src = int(arg)
        else:
            current_src = arg
        available_indices = [current_src]
        print(f"[INFO] 命令行指定启动摄像头: {current_src}")
    else:
        # 扫描可用设备
        available_indices = scan_cameras()
        if not available_indices:
            print("[提示] 自动扫描未检测到即插即用摄像头，默认尝试打开设备 1 (手机设备)...")
            available_indices = [1, 0]
            current_src = 1
        else:
            print(f"[SUCCESS] 检测到系统可用摄像头设备列表: {available_indices}")
            # 笔记本电脑中：0 通常是自带前置人脸摄像头，1 通常是手机(Iriun/DroidCam)或外接摄像头
            # 因此如果有 1，默认优先选择 1！
            if 1 in available_indices:
                current_src = 1
                print(">>> 发现设备 1 (外接/手机虚拟摄像头)，已自动为您设为默认启动设备！<<<")
            else:
                current_src = available_indices[0]

    cap = open_camera(current_src)
    if not cap or not cap.isOpened():
        print(f"[警告] 打开摄像头 {current_src} 失败，正在尝试备用摄像头 0...")
        current_src = 0
        cap = open_camera(current_src)

    if not cap or not cap.isOpened():
        print(f"[ERROR] 无法打开任何摄像头设备！")
        print("请检查：")
        print(" 1. 手机端 Iriun Webcam App 是否处于开启状态并连接至电脑；")
        print(" 2. 是否有其他程序（如系统自带相机/微信）独占了摄像头。")
        input("按回车键退出...")
        sys.exit(1)

    print(f"\n[INFO] 当前摄像头 {current_src} 画面已打开！")
    print("=" * 65)
    print("【快捷键操作指南】")
    print("  • 【空格键 / Space】：一键切换下一个摄像头 (在电脑自带与手机之间快速切换)")
    print("  • 【按键 '0' / '1' / '2'】：直接跳转指定摄像头设备号")
    print("  • 【按键 'q' 或 ESC】：退出程序，完成步骤一对准")
    print("=" * 65)

    window_name = "Step 1: Camera Alignment [Press SPACE to Switch Cam, Q to Exit]"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 960, 540)

    prev_time = time.time()
    fps = 30.0
    prev_gray = None

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            time.sleep(0.01)
            continue

        h, w = frame.shape[:2]
        current_time = time.time()
        dt = current_time - prev_time
        prev_time = current_time
        if dt > 0:
            fps = 0.9 * fps + 0.1 * (1.0 / dt)

        # 1. 支架稳定性检测（帧差法）
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray_blurred = cv2.GaussianBlur(gray, (21, 21), 0)
        motion_score = 0.0
        if prev_gray is not None:
            diff = cv2.absdiff(prev_gray, gray_blurred)
            motion_score = np.mean(diff)
        prev_gray = gray_blurred

        if motion_score < 0.6:
            stab_text = "STABLE (Rock Solid)"
            stab_color = (0, 255, 0)
        elif motion_score < 1.8:
            stab_text = "ACCEPTABLE (Slight Jitter)"
            stab_color = (0, 255, 255)
        else:
            stab_text = "SHAKING! (Stand is moving)"
            stab_color = (0, 0, 255)

        # 2. 光照与反光检测
        hist_val = np.mean(gray)
        over_exposed_ratio = np.sum(gray > 250) / (h * w)
        if over_exposed_ratio > 0.05:
            light_text = "WARNING: Glare/Overexposed!"
            light_color = (0, 0, 255)
        elif hist_val < 50:
            light_text = "WARNING: Too Dark!"
            light_color = (0, 0, 255)
        else:
            light_text = "LIGHT: Optimal"
            light_color = (0, 255, 0)

        # 3. 绘制中央 A4 纸推荐对齐参考框
        box_w = int(w * 0.65)
        box_h = int(box_w / 1.414)
        x1 = (w - box_w) // 2
        y1 = (h - box_h) // 2
        x2 = x1 + box_w
        y2 = y1 + box_h

        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
        cv2.putText(frame, "Target A4 Area (Align A4 paper inside this box)", 
                    (x1 + 10, y1 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

        # 4. 绘制 HUD 状态面板
        cv2.rectangle(frame, (10, 10), (520, 150), (20, 20, 20), -1)
        cv2.rectangle(frame, (10, 10), (520, 150), (120, 120, 120), 1)

        cv2.putText(frame, f"CURRENT CAMERA: Index [{current_src}]", 
                    (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.putText(frame, f"Resolution: {w}x{h} | FPS: {fps:.1f}", 
                    (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        cv2.putText(frame, f"Stand: {stab_text}", 
                    (20, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.55, stab_color, 2)
        cv2.putText(frame, f"Lighting: {light_text}", 
                    (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.55, light_color, 2)
        cv2.putText(frame, "Press [SPACE] to Switch Camera | [Q] to Finish", 
                    (20, 142), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)

        cv2.imshow(window_name, frame)
        key = cv2.waitKey(1) & 0xFF

        # 退出按键
        if key in [ord('q'), ord('Q'), 27]:
            print(f"\n[INFO] 已在摄像头 {current_src} 下完成物理对齐，退出！")
            break

        # 空格键或TAB键：循环切换摄像头
        elif key in [32, 9]:
            if isinstance(current_src, int):
                next_src = 0 if current_src >= 1 else 1
            else:
                next_src = 0
            print(f"\n[INFO] 按下空格键，正在切换到摄像头: {next_src}...")
            cap.release()
            current_src = next_src
            cap = open_camera(current_src)

        # 数字键直接切换
        elif ord('0') <= key <= ord('4'):
            target_idx = key - ord('0')
            if target_idx != current_src:
                print(f"\n[INFO] 正在切换到摄像头: {target_idx}...")
                cap.release()
                current_src = target_idx
                cap = open_camera(current_src)

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
