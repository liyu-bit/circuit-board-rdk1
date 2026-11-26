@echo off
chcp 65001 >nul
title 步骤二：四点单应性标定与 AR 反投影贴合验证
cd /d "%~dp0..\tools"
echo 正在启动空间标定工具...
python step2_spatial_calibration.py
pause
