"""Facade tương thích giao diện desktop, chuyển mọi lệnh ghi được hỗ trợ lên server LAN."""

import os
import asyncio
import queue
import threading

from exceptions import (
    DuLieuKhongHopLeError, KhongCoQuyenError, LoiLuuTruError,
    XacThucThatBaiError, XungDotDuLieuError,
)
from models.BinhLuan import BinhLuan
from models.CongViec import CongViec
from models.DuAn import DuAn
from models.NguoiDung import NguoiDung
from services.BoLuuTru.BoLuuTruBase import BoLuuTruBase
from services.QuanLyKaban import QuanLyKanban
from services.lan_client import LanClient, LoiLan
from services.lan_rpc import LENH_HOP_LE, ma_hoa


class BoLuuTruLan(BoLuuTruBase):
    """Cache đọc cho UI. Dữ liệu nghiệp vụ không bao giờ ghi xuống máy client."""

    ten_file_du_an = "du_an.json"
    ten_file_du_lieu_moc = "du_lieu_moc.json"

    def __init__(self):
        self.snapshot = {"du_an": [], "nguoi_dung": [], "nhat_ky": [], "thong_bao": []}
        self.khac = {}

    def doc_json(self, ten_file):
        ten = os.path.basename(ten_file)
        if ten == "du_an.json":
            return self.snapshot["du_an"]
        if ten == "du_lieu_moc.json":
            return {"thanh_vien": self.snapshot["nguoi_dung"]}
        if ten == "thong_bao.json":
            return self.snapshot["thong_bao"]
        if ten == "nhat_ky.json":
            return self.snapshot["nhat_ky"]
        return self.khac.get(ten, [])

    def ghi_json(self, ten_file, du_lieu):
        ten = os.path.basename(ten_file)
        if ten in {"du_an.json", "du_lieu_moc.json", "thong_bao.json", "nhat_ky.json"}:
            raise LoiLuuTruError("Chế độ LAN chỉ cho phép server ghi dữ liệu nghiệp vụ")
        self.khac[ten] = du_lieu  # cache dữ liệu API công khai của máy client
        return True

    def sao_luu(self, ten_file):
        return None

    def ghi_nhat_ky(self, du_lieu_log):
        raise LoiLuuTruError("Nhật ký LAN chỉ được ghi từ server")

    def doc_nhat_ky(self):
        return list(self.snapshot["nhat_ky"])

    def doc_danh_sach_thanh_vien(self):
        # UI cần object đa hình để ẩn/hiện nút theo vai trò. Hash thật không rời server.
        return [NguoiDung.from_dict(dict(muc, mat_khau="lan-ui-placeholder"))
                for muc in self.snapshot["nguoi_dung"]]

    def ghi_danh_sach_thanh_vien(self, danh_sach):
        raise LoiLuuTruError("Chế độ LAN chỉ cho phép server ghi tài khoản")


class QuanLyKanbanLan(QuanLyKanban):
    """Giao diện gọi cùng tên hàm như trước, server là nơi thực thi lệnh ghi."""

    def __init__(self, base_url, ws_url=None):
        self._dang_khoi_tao = True
        self.lan_client = LanClient(base_url)
        self.ws_url = ws_url
        self._luu_tru_lan = BoLuuTruLan()
        self.hang_doi_su_kien = queue.Queue()
        self._lan_dung = threading.Event()
        self._lan_luong = None
        self._lan_loop = None
        self._lan_task = None
        super().__init__(self._luu_tru_lan)
        self._dang_khoi_tao = False

    def __getattribute__(self, ten):
        if ten in LENH_HOP_LE and not object.__getattribute__(self, "_dang_khoi_tao"):
            return lambda *args, **kwargs: self._goi_lenh(ten, args, kwargs)
        return super().__getattribute__(ten)

    def dang_nhap(self, ten_dang_nhap, mat_khau):
        self.dang_xuat()
        try:
            self.lan_client.dang_nhap(ten_dang_nhap, mat_khau)
            self.tai_lai_tu_server()
        except LoiLan as loi:
            self._bao_loi(loi)
        return self.nguoi_dung_hien_tai

    def dang_ky(self, ten_dang_nhap, mat_khau, ho_ten="", email=""):
        try:
            self.lan_client.dang_ky(ten_dang_nhap, mat_khau, ho_ten, email)
        except LoiLan as loi:
            self._bao_loi(loi)
        return True

    def dang_xuat(self):
        self.dung_realtime()
        self.lan_client.dang_xuat()
        self.nguoi_dung_hien_tai = None
        self.du_an_service.danh_sach_du_an.clear()
        self._luu_tru_lan.snapshot = {"du_an": [], "nguoi_dung": [], "nhat_ky": [], "thong_bao": []}

    def bat_dau_realtime(self):
        if not self.ws_url or self._lan_luong and self._lan_luong.is_alive():
            return
        self._lan_dung.clear()

        async def vong_lap():
            self._lan_loop = asyncio.get_running_loop()
            self._lan_task = asyncio.current_task()
            while not self._lan_dung.is_set():
                try:
                    async for su_kien in self.lan_client.nhan_websocket(self.ws_url):
                        self.hang_doi_su_kien.put(su_kien)
                        if self._lan_dung.is_set():
                            break
                except asyncio.CancelledError:
                    break
                except Exception:
                    self.hang_doi_su_kien.put("ket_noi_lai")
                    await asyncio.sleep(2)

        self._lan_luong = threading.Thread(target=lambda: asyncio.run(vong_lap()),
                                           name="KanbanLanEvents", daemon=True)
        self._lan_luong.start()

    def dung_realtime(self):
        self._lan_dung.set()
        if self._lan_loop and self._lan_loop.is_running() and self._lan_task:
            self._lan_loop.call_soon_threadsafe(self._lan_task.cancel)
        if self._lan_luong:
            self._lan_luong.join(timeout=2)
        self._lan_luong = None

    @staticmethod
    def _bao_loi(loi):
        if loi.ma_http in (401, 429):  # 429: đăng nhập sai quá nhiều lần, bị khóa tạm
            raise XacThucThatBaiError(str(loi)) from loi
        if loi.ma_http == 403:
            raise KhongCoQuyenError(str(loi)) from loi
        if loi.ma_http == 409:
            raise XungDotDuLieuError(str(loi)) from loi
        if loi.ma_http == 0 or loi.ma_http >= 500:
            raise LoiLuuTruError(str(loi)) from loi
        raise DuLieuKhongHopLeError(str(loi)) from loi

    def tai_lai_tu_server(self):
        try:
            snap = self.lan_client.lay_snapshot()
        except LoiLan as loi:
            self._bao_loi(loi)
        self._luu_tru_lan.snapshot = snap
        cu = {da.ma_du_an: da for da in self.du_an_service.danh_sach_du_an}
        danh_sach = []
        for item in snap["du_an"]:
            moi = DuAn.from_dict(item)
            da = cu.get(moi.ma_du_an)
            if da is None:
                danh_sach.append(moi)
                continue
            viec_cu = {cv.ma_cong_viec: cv for cv in da.danh_sach_cong_viec}
            for i, cv_moi in enumerate(moi.danh_sach_cong_viec):
                cv = viec_cu.get(cv_moi.ma_cong_viec)
                if cv is not None and type(cv) is type(cv_moi):
                    cv.__dict__.update(cv_moi.__dict__)
                    moi.danh_sach_cong_viec[i] = cv
            da.__dict__.update(moi.__dict__)
            danh_sach.append(da)
        self.du_an_service.danh_sach_du_an[:] = danh_sach
        nguoi = next((nd for nd in self.lay_danh_sach_nguoi_dung()
                      if nd.ten_dang_nhap == snap["nguoi_hien_tai"]), None)
        self.nguoi_dung_hien_tai = nguoi
        return snap

    def _goi_lenh(self, ten, args, kwargs):
        if not self.lan_client.token:
            raise KhongCoQuyenError("Bạn chưa đăng nhập vào server")
        try:
            ket_qua = self.lan_client.goi_lenh(ten, ma_hoa(args), ma_hoa(kwargs))
        except LoiLan as loi:
            if loi.ma_http == 409:
                self.tai_lai_tu_server()
            self._bao_loi(loi)
        self.tai_lai_tu_server()
        return self._giai_ma_ket_qua(ket_qua)

    def luu_thu_tu_cong_viec(self, du_an):
        return self._goi_lenh("LuuThuTuCongViec", (du_an,
                               [cv.ma_cong_viec for cv in du_an.danh_sach_cong_viec]), {})

    def _giai_ma_ket_qua(self, ket_qua):
        if isinstance(ket_qua, list):
            return [self._giai_ma_ket_qua(muc) for muc in ket_qua]
        if isinstance(ket_qua, dict):
            loai = ket_qua.get("$loai")
            if loai == "du_an":
                ma = ket_qua["du_lieu"]["MaDuAn"]
                return self.tim_du_an_theo_ma(ma) or DuAn.from_dict(ket_qua["du_lieu"])
            if loai == "cong_viec":
                return CongViec.from_dict(ket_qua["du_lieu"])
            if loai == "binh_luan":
                return BinhLuan.from_dict(ket_qua["du_lieu"])
            if loai == "nguoi_dung":
                ma = ket_qua["du_lieu"]["ten_dang_nhap"]
                return next((nd for nd in self.lay_danh_sach_nguoi_dung()
                             if nd.ten_dang_nhap == ma), None)
            return {k: self._giai_ma_ket_qua(v) for k, v in ket_qua.items()}
        return ket_qua
