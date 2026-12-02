"""main.py: Điểm khởi chạy duy nhất (Entry point) hợp nhất toàn bộ Backend và Frontend.

Cách chạy:
    - Chạy bình thường (giao diện đăng nhập):  python main.py
    - Chạy thẳng với quyền Admin:              python main.py --admin
    - Chạy chế độ Terminal/CLI:               python main.py --cli
    - Bật bình luận realtime (WebSocket):      python main.py --chat ws://192.168.1.10:8765
      (hoặc đặt biến môi trường KANBAN_CHAT_URL; server chạy bằng `python chat_server.py`)
"""
import os
import shutil
import sys
import tkinter as tk
from urllib.parse import urlsplit

from config import TEN_FILE_DU_AN, TEN_FILE_DU_LIEU_MOC, THU_MUC_DATA
from services.QuanLyKaban import QuanLyKanban
from ui.styles import theme
from ui.login_window import LoginWindow
from ui.main_window import MainWindow
from logger import logger


def chay_che_do_cli(ql: QuanLyKanban):
    """Chạy chế độ console terminal để in nhanh danh sách dự án."""
    print("=" * 60)
    print("             ỨNG DỤNG QUẢN LÝ TIẾN ĐỘ KANBAN (CLI)")
    print("=" * 60)
    try:
        ql.dang_nhap("admin", "123456")
        ds = ql.lay_danh_sach_du_an()
        if not ds:
            print("Chưa có dự án nào trong hệ thống.")
            return
        for da in ds:
            print(f"\n[DỰ ÁN] {da.ma_du_an} — {da.ten_du_an} ({len(da.cong_viec)} công việc)")
            for cv in da.cong_viec:
                print(f"  • [{cv.ma_cong_viec}] {cv.tieu_de:<30} | {cv.trang_thai:<12} | Ưu tiên: {cv.muc_uu_tien}")
    except Exception as err:
        print(f"Lỗi CLI: {err}")
    print("=" * 60)


def chay_giao_dien(ql: QuanLyKanban):
    """Khởi chạy ứng dụng giao diện đồ họa (GUI) chuẩn Figma."""
    goc = tk.Tk()
    goc.withdraw()
    theme.ap_dung_style()

    def mo_dang_nhap():
        LoginWindow(goc, ql, mo_cua_so_chinh)

    def mo_cua_so_chinh(_nguoi_dung):
        MainWindow(goc, ql, khi_dang_xuat=mo_dang_nhap)

    # Nếu truyền cờ --admin hoặc --direct thì tự động đăng nhập admin
    if ("--admin" in sys.argv or "--direct" in sys.argv) and not hasattr(ql, "lan_client"):
        try:
            nd = ql.dang_nhap("admin", "123456")
            mo_cua_so_chinh(nd)
        except Exception as err:
            logger.warning(f"Không thể tự đăng nhập admin: {err}. Mở màn hình đăng nhập.")
            mo_dang_nhap()
    else:
        mo_dang_nhap()

    goc.mainloop()


def chuan_bi_du_lieu_khi_dong_goi():
    """Khi chạy từ file .exe (PyInstaller): chép dữ liệu mẫu đã đóng gói ra thư mục data cạnh file .exe.

    Dữ liệu cần nằm cạnh .exe để ghi được và còn nguyên sau khi tắt ứng dụng. Chỉ chép file còn thiếu,
    không bao giờ ghi đè file người dùng đã có. Gói exe chỉ chứa file cấu hình (không có tài khoản,
    dự án); tài khoản mẫu được tạo khi chạy lần đầu. Chạy bằng `python main.py` thì bỏ qua.
    """
    if not getattr(sys, "frozen", False):
        return
    nguon = os.path.join(getattr(sys, "_MEIPASS", ""), "data")
    dich = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "data")
    if not os.path.isdir(nguon):
        return
    try:
        os.makedirs(dich, exist_ok=True)
        for tenFile in os.listdir(nguon):
            fileNguon, fileDich = os.path.join(nguon, tenFile), os.path.join(dich, tenFile)
            if os.path.isfile(fileNguon) and not os.path.exists(fileDich):
                shutil.copy2(fileNguon, fileDich)
                logger.info(f"Đã chép dữ liệu mẫu '{tenFile}' ra '{dich}'")
    except OSError as loi:
        logger.error(f"Không chép được dữ liệu mẫu (thư mục có thể không cho ghi): {loi}")


def lay_dia_chi_chat(argv=None):
    """Lấy địa chỉ server bình luận từ `--chat <url>` hoặc biến môi trường KANBAN_CHAT_URL."""
    argv = sys.argv if argv is None else argv
    if "--chat" in argv:
        i = argv.index("--chat")
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            return argv[i + 1]
        logger.warning("Thiếu địa chỉ sau --chat, ví dụ: --chat ws://192.168.1.10:8765")
        return None
    return os.environ.get("KANBAN_CHAT_URL") or None


def lay_dia_chi_lan(argv=None):
    argv = sys.argv if argv is None else argv
    if "--lan" in argv:
        i = argv.index("--lan")
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            return argv[i + 1]
        raise ValueError("Cần địa chỉ sau --lan, ví dụ: --lan http://192.168.1.10:8766")
    return os.environ.get("KANBAN_LAN_URL") or None


def lay_dia_chi_lan_ws(url, argv=None):
    argv = sys.argv if argv is None else argv
    if "--lan-ws" in argv:
        i = argv.index("--lan-ws")
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            return argv[i + 1]
        raise ValueError("Cần địa chỉ sau --lan-ws")
    parsed = urlsplit(url)
    return f"{'wss' if parsed.scheme == 'https' else 'ws'}://{parsed.hostname}:{(parsed.port or 8766) + 1}"


def ket_noi_chat(ql: QuanLyKanban, url):
    """Gắn ChatClient vào ql nếu có địa chỉ server; lỗi thì chạy ngoại tuyến như cũ."""
    if not url:
        return None
    try:
        from services.chat_client import ChatClient
        client = ChatClient(url)
    except ImportError:
        logger.warning("Chưa cài thư viện 'websockets' (pip install -r requirements.txt); bình luận chạy ngoại tuyến.")
        return None
    except ValueError as loi:
        logger.warning(f"{loi}; bình luận chạy ngoại tuyến.")
        return None
    client.bat_dau()
    ql.chat = client
    return client


def main():
    if "--chat-server" in sys.argv:
        import asyncio
        import logging
        from chat_server import chay_server
        os.makedirs(THU_MUC_DATA, exist_ok=True)
        logger.handlers.clear()
        logger.addHandler(logging.FileHandler(os.path.join(THU_MUC_DATA, "chat_server.log"), encoding="utf-8"))
        try:
            asyncio.run(chay_server())
        except Exception:
            logger.exception("Máy chủ chat không khởi động được")
            raise
        return
    chuan_bi_du_lieu_khi_dong_goi()
    logger.info("Khởi động Ứng dụng Quản lý Kanban...")
    lan_url = lay_dia_chi_lan()
    if lan_url:
        from services.lan_remote import QuanLyKanbanLan
        ql = QuanLyKanbanLan(lan_url, lay_dia_chi_lan_ws(lan_url))
    else:
        ql = QuanLyKanban(TEN_FILE_DU_AN, TEN_FILE_DU_LIEU_MOC)

    if "--cli" in sys.argv and lan_url:
        raise ValueError("Chế độ --cli chưa hỗ trợ --lan; hãy mở giao diện để đăng nhập")
    if "--cli" in sys.argv:
        chay_che_do_cli(ql)
    else:
        if not lan_url:
            ket_noi_chat(ql, lay_dia_chi_chat())
        try:
            chay_giao_dien(ql)
        finally:
            client = getattr(ql, "chat", None)   # gồm cả client bật từ nút Chat trong ứng dụng
            if client is not None:
                client.dung()
            from services.chat_launcher import dung_server_dong_goi
            dung_server_dong_goi()

if __name__ == "__main__":
    main()
