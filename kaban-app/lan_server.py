"""API LAN tối thiểu: một máy chủ giữ JSON, nhiều client cùng truy cập.

Chạy: python lan_server.py --host 0.0.0.0 --port 8766 --data-dir D:\\kanban-data
Chỉ dùng trên mạng LAN tin cậy; HTTP chưa mã hóa đường truyền.
"""

import argparse
import asyncio
import json
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from config import (LAN_CUA_SO_SAI_GIAY, LAN_SO_LAN_SAI_MOI_IP_TOI_DA, LAN_SO_LAN_SAI_TOI_DA,
                    LAN_THOI_GIAN_KHOA_GIAY)
from exceptions import KanbanException
from services.QuanLyKaban import QuanLyKanban


GIOI_HAN_BODY = 1024 * 1024
THOI_HAN_PHIEN = 8 * 60 * 60
MA_DU_AN = re.compile(r"DA-\d{3,}")


class MayChuKanban(HTTPServer):
    """HTTPServer xử lý lần lượt từng request, tránh hai lượt ghi JSON đồng thời."""

    def __init__(self, dia_chi, thu_muc_data):
        self.thu_muc_data = os.path.abspath(thu_muc_data)
        self.file_du_an = os.path.join(self.thu_muc_data, "du_an.json")
        self.file_tai_khoan = os.path.join(self.thu_muc_data, "du_lieu_moc.json")
        for duong_dan in (self.file_du_an, self.file_tai_khoan):
            if not os.path.isfile(duong_dan):
                raise FileNotFoundError(f"Thiếu dữ liệu server: {duong_dan}")
        self.phien = {}  # token -> (tên đăng nhập, thời điểm hết hạn)
        self.dong_ho = time.time  # tách riêng để kiểm thử thay đổi thời gian
        self._dang_nhap_sai = {}  # khóa -> {"lan": [thời điểm sai], "khoa_den": thời điểm}
        self._khoa_dang_nhap = threading.Lock()
        self.ma_may_chu = secrets.token_hex(8)
        self.so_thu_tu = 0
        self.su_kien = []
        self._ws_loop = None
        self._ws_thread = None
        self._ws_clients = {}
        self._ws_stop = None
        super().__init__(dia_chi, XuLyKanban)

    # ---- Chống dò mật khẩu: khóa tạm theo (IP, tài khoản) và theo tổng số lần sai của IP ----
    @staticmethod
    def _cac_khoa_dang_nhap(ip, ten):
        ten = str(ten if ten is not None else "")[:64].lower()
        return (("tk", ip, ten), ("ip", ip, None))

    def giay_con_khoa_dang_nhap(self, ip, ten):
        """Số giây còn bị khóa (0 nếu được phép thử đăng nhập)."""
        bay_gio = self.dong_ho()
        with self._khoa_dang_nhap:
            con_lai = 0
            for khoa in self._cac_khoa_dang_nhap(ip, ten):
                muc = self._dang_nhap_sai.get(khoa)
                if muc and muc["khoa_den"] > bay_gio:
                    con_lai = max(con_lai, int(muc["khoa_den"] - bay_gio) + 1)
            return con_lai

    def ghi_dang_nhap_sai(self, ip, ten):
        bay_gio = self.dong_ho()
        gioi_han = {"tk": LAN_SO_LAN_SAI_TOI_DA, "ip": LAN_SO_LAN_SAI_MOI_IP_TOI_DA}
        with self._khoa_dang_nhap:
            if len(self._dang_nhap_sai) > 5000:  # dọn mục đã hết hạn, tránh phình bộ nhớ khi bị quét tên
                for khoa in [k for k, m in self._dang_nhap_sai.items()
                             if m["khoa_den"] <= bay_gio and not any(
                                 t > bay_gio - LAN_CUA_SO_SAI_GIAY for t in m["lan"])]:
                    del self._dang_nhap_sai[khoa]
            for khoa in self._cac_khoa_dang_nhap(ip, ten):
                muc = self._dang_nhap_sai.setdefault(khoa, {"lan": [], "khoa_den": 0})
                muc["lan"] = [t for t in muc["lan"] if t > bay_gio - LAN_CUA_SO_SAI_GIAY] + [bay_gio]
                if len(muc["lan"]) >= gioi_han[khoa[0]]:
                    muc["khoa_den"] = bay_gio + LAN_THOI_GIAN_KHOA_GIAY
                    muc["lan"] = []

    def xoa_dang_nhap_sai(self, ip, ten):
        """Đăng nhập đúng: xóa bộ đếm của (IP, tài khoản); bộ đếm theo IP vẫn giữ."""
        with self._khoa_dang_nhap:
            self._dang_nhap_sai.pop(self._cac_khoa_dang_nhap(ip, ten)[0], None)

    def ghi_su_kien(self, ma_du_an, tai_nguyen, thay_doi, ma_doi_tuong):
        """Chỉ gọi sau khi service đã lưu thành công."""
        from services.dong_bo_protocol import SuKienDongBo
        self.so_thu_tu += 1
        su_kien = SuKienDongBo(secrets.token_hex(12), ma_du_an, tai_nguyen,
                               thay_doi, ma_doi_tuong, 1, self.so_thu_tu)
        self.su_kien.append(su_kien)
        del self.su_kien[:-500]
        if self._ws_loop is not None and self._ws_loop.is_running():
            asyncio.run_coroutine_threadsafe(self._phat_websocket(su_kien), self._ws_loop)

    def xac_thuc_token(self, token):
        phien = self.phien.get(token)
        if not phien or phien[1] <= time.time():
            self.phien.pop(token, None)
            return None
        ql = self.tao_quan_ly()
        nguoi = next((tv for tv in ql.lay_danh_sach_nguoi_dung()
                      if tv.ten_dang_nhap == phien[0] and not getattr(tv, "bi_khoa", False)), None)
        if nguoi is None:
            self.phien.pop(token, None)
            return None
        ql.nguoi_dung_hien_tai = nguoi
        return ql

    async def _phat_websocket(self, su_kien):
        for ws, token in list(self._ws_clients.items()):
            ql = self.xac_thuc_token(token)
            da = ql.tim_du_an_theo_ma(su_kien.ma_du_an) if ql and su_kien.ma_du_an != "GLOBAL" else None
            if ql is None or (su_kien.ma_du_an != "GLOBAL" and
                              (da is None or not ql.kiem_tra_quyen_du_an(da))):
                continue
            try:
                await ws.send(su_kien.dong_goi())
            except Exception:
                self._ws_clients.pop(ws, None)

    async def _xu_ly_websocket(self, ws):
        try:
            tin = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            token = tin.get("token") if isinstance(tin, dict) else None
            if not isinstance(token, str) or self.xac_thuc_token(token) is None:
                await ws.close(code=1008, reason="Chưa đăng nhập")
                return
            self._ws_clients[ws] = token
            await ws.send(json.dumps({"loai": "san_sang", "server_id": self.ma_may_chu,
                                      "so_thu_tu": self.so_thu_tu}))
            async for _ in ws:
                await ws.close(code=1008, reason="Chỉ nhận sự kiện từ server")
        except (asyncio.TimeoutError, ValueError, TypeError):
            await ws.close(code=1008, reason="Xác thực không hợp lệ")
        finally:
            self._ws_clients.pop(ws, None)

    def bat_dau_websocket(self, host, port):
        """Mở WebSocket cùng tiến trình với HTTP; trả về cổng WS đang nghe."""
        from websockets.asyncio.server import serve
        san_sang = threading.Event()
        loi = []

        async def chay():
            try:
                async with serve(self._xu_ly_websocket, host, port, max_size=16 * 1024) as ws_server:
                    self._ws_stop = asyncio.Event()
                    self.ws_port = ws_server.sockets[0].getsockname()[1]
                    san_sang.set()
                    await self._ws_stop.wait()
            except Exception as err:
                loi.append(err)
                san_sang.set()

        def chay_luong():
            loop = asyncio.new_event_loop()
            self._ws_loop = loop
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(chay())
            finally:
                loop.close()

        self._ws_thread = threading.Thread(target=chay_luong, name="KanbanWS", daemon=True)
        self._ws_thread.start()
        san_sang.wait(timeout=5)
        if loi:
            raise loi[0]
        if not san_sang.is_set():
            raise TimeoutError("WebSocket không khởi động được")
        return self.ws_port

    def dung_websocket(self):
        if self._ws_loop and self._ws_loop.is_running() and self._ws_stop is not None:
            self._ws_loop.call_soon_threadsafe(self._ws_stop.set)
        if self._ws_thread:
            self._ws_thread.join(timeout=5)

    def tao_quan_ly(self):
        ql = QuanLyKanban(self.file_du_an, self.file_tai_khoan)
        ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.thu_muc_data, "nhat_ky.json")
        ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(
            self.thu_muc_data, "viec_chua_hoan_thanh.jsonl")
        return ql


class XuLyKanban(BaseHTTPRequestHandler):
    server: MayChuKanban

    def log_message(self, fmt, *args):
        # Không ghi Authorization hoặc nội dung mật khẩu vào log.
        print("[LAN] " + fmt % args)

    def _tra(self, ma, du_lieu, them_header=None):
        noi_dung = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
        self.send_response(ma)
        for ten_header, gia_tri in (them_header or {}).items():
            self.send_header(ten_header, str(gia_tri))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(noi_dung)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(noi_dung)

    def _tra_loi_nghiep_vu(self, loi):
        ma = {"DATA_CONFLICT": 409, "FORBIDDEN": 403, "NOT_FOUND": 404,
              "UNAUTHORIZED": 401, "STORAGE_ERROR": 500}.get(loi.ma_loi, 400)
        return self._tra(ma, {"loi": loi.thong_diep, "ma_loi": loi.ma_loi})

    def _doc_body(self):
        try:
            do_dai = int(self.headers.get("Content-Length", "0"))
        except ValueError as loi:
            raise ValueError("Content-Length không hợp lệ") from loi
        if do_dai < 1 or do_dai > GIOI_HAN_BODY:
            raise ValueError("Kích thước yêu cầu không hợp lệ")
        du_lieu = json.loads(self.rfile.read(do_dai))
        if not isinstance(du_lieu, dict):
            raise ValueError("Yêu cầu phải là JSON object")
        return du_lieu

    def _xac_thuc(self):
        gia_tri = self.headers.get("Authorization", "")
        if not gia_tri.startswith("Bearer "):
            return None
        token = gia_tri[7:]
        return self.server.xac_thuc_token(token)

    def do_GET(self):
        url = urlsplit(self.path)
        duong_dan = url.path
        if duong_dan == "/health":
            return self._tra(200, {"trang_thai": "ok"})
        ql = self._xac_thuc()
        if ql is None:
            return self._tra(401, {"loi": "Chưa đăng nhập hoặc phiên đã hết hạn"})
        if duong_dan == "/api/v1/snapshot":
            nd = ql.nguoi_dung_hien_tai
            la_admin = nd.vai_tro == "quan_tri"
            du_an = [da for da in ql.lay_danh_sach_du_an() if ql.kiem_tra_quyen_du_an(da)]
            ma_du_an = {da.ma_du_an for da in du_an}
            nguoi_dung = []
            for u in ql.lay_danh_sach_nguoi_dung():
                muc = {"ten_dang_nhap": u.ten_dang_nhap, "ho_ten": u.ho_ten,
                       "vai_tro": u.vai_tro, "email": u.email if la_admin or u is nd or u.ten_dang_nhap == nd.ten_dang_nhap else "",
                       "bi_khoa": u.bi_khoa}
                if la_admin or u.ten_dang_nhap == nd.ten_dang_nhap:
                    muc["yeu_cau_sua_thong_tin"] = u.yeu_cau_sua_thong_tin
                    muc["ly_do_tu_choi_sua"] = u.ly_do_tu_choi_sua
                nguoi_dung.append(muc)
            nhat_ky = [muc for muc in ql.lay_nhat_ky()
                       if la_admin or (muc.get("ma_du_an") in ma_du_an)]
            return self._tra(200, {"du_an": [da.to_dict() for da in du_an],
                                   "nguoi_dung": nguoi_dung, "nguoi_hien_tai": nd.ten_dang_nhap,
                                   "nhat_ky": nhat_ky, "thong_bao": list(reversed(ql.LayThongBaoCuaToi())),
                                   "server_id": self.server.ma_may_chu,
                                   "so_thu_tu": self.server.so_thu_tu})
        if duong_dan == "/api/v1/events":
            try:
                tham_so = parse_qs(url.query)
                tu_so = int(tham_so.get("since", ["0"])[0])
            except ValueError:
                return self._tra(400, {"loi": "since phải là số nguyên"})
            if tu_so < 0:
                return self._tra(400, {"loi": "since phải không âm"})
            su_kien = [e.to_dict() for e in self.server.su_kien
                       if e.so_thu_tu > tu_so and (e.ma_du_an == "GLOBAL"
                       or ((da := ql.tim_du_an_theo_ma(e.ma_du_an))
                           and ql.kiem_tra_quyen_du_an(da)))]
            thieu = (bool(self.server.su_kien and tu_so < self.server.su_kien[0].so_thu_tu - 1)
                     or ("server_id" in tham_so and tham_so["server_id"][0] != self.server.ma_may_chu))
            return self._tra(200, {"server_id": self.server.ma_may_chu,
                                   "so_thu_tu": self.server.so_thu_tu,
                                   "can_tai_lai": thieu, "su_kien": su_kien})
        if duong_dan == "/api/v1/projects":
            du_an = [da.to_dict() for da in ql.lay_danh_sach_du_an()
                     if ql.kiem_tra_quyen_du_an(da)]
            return self._tra(200, {"du_an": du_an})
        if duong_dan == "/api/v1/users":
            nguoi_dung = [{"ten_dang_nhap": u.ten_dang_nhap, "ho_ten": u.ho_ten,
                           "vai_tro": u.vai_tro} for u in ql.lay_danh_sach_nguoi_dung()]
            return self._tra(200, {"nguoi_dung": nguoi_dung})
        if duong_dan.startswith("/api/v1/projects/"):
            phan = duong_dan.split("/")
            ma = phan[4] if len(phan) >= 5 else ""
            if not MA_DU_AN.fullmatch(ma):
                return self._tra(404, {"loi": "Không tìm thấy dự án"})
            da = ql.tim_du_an_theo_ma(ma)
            if da is None or not ql.kiem_tra_quyen_du_an(da):
                return self._tra(404, {"loi": "Không tìm thấy dự án"})
            if len(phan) == 5:
                return self._tra(200, {"du_an": da.to_dict()})
            if len(phan) == 6 and phan[5] == "tasks":
                return self._tra(200, {"cong_viec": [cv.to_dict() for cv in da.danh_sach_cong_viec]})
        return self._tra(404, {"loi": "Endpoint không tồn tại"})

    def do_POST(self):
        duong_dan = urlsplit(self.path).path
        phan = duong_dan.split("/")
        la_lenh_du_an = len(phan) in (6, 8) and phan[:4] == ["", "api", "v1", "projects"]
        if duong_dan not in ("/api/v1/login", "/api/v1/register", "/api/v1/projects", "/api/v1/users", "/api/v1/rpc") and not la_lenh_du_an:
            return self._tra(404, {"loi": "Endpoint không tồn tại"})
        try:
            du_lieu = self._doc_body()
        except (ValueError, UnicodeDecodeError) as loi:
            return self._tra(400, {"loi": str(loi)})
        if duong_dan == "/api/v1/login":
            ip, ten = self.client_address[0], du_lieu.get("ten_dang_nhap")
            cho = self.server.giay_con_khoa_dang_nhap(ip, ten)
            if cho > 0:  # đang bị khóa: không kiểm tra mật khẩu, kể cả khi mật khẩu đúng
                return self._tra(429, {"loi": f"Đăng nhập sai quá nhiều lần. Thử lại sau {cho} giây",
                                       "ma_loi": "TOO_MANY_ATTEMPTS", "thu_lai_sau_giay": cho},
                                 {"Retry-After": cho})
            try:
                ql = self.server.tao_quan_ly()
                nguoi = ql.dang_nhap(ten, du_lieu.get("mat_khau"))
            except (KanbanException, TypeError, ValueError):
                self.server.ghi_dang_nhap_sai(ip, ten)
                return self._tra(401, {"loi": "Tài khoản hoặc mật khẩu không đúng"})
            self.server.xoa_dang_nhap_sai(ip, ten)
            token = secrets.token_urlsafe(32)
            self.server.phien[token] = (nguoi.ten_dang_nhap, time.time() + THOI_HAN_PHIEN)
            return self._tra(200, {"token": token, "vai_tro": nguoi.vai_tro,
                                   "het_han_sau_giay": THOI_HAN_PHIEN})
        if duong_dan == "/api/v1/register":
            if set(du_lieu) != {"ten_dang_nhap", "mat_khau", "ho_ten", "email"}:
                return self._tra(400, {"loi": "Thiếu thông tin đăng ký"})
            try:
                ql = self.server.tao_quan_ly()
                nd = ql.dang_ky(**du_lieu)
            except KanbanException as loi:
                return self._tra_loi_nghiep_vu(loi)
            except (TypeError, ValueError) as loi:
                return self._tra(400, {"loi": str(loi)})
            self.server.ghi_su_kien("GLOBAL", "thanh_vien", "tao", nd.ten_dang_nhap)
            return self._tra(201, {"ten_dang_nhap": nd.ten_dang_nhap})
        ql = self._xac_thuc()
        if ql is None:
            return self._tra(401, {"loi": "Chưa đăng nhập hoặc phiên đã hết hạn"})
        if duong_dan == "/api/v1/rpc":
            from services.lan_rpc import LENH_CHI_ADMIN, LENH_HOP_LE, giai_ma, ma_hoa_ket_qua
            if set(du_lieu) != {"lenh", "args", "kwargs", "base_revision"}:
                return self._tra(400, {"loi": "Cấu trúc lệnh không hợp lệ"})
            ten = du_lieu["lenh"]
            if not isinstance(ten, str) or ten not in LENH_HOP_LE:
                return self._tra(400, {"loi": "Lệnh không được phép"})
            if ten in LENH_CHI_ADMIN and ql.nguoi_dung_hien_tai.vai_tro != "quan_tri":
                return self._tra(403, {"loi": "Chỉ quản trị viên được thực hiện lệnh này"})
            if type(du_lieu["base_revision"]) is not int or du_lieu["base_revision"] != self.server.so_thu_tu:
                return self._tra(409, {"loi": "Dữ liệu đã thay đổi trên máy khác. Hãy tải lại trước khi lưu."})
            if not isinstance(du_lieu["args"], list) or not isinstance(du_lieu["kwargs"], dict):
                return self._tra(400, {"loi": "Tham số lệnh không hợp lệ"})
            try:
                args = giai_ma(du_lieu["args"], ql)
                kwargs = giai_ma(du_lieu["kwargs"], ql)
                ket_qua = getattr(ql, ten)(*args, **kwargs)
                ket_qua = ma_hoa_ket_qua(ket_qua)
            except KanbanException as loi:
                return self._tra_loi_nghiep_vu(loi)
            except (TypeError, ValueError, KeyError) as loi:
                return self._tra(400, {"loi": str(loi)})
            du_an = next((arg for arg in args if hasattr(arg, "ma_du_an")), None)
            ma = du_an.ma_du_an if du_an is not None else "GLOBAL"
            loai = ("thong_bao" if "ThongBao" in ten else "thanh_vien" if
                    any(x in ten for x in ("thanh_vien", "truong_nhom", "tai_khoan", "nhom")) else
                    "du_an" if "du_an" in ten.lower() else "cong_viec")
            self.server.ghi_su_kien(ma, loai, "cap_nhat", "ALL")
            return self._tra(200, {"ket_qua": ket_qua})
        if duong_dan == "/api/v1/users":
            if ql.nguoi_dung_hien_tai.vai_tro != "quan_tri":
                return self._tra(403, {"loi": "Chỉ quản trị viên được tạo tài khoản"})
            if set(du_lieu) != {"ten_dang_nhap", "mat_khau", "ho_ten", "email"}:
                return self._tra(400, {"loi": "Thiếu thông tin tài khoản"})
            try:
                nd = ql.dang_ky(**du_lieu)
            except (KanbanException, TypeError, ValueError) as loi:
                return self._tra(400, {"loi": str(loi)})
            return self._tra(201, {"nguoi_dung": {"ten_dang_nhap": nd.ten_dang_nhap,
                                                   "ho_ten": nd.ho_ten, "vai_tro": nd.vai_tro}})
        if la_lenh_du_an:
            ma = phan[4]
            da = ql.tim_du_an_theo_ma(ma) if MA_DU_AN.fullmatch(ma) else None
            if da is None or not ql.kiem_tra_quyen_du_an(da):
                return self._tra(404, {"loi": "Không tìm thấy dự án"})
            try:
                if len(phan) == 6 and phan[5] == "tasks":
                    if set(du_lieu) != {"du_lieu", "la_cong_viec_khan"} or not isinstance(du_lieu["du_lieu"], dict):
                        return self._tra(400, {"loi": "Dữ liệu công việc không hợp lệ"})
                    cv = ql.tao_cong_viec(da, du_lieu["du_lieu"], du_lieu["la_cong_viec_khan"] is True)
                    self.server.ghi_su_kien(ma, "cong_viec", "tao", cv.ma_cong_viec)
                    return self._tra(201, {"cong_viec": cv.to_dict()})
                if len(phan) == 6 and phan[5] == "members":
                    if set(du_lieu) != {"ten_dang_nhap"}:
                        return self._tra(400, {"loi": "Cần ten_dang_nhap"})
                    ql.them_thanh_vien_du_an(da, du_lieu["ten_dang_nhap"])
                    self.server.ghi_su_kien(ma, "thanh_vien", "cap_nhat", du_lieu["ten_dang_nhap"])
                    return self._tra(200, {"du_an": da.to_dict()})
                if len(phan) == 8 and phan[5] == "tasks" and phan[7] == "status":
                    if set(du_lieu) != {"trang_thai"}:
                        return self._tra(400, {"loi": "Cần trang_thai"})
                    cv = da.tim_cong_viec_theo_ma(phan[6])
                    if cv is None:
                        return self._tra(404, {"loi": "Không tìm thấy công việc"})
                    ql.chuyen_trang_thai(da, cv.ma_cong_viec, du_lieu["trang_thai"])
                    self.server.ghi_su_kien(ma, "cong_viec", "cap_nhat", cv.ma_cong_viec)
                    return self._tra(200, {"cong_viec": cv.to_dict()})
            except (KanbanException, TypeError, ValueError) as loi:
                return self._tra(400, {"loi": str(loi)})
            return self._tra(404, {"loi": "Endpoint không tồn tại"})
        if ql.nguoi_dung_hien_tai.vai_tro != "quan_tri":
            return self._tra(403, {"loi": "Chỉ quản trị viên được tạo dự án"})
        if set(du_lieu) != {"ma_du_an", "ten_du_an"}:
            return self._tra(400, {"loi": "Cần ma_du_an và ten_du_an"})
        try:
            da = ql.tao_du_an(du_lieu["ma_du_an"], du_lieu["ten_du_an"])
        except (KanbanException, TypeError, ValueError) as loi:
            return self._tra(400, {"loi": str(loi)})
        self.server.ghi_su_kien(da.ma_du_an, "du_an", "tao", da.ma_du_an)
        return self._tra(201, {"du_an": da.to_dict()})


def main():
    parser = argparse.ArgumentParser(description="Máy chủ dữ liệu Kanban trong LAN")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--ws-port", type=int, default=8767)
    parser.add_argument("--data-dir", required=True, help="Thư mục dữ liệu chung trên máy chủ")
    args = parser.parse_args()
    with MayChuKanban((args.host, args.port), args.data_dir) as may_chu:
        may_chu.bat_dau_websocket(args.host, args.ws_port)
        print(f"Kanban API: http://{args.host}:{may_chu.server_port}")
        print(f"Kanban WebSocket: ws://{args.host}:{may_chu.ws_port}")
        try:
            may_chu.serve_forever()
        finally:
            may_chu.dung_websocket()


if __name__ == "__main__":
    main()
