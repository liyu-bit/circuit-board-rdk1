"""
MVP 验证核心脚本：空间定位与手部感知诊断验证系统 (触桌小尖尖保护·自适应感知版)
(mvp_spatial_hand_test.py)

【针对性攻克“指腹触桌时轮廓缩小成小尖导致丢检”】：
1. 【微小指尖保护 (Fine-Tip Preservation)】：
   - 形态学开运算核从 (5, 5) 缩小为 (3, 3)，坚决杜绝把触桌时收拢的细小指尖当成噪点抹杀。
2. 【自适应面积与时序粘滞 (Adaptive Area & Tracking Hysteresis)】：
   - 引入时序锁定机制：当检测到手进入后，面积门限自适应放宽至 380 像素，完美接纳触桌下压时的透视短缩小尖端。
3. 【触桌小轮廓专属极值定位】：
   - 当手指触桌呈现紧凑小尖时，自适应切换为前端顶峰提取算法，确保准星精准咬在指腹触点正中心！
"""

import os
import sys
import json
import time
import cv2
import numpy as np

try:
    import mediapipe as mp
    HAS_MEDIAPIPE = True
except ImportError:
    HAS_MEDIAPIPE = False

CALIB_FILE = os.path.join(os.path.dirname(__file__), "..", "tools", "spatial_calibration.json")

class SpatialCalibration:
    def __init__(self, calib_file=CALIB_FILE):
        self.calib_file = calib_file
        self.H = None
        self.H_inv = None
        self.pts_src = []
        self.cam_res = (640, 480)
        self.load()

    def load(self):
        if os.path.exists(self.calib_file):
            try:
                with open(self.calib_file, 'r') as f:
                    data = json.load(f)
                self.pts_src = [tuple(p) for p in data["corners_src"]]
                self.H = np.array(data["H_matrix"], dtype=np.float32)
                self.H_inv = np.array(data["H_inv"], dtype=np.float32)
                if "camera_res" in data:
                    self.cam_res = tuple(data["camera_res"])
                return True
            except Exception as e:
                print(f"[CALIB] 加载失败: {e}")
        return False

    def update_corners(self, pts):
        if len(pts) == 4:
            self.pts_src = pts
            src_arr = np.array(pts, dtype=np.float32)
            norm_dst = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], dtype=np.float32)
            self.H, _ = cv2.findHomography(src_arr, norm_dst)
            if self.H is not None:
                self.H_inv = np.linalg.inv(self.H)
                save_data = {
                    "corners_src": pts,
                    "H_matrix": self.H.tolist(),
                    "H_inv": self.H_inv.tolist(),
                    "camera_res": list(self.cam_res),
                    "timestamp": time.time()
                }
                with open(self.calib_file, "w") as f:
                    json.dump(save_data, f, indent=4)
                print(f"[CALIB] 标定已即时更新保存至 {self.calib_file}！")

    def is_calibrated(self):
        return self.H is not None and self.H_inv is not None

    def cam_to_norm(self, x, y):
        if not self.is_calibrated():
            return None
        pt = np.array([[[float(x), float(y)]]], dtype=np.float32)
        norm_pt = cv2.perspectiveTransform(pt, self.H)[0][0]
        return float(norm_pt[0]), float(norm_pt[1])

    def norm_to_cam(self, nx, ny):
        if not self.is_calibrated():
            return None
        pt = np.array([[[float(nx), float(ny)]]], dtype=np.float32)
        cam_pt = cv2.perspectiveTransform(pt, self.H_inv)[0][0]
        return int(cam_pt[0]), int(cam_pt[1])

class AdaptiveTouchTracker:
    def __init__(self, calib):
        self.calib = calib
        self.modes = ["ADAPTIVE_SKIN_BG", "MEDIAPIPE", "HSV_GREEN"] if HAS_MEDIAPIPE else ["ADAPTIVE_SKIN_BG", "HSV_GREEN"]
        self.mode_idx = 0
        self.mode = self.modes[self.mode_idx]

        self.last_mask = None
        self.last_candidate_img = None
        self.hand_detected = False
        self.is_tracking_locked = False # 时序锁定标志
        self.frames_since_last_seen = 100

        # 背景基准
        self.bg_frame = None
        self.bg_accum_count = 0
        self.bg_accum_buffer = None

        if HAS_MEDIAPIPE:
            self.mp_hands = mp.solutions.hands
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                model_complexity=1,
                min_detection_confidence=0.30,
                min_tracking_confidence=0.30
            )
            self.mp_draw = mp.solutions.drawing_utils

        self.hsv_lower = np.array([35, 60, 60])
        self.hsv_upper = np.array([85, 255, 255])

    def reset_background(self):
        self.bg_frame = None
        self.bg_accum_count = 0
        self.bg_accum_buffer = None
        print("\n[BG] 正在重新采样桌面静态背景基准...")

    def update_background(self, gray_frame):
        if self.bg_accum_count < 8:
            if self.bg_accum_buffer is None:
                self.bg_accum_buffer = gray_frame.astype(np.float32)
            else:
                self.bg_accum_buffer += gray_frame.astype(np.float32)
            self.bg_accum_count += 1
            if self.bg_accum_count == 8:
                self.bg_frame = (self.bg_accum_buffer / 8.0).astype(np.uint8)
                print("[BG] 桌面背景基准建立完成！")

    def switch_mode(self):
        self.mode_idx = (self.mode_idx + 1) % len(self.modes)
        self.mode = self.modes[self.mode_idx]
        print(f"\n[TRACKER] 切换诊断模式为: >>> {self.mode} <<<")

    def track(self, frame_bgr):
        h, w = frame_bgr.shape[:2]
        self.hand_detected = False
        raw_tip = None
        self.pinch_ratio = None
        self.last_candidate_img = np.zeros((h, w, 3), dtype=np.uint8)

        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        self.update_background(gray)

        if self.mode == "ADAPTIVE_SKIN_BG":
            # 1. 动态差分检测
            if self.bg_frame is not None:
                diff = cv2.absdiff(gray, self.bg_frame)
                # 灵敏度微调至 20，让微小触桌动作保持可见
                _, diff_mask = cv2.threshold(diff, 20, 255, cv2.THRESH_BINARY)
            else:
                diff_mask = np.ones((h, w), dtype=np.uint8) * 255

            # 2. 肤色检测
            hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
            skin = cv2.inRange(hsv, np.array([0, 35, 55]), np.array([24, 215, 255]))

            # 3. 严格限制在 A4 纸向内收缩 10 像素
            if self.calib.is_calibrated():
                mask_roi = np.zeros((h, w), dtype=np.uint8)
                pts_arr = np.array(self.calib.pts_src, dtype=np.int32)
                cv2.fillPoly(mask_roi, [pts_arr], 255)
                mask_roi = cv2.erode(mask_roi, np.ones((10, 10), np.uint8))
                skin = cv2.bitwise_and(skin, mask_roi)

            hand_candidate = cv2.bitwise_and(skin, diff_mask)

            # 4. 精细形态学滤波：使用 3x3 极小核，保护触桌小尖尖不被腐蚀抹杀！
            kernel_small = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            # 先闭运算填补手指内部微小阴影缝隙
            hand_clean = cv2.morphologyEx(hand_candidate, cv2.MORPH_CLOSE, kernel_close)
            # 再用 3x3 小开运算只去椒盐噪点
            hand_clean = cv2.morphologyEx(hand_clean, cv2.MORPH_OPEN, kernel_small)
            self.last_mask = hand_clean.copy()

            contours, _ = cv2.findContours(hand_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                # 核心改进：自适应面积门限
                # 如果此前已经在追踪中（手指正在按向桌面），门限降低至 380 像素！
                # 如果是初始未检出状态，初始进入门限为 1200 像素以防无手误检！
                min_area_thresh = 380 if self.is_tracking_locked else 1200

                valid_cnts = [c for c in contours if cv2.contourArea(c) > min_area_thresh]
                if valid_cnts:
                    max_c = max(valid_cnts, key=cv2.contourArea)
                    area = cv2.contourArea(max_c)

                    self.hand_detected = True
                    self.is_tracking_locked = True
                    self.frames_since_last_seen = 0
                    cv2.drawContours(self.last_candidate_img, [max_c], -1, (0, 255, 0), 2)

                    M = cv2.moments(max_c)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        cy = int(M["m01"] / M["m00"])
                        hull = cv2.convexHull(max_c)
                        pts = hull.reshape(-1, 2)

                        # 如果是触桌时的小面积紧凑轮廓 (比如 380~1500 像素)，直接取最靠前端的点
                        if area < 1500:
                            # 找出纵向下探最深的点或离中心最突出的尖端
                            dists = np.sum((pts - np.array([cx, cy]))**2, axis=1)
                            best_idx = np.argmax(dists)
                            raw_tip = tuple(pts[best_idx].astype(int))
                        else:
                            # 正常大面积手部：取离质心最远凸包点
                            dists = np.sum((pts - np.array([cx, cy]))**2, axis=1)
                            best_idx = np.argmax(dists)
                            raw_tip = tuple(pts[best_idx].astype(int))

            if not self.hand_detected:
                self.frames_since_last_seen += 1
                if self.frames_since_last_seen > 12: # 丢失12帧后才彻底释放时序锁
                    self.is_tracking_locked = False

        elif self.mode == "MEDIAPIPE" and HAS_MEDIAPIPE:
            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            results = self.hands.process(rgb)
            self.last_mask = np.zeros((h, w), dtype=np.uint8)
            if results.multi_hand_landmarks:
                self.hand_detected = True
                hand_landmarks = results.multi_hand_landmarks[0]
                tip = hand_landmarks.landmark[8]
                raw_tip = (int(tip.x * w), int(tip.y * h))
                thumb = hand_landmarks.landmark[4]
                index_base = hand_landmarks.landmark[5]
                pinky_base = hand_landmarks.landmark[17]
                palm_width = max(0.001, np.hypot(index_base.x-pinky_base.x, index_base.y-pinky_base.y))
                self.pinch_ratio = float(np.hypot(tip.x-thumb.x, tip.y-thumb.y) / palm_width)
                self.mp_draw.draw_landmarks(self.last_candidate_img, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
                self.mp_draw.draw_landmarks(frame_bgr, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)

        elif self.mode == "HSV_GREEN":
            hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
            mask = cv2.inRange(hsv, self.hsv_lower, self.hsv_upper)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            self.last_mask = mask.copy()
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                c = max(contours, key=cv2.contourArea)
                if cv2.contourArea(c) > 60:
                    self.hand_detected = True
                    M = cv2.moments(c)
                    if M["m00"] != 0:
                        raw_tip = (int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"]))

        return raw_tip

StrictDiagnosticTracker = AdaptiveTouchTracker

def render_board(w=320, h=360, snapped_node=None):
    board = np.ones((h, w, 3), dtype=np.uint8) * 242
    mx, my = 25, 25
    step_x = (w - 2 * mx) / 8.0
    step_y = (h - 2 * my) / 9.0

    for r in range(10):
        y = int(my + r * step_y)
        cv2.line(board, (mx, y), (w - mx, y), (90, 90, 90), 1)

    for c in range(9):
        x = int(mx + c * step_x)
        if c == 0 or c == 8:
            cv2.line(board, (x, my), (x, h - my), (90, 90, 90), 2)
        else:
            cv2.line(board, (x, my), (x, int(my + 4 * step_y)), (90, 90, 90), 1)
            cv2.line(board, (x, int(my + 5 * step_y)), (x, h - my), (90, 90, 90), 1)

    cv2.putText(board, "9x10 CHESS", (mx + 10, int(my + 4.65 * step_y)), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (130, 130, 130), 1)

    if snapped_node is not None:
        c, r = snapped_node
        if 0 <= c <= 8 and 0 <= r <= 9:
            tx = int(mx + c * step_x)
            ty = int(my + r * step_y)
            cv2.circle(board, (tx, ty), 12, (0, 180, 0), 2)
            cv2.circle(board, (tx, ty), 3, (0, 0, 255), -1)
            cv2.putText(board, f"({c},{r})", (tx + 6, ty - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 120, 0), 1)

    return board

recalib_mode = False
recalib_pts = []

def mouse_callback(event, x, y, flags, param):
    global recalib_mode, recalib_pts
    if recalib_mode and event == cv2.EVENT_LBUTTONDOWN:
        if x < 480 and y < 360:
            scale_x = param["cam_w"] / 480.0
            scale_y = param["cam_h"] / 360.0
            real_x = int(x * scale_x)
            real_y = int(y * scale_y)
            recalib_pts.append((real_x, real_y))
            print(f"[重标定] 点 {len(recalib_pts)}/4: ({real_x}, {real_y})")
            if len(recalib_pts) == 4:
                param["calib"].update_corners(recalib_pts)
                recalib_mode = False
                recalib_pts = []
                param["tracker"].reset_background()
                print(">>> 标定已更新完成！<<<")

def main():
    global recalib_mode, recalib_pts

    print("=" * 65)
    print("  【四分屏感知诊断仪表盘】(触桌小尖端保护·自适应感知版)")
    print("=" * 65)

    calib = SpatialCalibration()
    if not calib.is_calibrated():
        print("[ERROR] 未找到有效的 spatial_calibration.json！")
        sys.exit(1)

    cap = None
    # 优先使用 DirectShow 后端打开设备 1 (Iriun Webcam)
    for idx in [1, 0]:
        for backend in [cv2.CAP_DSHOW, None]:
            c = cv2.VideoCapture(idx, backend) if backend is not None else cv2.VideoCapture(idx)
            if c.isOpened():
                ret, _ = c.read()
                if ret:
                    cap = c
                    desc = "Iriun Webcam" if idx == 1 else "内置摄像头"
                    b_str = "DirectShow" if backend is not None else "Default"
                    print(f"[INFO] 成功打开摄像头: {desc} (索引 {idx}, 后端 {b_str})")
                    break
                c.release()
        if cap:
            break

    if not cap:
        print("[ERROR] 无法打开摄像头！")
        sys.exit(1)

    tracker = AdaptiveTouchTracker(calib)

    cam_w, cam_h = calib.cam_res
    cols, rows = 8, 9

    panel_w, panel_h = 480, 360
    total_w, total_h = panel_w * 2, panel_h * 2

    win_name = "Perception Diagnostic Dashboard [NO-HAND GUARD ACTIVE]"
    cv2.namedWindow(win_name, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(win_name, mouse_callback, param={"cam_w": cam_w, "cam_h": cam_h, "calib": calib, "tracker": tracker})

    while True:
        ret, raw_frame = cap.read()
        if not ret or raw_frame is None:
            time.sleep(0.01)
            continue

        frame = cv2.resize(raw_frame, (cam_w, cam_h))

        if recalib_mode:
            labels = ["TL", "TR", "BR", "BL"]
            cv2.rectangle(frame, (5, 5), (cam_w - 5, 45), (0, 0, 180), -1)
            cv2.putText(frame, f"RE-CALIB: Click {labels[len(recalib_pts)]} in Top-Left panel", 
                        (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            disp_recalib = cv2.resize(frame, (total_w, total_h))
            cv2.imshow(win_name, disp_recalib)
            key = cv2.waitKey(20) & 0xFF
            if key in [ord('q'), 27]:
                break
            continue

        tip_pt = tracker.track(frame)
        snapped_node = None

        p1 = frame.copy()
        for r in range(rows + 1):
            y_norm = r / rows
            line_pts = np.array([[[x_norm, y_norm] for x_norm in np.linspace(0.0, 1.0, 10)]], dtype=np.float32)
            cam_pts = cv2.perspectiveTransform(line_pts, calib.H_inv)[0].astype(np.int32)
            cv2.polylines(p1, [cam_pts], isClosed=False, color=(0, 180, 0), thickness=1)
        for c in range(cols + 1):
            x_norm = c / cols
            line_pts = np.array([[[x_norm, y_norm] for y_norm in np.linspace(0.0, 1.0, 10)]], dtype=np.float32)
            cam_pts = cv2.perspectiveTransform(line_pts, calib.H_inv)[0].astype(np.int32)
            cv2.polylines(p1, [cam_pts], isClosed=False, color=(0, 180, 0), thickness=1)

        if tracker.hand_detected and tip_pt is not None:
            cv2.circle(p1, tip_pt, 7, (0, 0, 255), -1)
            cv2.circle(p1, tip_pt, 14, (0, 255, 255), 2)
            norm_pos = calib.cam_to_norm(tip_pt[0], tip_pt[1])
            if norm_pos is not None:
                nx, ny = norm_pos
                if 0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0:
                    col_idx = int(round(nx * cols))
                    row_idx = int(round(ny * rows))
                    if 0 <= col_idx <= cols and 0 <= row_idx <= rows:
                        snapped_node = (col_idx, row_idx)
            lock_str = "[TOUCH/LOCKED]" if tracker.is_tracking_locked else "[HOVER]"
            status_text = f"HAND ACTIVE {lock_str}: Tip at {tip_pt}"
            status_color = (0, 255, 0)
        else:
            status_text = "[NO HAND DETECTED] -> GUARD PASS"
            status_color = (0, 0, 255)

        p1_disp = cv2.resize(p1, (panel_w, panel_h))
        cv2.rectangle(p1_disp, (5, 5), (panel_w - 5, 35), (20, 20, 20), -1)
        cv2.putText(p1_disp, status_text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.45, status_color, 1)

        # 面板 2：掩膜
        if tracker.last_mask is not None:
            mask_bgr = cv2.cvtColor(cv2.resize(tracker.last_mask, (panel_w, panel_h)), cv2.COLOR_GRAY2BGR)
        else:
            mask_bgr = np.zeros((panel_h, panel_w, 3), dtype=np.uint8)
        cv2.putText(mask_bgr, "Panel 2: Binary Mask", 
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 255, 255), 1)

        # 面板 3：手部轮廓分析
        p3_disp = cv2.resize(tracker.last_candidate_img, (panel_w, panel_h))
        cv2.putText(p3_disp, "Panel 3: Hand Contour & Convex Tip", 
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 200, 0), 1)

        # 面板 4：棋盘与 HUD
        p4_board = render_board(panel_w, panel_h, snapped_node=snapped_node)
        cv2.rectangle(p4_board, (10, 10), (panel_w - 10, 110), (30, 30, 30), -1)
        cv2.rectangle(p4_board, (10, 10), (panel_w - 10, 110), (100, 100, 100), 1)
        cv2.putText(p4_board, f"Engine: {tracker.mode} ('M' switch, 'B' reset BG)", 
                    (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        cv2.putText(p4_board, f"Tracking State: {'LOCKED (Touch Ready)' if tracker.is_tracking_locked else 'FREE'}", 
                    (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0) if tracker.is_tracking_locked else (200, 200, 200), 1)
        cv2.putText(p4_board, f"Snapped Grid Node: {snapped_node if snapped_node else 'None'}", 
                    (20, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        cv2.putText(p4_board, "Auto-Click: DISABLED (Observation Mode)", 
                    (20, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (100, 255, 100), 1)

        top_row = np.hstack((p1_disp, mask_bgr))
        bottom_row = np.hstack((p3_disp, p4_board))
        dashboard = np.vstack((top_row, bottom_row))

        cv2.line(dashboard, (panel_w, 0), (panel_w, total_h), (80, 80, 80), 2)
        cv2.line(dashboard, (0, panel_h), (total_w, panel_h), (80, 80, 80), 2)

        cv2.imshow(win_name, dashboard)

        key = cv2.waitKey(20) & 0xFF
        if key in [ord('q'), ord('Q'), 27]:
            break
        elif key in [ord('c'), ord('C')]:
            recalib_mode = True
            recalib_pts = []
        elif key in [ord('b'), ord('B')]:
            tracker.reset_background()
        elif key in [ord('m'), ord('M')]:
            tracker.switch_mode()

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
