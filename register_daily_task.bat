@echo off
chcp 65001 >nul
cd /d "%~dp0"

set TASK_NAME=LithiumPaperRadarDaily
set PYTHON_EXE=%~dp0.venv\Scripts\python.exe
set SCRIPT_PATH=%~dp0daily_job.py

echo 正在注册 Windows 每日定时任务（每天晚上 22:00 半价非高峰时段后台全自动同步并总结锂电池论文）...
schtasks /Create /TN "%TASK_NAME%" /TR "\"%PYTHON_EXE%\" \"%SCRIPT_PATH%\"" /SC DAILY /ST 22:00 /F

if %errorlevel% equ 0 (
    echo.
    echo [成功] 已创建 Windows 每日定时任务：%TASK_NAME%（每天 22:00 自动运行）
    echo 如需取消定时任务，可运行：schtasks /Delete /TN "%TASK_NAME%" /F
) else (
    echo.
    echo [提示] 创建定时任务失败，请右键“以管理员身份运行”本脚本，或在软件保持打开时使用内置定时功能。
)
pause
