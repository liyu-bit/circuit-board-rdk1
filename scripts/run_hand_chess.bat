@echo off
chcp 65001 >nul
cd /d "%~dp0..\src"
title Hand Chess Integration
echo 请先关闭旧的摄像头测试窗口。本程序会打开摄像头和棋盘网页。
python -B hand_chess_bridge.py
pause
