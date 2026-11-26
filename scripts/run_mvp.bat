@echo off
chcp 65001 >nul
title 四分屏感知诊断仪表盘 (Perception Diagnostic Dashboard)
cd /d "%~dp0..\tools"
echo =======================================================
echo   正在启动四分屏手部感知诊断仪表盘...
echo   (无手门禁 + 二值掩膜透视 + 关闭自动点击)
echo =======================================================
python "..\src\mvp_spatial_hand_test.py"
pause
