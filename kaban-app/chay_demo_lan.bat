@echo off
setlocal EnableExtensions
title Kanban - Chay demo nhieu may (LAN + Chat)
cd /d "%~dp0"

rem Cach dung: chay_demo_lan.bat [thu_muc_du_lieu]
rem Mac dinh dung thu muc demo_data canh file nay; neu chua co thi tu tao du lieu demo day du.
set "DATA=%~1"
if "%DATA%"=="" set "DATA=%~dp0demo_data"

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
    where py >nul 2>nul && set "PY=py -3"
)

if not exist "%DATA%\du_an.json" (
    if not defined PY (
        echo [LOI] Khong co du lieu va khong tim thay Python de tao du lieu demo.
        pause
        exit /b 1
    )
    echo Dang tao du lieu demo tai "%DATA%" ...
    %PY% tools\tao_du_lieu_demo_day_du.py "%DATA%"
    if errorlevel 1 (
        echo [LOI] Khong tao duoc du lieu demo.
        pause
        exit /b 1
    )
)

rem --- Mo tuong lua cho 3 cong (can quyen Admin; khong du quyen thi bo qua) ---
netsh advfirewall firewall show rule name="Kanban Demo LAN" >nul 2>nul
if errorlevel 1 (
    netsh advfirewall firewall add rule name="Kanban Demo LAN" dir=in action=allow protocol=TCP localport=8765-8767 >nul 2>nul
    if errorlevel 1 (
        echo [Luu y] Chua mo duoc tuong lua do thieu quyen Admin. Neu may khac khong noi duoc,
        echo         chuot phai file nay chon "Run as administrator".
        echo.
    )
)

echo ==================================================
echo   MAY CHU DEMO KANBAN
echo   Cac may khac chay start_lan_client.bat va nhap mot trong cac dia chi:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /C:"IPv4"') do echo        http:%%a:8766
echo   (cung Wi-Fi / mang LAN). Chat: bam nut Chat, chon may chu cung IP, cong 8765.
echo   Tai khoan demo: admin / leader_minh / khoa / anpv ... mat khau 123456
echo   DONG CAC CUA SO SERVER DE TAT.
echo ==================================================

if exist "%~dp0KanbanServer.exe" (
    start "Kanban LAN server" "%~dp0KanbanServer.exe" --host 0.0.0.0 --port 8766 --ws-port 8767 --data-dir "%DATA%"
) else (
    start "Kanban LAN server" %PY% lan_server.py --host 0.0.0.0 --port 8766 --ws-port 8767 --data-dir "%DATA%"
)
start "Kanban Chat server" %PY% chat_server.py --port 8765
echo.
echo Da bat server LAN (8766/8767) va server Chat (8765).
pause
