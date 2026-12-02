"""Client HTTP cho API Kanban LAN. Không lưu bản sao JSON trên máy người dùng."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen


class LoiLan(Exception):
    def __init__(self, ma_http, thong_diep):
        super().__init__(thong_diep)
        self.ma_http = ma_http


class LanClient:
    def __init__(self, base_url, timeout=5):
        parsed = urlsplit(base_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.path not in ("", "/"):
            raise ValueError("Địa chỉ server phải có dạng http://IP:8766")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.token = None
        self.server_id = None
        self.so_thu_tu = 0
        self.snapshot_revision = 0

    def _goi(self, duong_dan, du_lieu=None):
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if du_lieu is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
        request = Request(self.base_url + duong_dan,
                          data=json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
                          if du_lieu is not None else None, headers=headers)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.load(response)
        except HTTPError as loi:
            with loi:
                try:
                    noi_dung = json.load(loi)
                except ValueError:
                    noi_dung = {}
            raise LoiLan(loi.code, noi_dung.get("loi", "Server từ chối yêu cầu")) from loi
        except (URLError, TimeoutError, OSError) as loi:
            raise LoiLan(0, f"Không kết nối được server: {loi}") from loi

    def kiem_tra(self):
        return self._goi("/health")

    def dang_nhap(self, ten_dang_nhap, mat_khau):
        self.token = None
        ket_qua = self._goi("/api/v1/login", {"ten_dang_nhap": ten_dang_nhap, "mat_khau": mat_khau})
        self.token = ket_qua["token"]
        self.server_id = None
        self.so_thu_tu = 0
        return ket_qua

    def dang_xuat(self):
        self.token = None

    def dang_ky(self, ten_dang_nhap, mat_khau, ho_ten="", email=""):
        return self._goi("/api/v1/register", {"ten_dang_nhap": ten_dang_nhap,
                                              "mat_khau": mat_khau, "ho_ten": ho_ten, "email": email})

    def lay_snapshot(self):
        snap = self._goi("/api/v1/snapshot")
        self.snapshot_revision = snap["so_thu_tu"]
        return snap

    def goi_lenh(self, ten, args, kwargs):
        return self._goi("/api/v1/rpc", {"lenh": ten, "args": args, "kwargs": kwargs,
                                          "base_revision": self.snapshot_revision})["ket_qua"]

    def lay_du_an(self, ma_du_an=None):
        if ma_du_an is None:
            return self._goi("/api/v1/projects")["du_an"]
        return self._goi("/api/v1/projects/" + quote(ma_du_an, safe=""))["du_an"]

    def tao_du_an(self, ma_du_an, ten_du_an):
        return self._goi("/api/v1/projects", {"ma_du_an": ma_du_an, "ten_du_an": ten_du_an})["du_an"]

    def lay_nguoi_dung(self):
        return self._goi("/api/v1/users")["nguoi_dung"]

    def tao_tai_khoan(self, ten_dang_nhap, mat_khau, ho_ten, email=""):
        return self._goi("/api/v1/users", {"ten_dang_nhap": ten_dang_nhap, "mat_khau": mat_khau,
                                           "ho_ten": ho_ten, "email": email})["nguoi_dung"]

    def them_thanh_vien(self, ma_du_an, ten_dang_nhap):
        return self._goi("/api/v1/projects/" + quote(ma_du_an, safe="") + "/members",
                         {"ten_dang_nhap": ten_dang_nhap})["du_an"]

    def lay_cong_viec(self, ma_du_an):
        return self._goi("/api/v1/projects/" + quote(ma_du_an, safe="") + "/tasks")["cong_viec"]

    def tao_cong_viec(self, ma_du_an, du_lieu, la_cong_viec_khan=False):
        return self._goi("/api/v1/projects/" + quote(ma_du_an, safe="") + "/tasks",
                         {"du_lieu": du_lieu, "la_cong_viec_khan": bool(la_cong_viec_khan)})["cong_viec"]

    def chuyen_trang_thai(self, ma_du_an, ma_cong_viec, trang_thai):
        return self._goi("/api/v1/projects/" + quote(ma_du_an, safe="") + "/tasks/"
                         + quote(ma_cong_viec, safe="") + "/status", {"trang_thai": trang_thai})["cong_viec"]

    def lay_su_kien(self):
        tham_so = {"since": self.so_thu_tu}
        if self.server_id:
            tham_so["server_id"] = self.server_id
        ket_qua = self._goi("/api/v1/events?" + urlencode(tham_so))
        self.server_id = ket_qua["server_id"]
        self.so_thu_tu = ket_qua["so_thu_tu"]
        return ket_qua

    async def nhan_websocket(self, ws_url):
        """Async iterator sự kiện. Gọi lay_du_an() khi có sự kiện hoặc bị đứt kết nối."""
        from websockets.asyncio.client import connect
        from services.dong_bo_protocol import SuKienDongBo

        if not self.token:
            raise LoiLan(401, "Cần đăng nhập trước khi mở WebSocket")
        if not ws_url.startswith(("ws://", "wss://")):
            raise ValueError("Địa chỉ WebSocket phải bắt đầu bằng ws:// hoặc wss://")
        async with connect(ws_url, open_timeout=self.timeout) as ws:
            await ws.send(json.dumps({"token": self.token}))
            san_sang = json.loads(await ws.recv())
            if san_sang.get("loai") != "san_sang":
                raise LoiLan(401, "WebSocket từ chối phiên")
            if self.server_id is not None and san_sang["server_id"] != self.server_id:
                self.so_thu_tu = 0
            self.server_id = san_sang["server_id"]
            async for tho in ws:
                su_kien = SuKienDongBo.giai_ma(tho)
                if su_kien.so_thu_tu > self.so_thu_tu:
                    self.so_thu_tu = su_kien.so_thu_tu
                    yield su_kien
