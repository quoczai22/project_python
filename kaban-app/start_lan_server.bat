@echo off
setlocal
cd /d "%~dp0"
set "KANBAN_DATA_DIR=%~1"
if "%KANBAN_DATA_DIR%"=="" if exist "%~dp0server_data_demo\du_an.json" set "KANBAN_DATA_DIR=%~dp0server_data_demo"
if "%KANBAN_DATA_DIR%"=="" (
    echo Keo thu muc du lieu vao file bat hoac chay: start_lan_server.bat D:\kanban-data
    pause
    exit /b 1
)
if not exist "%KANBAN_DATA_DIR%\du_an.json" (
    echo Thieu du_an.json trong "%KANBAN_DATA_DIR%"
    pause
    exit /b 1
)
if not exist "%KANBAN_DATA_DIR%\du_lieu_moc.json" (
    echo Thieu du_lieu_moc.json trong "%KANBAN_DATA_DIR%"
    pause
    exit /b 1
)
if exist "%~dp0KanbanServer.exe" (
    "%~dp0KanbanServer.exe" --host 0.0.0.0 --port 8766 --ws-port 8767 --data-dir "%KANBAN_DATA_DIR%"
) else (
    python lan_server.py --host 0.0.0.0 --port 8766 --ws-port 8767 --data-dir "%KANBAN_DATA_DIR%"
)
if errorlevel 1 pause
