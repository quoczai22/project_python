@echo off
setlocal
cd /d "%~dp0"
set "KANBAN_LAN_URL=%~1"
if "%KANBAN_LAN_URL%"=="" set /p "KANBAN_LAN_URL=Dia chi server (vi du http://192.168.1.10:8766): "
if "%KANBAN_LAN_URL%"=="" exit /b 1
if exist "%~dp0KanbanApp.exe" (
    start "" "%~dp0KanbanApp.exe" --lan "%KANBAN_LAN_URL%"
) else (
    python main.py --lan "%KANBAN_LAN_URL%"
)
