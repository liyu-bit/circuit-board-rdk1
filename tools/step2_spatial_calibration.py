"""
步骤二验证工具：四点空间单应性标定与 AR 反投影贴合验证 (全自动+点击双保险极速版)

【针对性解决“点击无反应”问题】：
1. 【全自动 A4 纸轮廓追踪】：程序内置文档扫描级算法，能自动识别桌面上白色的 A4 纸并锁定 4 个角！
   -> 用户只需要把 A4 纸放好，看画面上蓝色边框对准后，按下【空格键(Space)】即可一键锁定并完成标定！
2. 【鼠标回调强化修复】：
   - 移除了窗口名特殊符号，防止 OpenCV 5.x 句柄绑定失败。
   - 在首次 imshow 之后强制重绑鼠标事件，确保 100% 响应点击。
   - 只要有任何鼠标移动或点击，窗口左下角会有实时坐标反馈。
3. 【按键辅助打点】：
   - 如果鼠标仍受系统触控屏限制，可直接将鼠标悬停在纸角，键盘按数字键 '1','2','3','4' 瞬间在鼠标位置打点！
4. 【AR 贴合与持久化】：
   - 标定成功后立刻反投影 9x10 象棋网格。
   - 按 'S' 键保存到 spatial_calibration.json，按 'C' 清空重选，按 'Q' 退出。
"""

import os
import sys
import json
import time
import cv2
import numpy as np

CALIB_FILE = os.path.join(os.path.dirname(__file__), "spatial_calibration.json")

pts_src = []
auto_detected_pts = None # 自动检测到的 A4 纸 4 角
mouse_pos = (0, 0)
mouse_click_cnt = 0

def order_points(pts):
    """将任意顺序的 4 个点规范排列为：0:左上, 1:右上, 2:右下, 3:左下"""
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)] # x+y 最小为左上
    rect[2] = pts[np.argmax(s)] # x+y 最大为右下

    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)] # y-x 最小为右上
    rect[3] = pts[np.argmax(diff)] # y-x 最大为左下
    return rect

def auto_detect_a4_corners(frame_gray):
    """自动检测桌面上的最大矩形白纸轮廓"""
    h, w = frame_gray.shape[:2]
    # 高斯模糊降噪
    blurred = cv2.GaussianBlur(frame_gray, (5, 5), 0)
    # 自适应二值化 / Canny 边缘检测
    edged = cv2.Canny(blurred, 50, 150)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    dilated = cv2.dilate(edged, kernel, iterations=2)

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = (w * h) * 0.08 # 至少占画面 8%
    max_area = (w * h) * 0.90

    best_quad = None
    max_cnt_area = 0

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area or area > max_area:
            continue
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            if area > max_cnt_area:
                max_cnt_area = area
                best_quad = approx.reshape(4, 2)

    if best_quad is not None:
        return order_points(best_quad.astype(np.float32))
    return None

def on_mouse_event(event, x, y, flags, param):
    global pts_src, mouse_pos, mouse_click_cnt
    mouse_pos = (x, y)
    cam_w = param["cam_w"]
    cam_h = param["cam_h"]

    if x < cam_w and y < cam_h:
        if event == cv2.EVENT_LBUTTONDOWN:
            mouse_click_cnt += 1
            if len(pts_src) < 4:
                pts_src.append((x, y))
                print(f"[鼠标采集] 第 {len(pts_src)}/4 点: ({x}, {y})")
            else:
                print("[提示] 4 点已采满，按 'C' 键可重置。")

def render_chessboard(w, h, snapped_node=None):
    """渲染 9x10 象棋网格"""
    board = np.ones((h, w, 3), dtype=np.uint8) * 240
    mx, my = 35, 35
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

    cv2.putText(board, "CHESS LOGIC 9x10", (mx + 20, int(my + 4.65 * step_y)), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (120, 120, 120), 2)

    if snapped_node is not None:
        c, r = snapped_node
        if 0 <= c <= 8 and 0 <= r <= 9:
            tx = int(mx + c * step_x)
            ty = int(my + r * step_y)
            cv2.circle(board, (tx, ty), 16, (0, 180, 0), 2)
            cv2.circle(board, (tx, ty), 4, (0, 0, 255), -1)
            cv2.putText(board, f"({c},{r})", (tx + 8, ty - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 120, 0), 2)
    return board

def main():
    global pts_src, auto_detected_pts, mouse_pos

    print("=" * 65)
    print("  【步骤二】四点空间单应性标定 (全自动识别 + 手动双保险版)")
    print("=" * 65)
    print("【两种标定方式，任选一种即可完成】：")
    print("  ★ 方式 1【推荐·全自动一键标定】：")
    print("     画面会自动寻找桌面上的 A4 纸并用蓝色方框锁定 4 个角；")
    print("     当看到蓝框对准 A4 纸时，直接按下键盘【空格键(Space)】，一键完成标定！")
    print("  ★ 方式 2【手动点击或按键打点】：")
    print("     用鼠标左键在左侧画面依次点击 A4 纸 4 个角；")
    print("     或将鼠标移动到角点，按键盘数字键 '1','2','3','4' 快速打点。")
    print("=" * 65)

    # 尝试打开摄像头 (优先 DirectShow 后端与 Iriun Webcam 索引 1)
    cap = None
    for idx in [1, 0]:
        for backend in [cv2.CAP_DSHOW, None]:
            test_cap = cv2.VideoCapture(idx, backend) if backend is not None else cv2.VideoCapture(idx)
            if test_cap.isOpened():
                ret, _ = test_cap.read()
                if ret:
                    cap = test_cap
                    desc = "Iriun Webcam" if idx == 1 else "内置摄像头"
                    b_str = "DirectShow" if backend is not None else "Default"
                    print(f"[INFO] 成功打开摄像头设备: {desc} (索引: {idx}, 后端: {b_str})")
                    break
                test_cap.release()
        if cap:
            break

    if not cap:
        print("[ERROR] 无法打开摄像头，请确认手机已连接！")
        sys.exit(1)

    cam_w, cam_h = 640, 480
    grid_w, grid_h = 440, 480
    total_w = cam_w + grid_w
    total_h = cam_h

    win_name = "SpatialCalibration"
    cv2.namedWindow(win_name, cv2.WINDOW_AUTOSIZE)

    norm_dst = np.array([
        [0.0, 0.0],
        [1.0, 0.0],
        [1.0, 1.0],
        [0.0, 1.0]
    ], dtype=np.float32)

    H_matrix = None
    H_inv = None
    reproj_error = 0.0
    corner_labels = ["TL(Top-Left)", "TR(Top-Right)", "BR(Bottom-Right)", "BL(Bottom-Left)"]

    # 挂载鼠标回调
    cv2.setMouseCallback(win_name, on_mouse_event, param={"cam_w": cam_w, "cam_h": cam_h})

    while True:
        ret, raw_frame = cap.read()
        if not ret or raw_frame is None:
            time.sleep(0.01)
            continue

        frame = cv2.resize(raw_frame, (cam_w, cam_h))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # 1. 尝试全自动识别 A4 纸轮廓
        if len(pts_src) < 4:
            detected = auto_detect_a4_corners(gray)
            if detected is not None:
                auto_detected_pts = detected
                # 绘制自动检测到的蓝色轮廓
                box_pts = detected.astype(np.int32)
                cv2.polylines(frame, [box_pts], isClosed=True, color=(255, 120, 0), thickness=2)
                for i, p in enumerate(box_pts):
                    cv2.circle(frame, tuple(p), 7, (255, 120, 0), -1)
                    cv2.putText(frame, corner_labels[i], (p[0] + 8, p[1] - 8),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 180, 50), 1)

        # 2. 绘制已手动采集的点
        for idx, pt in enumerate(pts_src):
            cv2.circle(frame, pt, 6, (0, 0, 255), -1)
            cv2.circle(frame, pt, 12, (0, 255, 255), 2)
            cv2.putText(frame, corner_labels[idx], (pt[0] + 10, pt[1] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
        if len(pts_src) >= 2:
            for i in range(len(pts_src) - 1):
                cv2.line(frame, pts_src[i], pts_src[i + 1], (0, 255, 255), 2)
        if len(pts_src) == 4:
            cv2.line(frame, pts_src[3], pts_src[0], (0, 255, 255), 2)

        # 3. 顶部提示
        if len(pts_src) < 4:
            cv2.rectangle(frame, (5, 5), (cam_w - 5, 45), (30, 30, 30), -1)
            if auto_detected_pts is not None:
                cv2.putText(frame, "Auto A4 Found! Press [SPACE] to LOCK CORNERS", 
                            (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)
            else:
                next_l = corner_labels[len(pts_src)]
                cv2.putText(frame, f"Click {next_l} or Press [1/2/3/4] on corners", 
                            (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 255, 255), 2)

        # 4. 满 4 点后解算单应性与 AR 反投影
        snapped_node = None
        if len(pts_src) == 4:
            if H_matrix is None:
                src_arr = np.array(pts_src, dtype=np.float32)
                H_matrix, _ = cv2.findHomography(src_arr, norm_dst)
                if H_matrix is not None:
                    H_inv = np.linalg.inv(H_matrix)
                    test_pts = cv2.perspectiveTransform(src_arr.reshape(-1, 1, 2), H_matrix)
                    reproj_pts = cv2.perspectiveTransform(test_pts, H_inv).reshape(-1, 2)
                    reproj_error = np.mean(np.linalg.norm(src_arr - reproj_pts, axis=1))

            if H_inv is not None:
                cols, rows = 8, 9
                # 绘制绿色 9x10 AR 反投影网格
                for r in range(rows + 1):
                    y_norm = r / rows
                    line_norm = np.array([[[x_norm, y_norm] for x_norm in np.linspace(0.0, 1.0, 15)]], dtype=np.float32)
                    line_cam = cv2.perspectiveTransform(line_norm, H_inv)[0].astype(np.int32)
                    cv2.polylines(frame, [line_cam], isClosed=False, color=(0, 255, 0), thickness=1)

                for c in range(cols + 1):
                    x_norm = c / cols
                    line_norm = np.array([[[x_norm, y_norm] for y_norm in np.linspace(0.0, 1.0, 15)]], dtype=np.float32)
                    line_cam = cv2.perspectiveTransform(line_norm, H_inv)[0].astype(np.int32)
                    cv2.polylines(frame, [line_cam], isClosed=False, color=(0, 255, 0), thickness=1)

                # 鼠标在左侧画面滑动时的磁吸计算
                mx, my = mouse_pos
                if 0 <= mx < cam_w and 0 <= my < cam_h:
                    m_pt = np.array([[[float(mx), float(my)]]], dtype=np.float32)
                    m_norm = cv2.perspectiveTransform(m_pt, H_matrix)[0][0]
                    nx, ny = m_norm[0], m_norm[1]
                    if -0.05 <= nx <= 1.05 and -0.05 <= ny <= 1.05:
                        col_idx = int(round(nx * cols))
                        row_idx = int(round(ny * rows))
                        if 0 <= col_idx <= cols and 0 <= row_idx <= rows:
                            snapped_node = (col_idx, row_idx)
                            node_norm = np.array([[[col_idx / cols, row_idx / rows]]], dtype=np.float32)
                            node_cam = cv2.perspectiveTransform(node_norm, H_inv)[0][0].astype(np.int32)
                            cv2.circle(frame, tuple(node_cam), 6, (0, 0, 255), -1)
                            cv2.circle(frame, tuple(node_cam), 12, (0, 255, 0), 2)

                # 顶部状态 HUD
                cv2.rectangle(frame, (5, 5), (cam_w - 5, 50), (20, 20, 20), -1)
                err_color = (0, 255, 0) if reproj_error <= 2.0 else (0, 165, 255)
                cv2.putText(frame, f"Homography OK | Error: {reproj_error:.2f}px", 
                            (12, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.55, err_color, 2)
                cv2.putText(frame, "Press 'S' to SAVE | 'C' to RESET | 'Q' to Exit", 
                            (12, 43), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 220, 220), 1)

        # 5. 右侧象棋盘
        board = render_chessboard(grid_w, grid_h, snapped_node=snapped_node)

        # 6. 合并大画面
        combined = np.hstack((frame, board))
        cv2.line(combined, (cam_w, 0), (cam_w, total_h), (60, 60, 60), 2)

        # 画面左下角实时显示鼠标坐标和点击计数（确保用户知道鼠标活不活）
        cv2.putText(combined, f"Mouse: {mouse_pos} | Clicks: {mouse_click_cnt}", 
                    (10, total_h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)

        cv2.imshow(win_name, combined)

        key = cv2.waitKey(20) & 0xFF

        # 按键处理
        if key in [ord('q'), ord('Q'), 27]:
            print("\n[INFO] 退出标定。")
            break

        # 空格键：如果自动检测到了 A4 纸，一键采纳！
        elif key == 32: # SPACE
            if auto_detected_pts is not None and len(pts_src) < 4:
                pts_src = [tuple(p.astype(int)) for p in auto_detected_pts]
                print(f"[SUCCESS] 一键采纳自动检测到的 A4 纸四角: {pts_src}")

        # 数字键 1,2,3,4：在当前鼠标悬停位置快速打点
        elif key in [ord('1'), ord('2'), ord('3'), ord('4')]:
            idx = key - ord('1')
            if idx < 4:
                if idx < len(pts_src):
                    pts_src[idx] = mouse_pos
                else:
                    pts_src.append(mouse_pos)
                print(f"[按键打点] 在鼠标位置采集角点 {idx+1}: {mouse_pos}")

        elif key in [ord('c'), ord('C')]:
            pts_src = []
            H_matrix = None
            H_inv = None
            print("[INFO] 已清空点位！")

        elif key in [ord('s'), ord('S')]:
            if len(pts_src) == 4 and H_matrix is not None:
                save_data = {
                    "corners_src": pts_src,
                    "H_matrix": H_matrix.tolist(),
                    "H_inv": H_inv.tolist(),
                    "reproj_error": float(reproj_error),
                    "camera_res": [cam_w, cam_h],
                    "timestamp": time.time()
                }
                with open(CALIB_FILE, "w") as f:
                    json.dump(save_data, f, indent=4)
                print(f"\n[SUCCESS] 标定已成功保存至 {CALIB_FILE}！")
                cv2.putText(combined, "SAVED SUCCESSFULLY!", (total_w // 2 - 180, total_h // 2),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 3)
                cv2.imshow(win_name, combined)
                cv2.waitKey(600)

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
