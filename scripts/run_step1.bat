@echo off
chcp 65001 >nul
title 步骤一：摄像头对齐与检测工具
cd /d "%~dp0..\tools"
echo 正在启动摄像头检测工具...
python step1_camera_setup.py
pause
