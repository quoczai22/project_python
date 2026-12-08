import json
import os
import tempfile
import threading
import unittest
from datetime import date, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import config
from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError
from lan_server import MayChuKanban
from services.BoLuuTru.BoLuuTruMock import BoLuuTruMock
from services.QuanLyKaban import QuanLyKanban


def iso(n):
    return (date.today() + timedelta(days=n)).isoformat()


class TestKhoaDangNhapLan(unittest.TestCase):
    """Server LAN khóa tạm sau nhiều lần đăng nhập sai (chống dò mật khẩu)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        with open(os.path.join(d, "du_an.json"), "w", encoding="utf-8") as f:
            json.dump([], f)
        BoLuuTruMock(os.path.join(d, "du_an.json"), os.path.join(d, "du_lieu_moc.json")).doc_danh_sach_thanh_vien()
        self.server = MayChuKanban(("127.0.0.1", 0), d)
        self.bay_gio = 1000.0
        self.server.dong_ho = lambda: self.bay_gio
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def goi(self, path, body, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = Request(self.url + path, data=json.dumps(body).encode(), headers=headers)
        try:
            with urlopen(req, timeout=5) as r:
                return r.status, json.load(r), r.headers
        except HTTPError as err:
            with err:
                return err.code, json.load(err), err.headers

    def dang_nhap(self, ten, mat_khau):
        return self.goi("/api/v1/login", {"ten_dang_nhap": ten, "mat_khau": mat_khau})

    def sai(self, so_lan, ten="admin"):
        return [self.dang_nhap(ten, "sai-mat-khau")[0] for _ in range(so_lan)]

    def test_khoa_sau_so_lan_sai_va_chan_ca_mat_khau_dung(self):
        n = config.LAN_SO_LAN_SAI_TOI_DA
        self.assertEqual(self.sai(n), [401] * n)
        ma, kq, header = self.dang_nhap("admin", "123456")
        self.assertEqual(ma, 429)
        self.assertEqual(kq["ma_loi"], "TOO_MANY_ATTEMPTS")
        self.assertEqual(int(header["Retry-After"]), kq["thu_lai_sau_giay"])
        self.assertLessEqual(kq["thu_lai_sau_giay"], config.LAN_THOI_GIAN_KHOA_GIAY + 1)

    def test_tai_khoan_khac_khong_bi_anh_huong(self):
        self.sai(config.LAN_SO_LAN_SAI_TOI_DA, "admin")
        self.assertEqual(self.dang_nhap("admin", "123456")[0], 429)
        self.assertEqual(self.dang_nhap("khoa", "123456")[0], 200)

    def test_het_thoi_gian_khoa_dang_nhap_dung_duoc(self):
        self.sai(config.LAN_SO_LAN_SAI_TOI_DA)
        self.assertEqual(self.dang_nhap("admin", "123456")[0], 429)
        self.bay_gio += config.LAN_THOI_GIAN_KHOA_GIAY + 5
        self.assertEqual(self.dang_nhap("admin", "123456")[0], 200)

    def test_sai_roi_dung_thi_xoa_bo_dem(self):
        n = config.LAN_SO_LAN_SAI_TOI_DA
        self.sai(n - 1)
        self.assertEqual(self.dang_nhap("admin", "123456")[0], 200)
        self.assertEqual(self.sai(n - 1), [401] * (n - 1))  # chưa đủ n lần liên tiếp nên chưa khóa
        self.assertEqual(self.dang_nhap("admin", "123456")[0], 200)

    def test_cac_lan_sai_ngoai_cua_so_khong_tinh(self):
        n = config.LAN_SO_LAN_SAI_TOI_DA
        self.sai(n - 1)
        self.bay_gio += config.LAN_CUA_SO_SAI_GIAY + 1
        self.assertEqual(self.sai(n - 1), [401] * (n - 1))
        self.assertEqual(self.dang_nhap("admin", "123456")[0], 200)

    def test_quet_nhieu_ten_tu_mot_ip_bi_khoa_theo_ip(self):
        for i in range(config.LAN_SO_LAN_SAI_MOI_IP_TOI_DA):
            self.assertEqual(self.dang_nhap(f"nguoi_la_{i}", "x")[0], 401)
        self.assertEqual(self.dang_nhap("khoa", "123456")[0], 429)
        self.bay_gio += config.LAN_THOI_GIAN_KHOA_GIAY + 5
        self.assertEqual(self.dang_nhap("khoa", "123456")[0], 200)

    def test_ten_dang_nhap_khong_phai_chuoi_khong_gay_sap(self):
        for ten in (None, 123, ["a"], {"x": 1}):
            self.assertIn(self.dang_nhap(ten, "x")[0], (400, 401))
        self.assertEqual(self.dang_nhap("admin", "123456")[0], 200)

    def test_thanh_vien_goi_rpc_tao_du_an_bi_403(self):
        _, kq, _ = self.dang_nhap("khoa", "123456")
        ma, _, _ = self.goi("/api/v1/rpc", {"lenh": "tao_du_an", "args": ["DA-950", "Cam"], "kwargs": {},
                                             "base_revision": 0}, kq["token"])
        self.assertEqual(ma, 403)


class TestQuyenVaDoDai(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.ql = QuanLyKanban(os.path.join(d, "du_an.json"), os.path.join(d, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(d, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(d, "v.jsonl")
        self.ql.dang_ky("worker", "123456", "Worker", "worker@test.vn")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-001", "Dự án", None, iso(-5), iso(60))
        self.ql.them_thanh_vien_du_an(self.da, "admin")
        self.dem = 0

    def viec(self, **ghi_de):
        self.dem += 1
        du_lieu = {"ma_cong_viec": f"CV-{self.dem:03d}", "tieu_de": "Việc", "nguoi_phu_trach": "admin",
                   "ngay_bat_dau": iso(0), "ngay_ket_thuc": iso(5), "muc_uu_tien": "Thấp", "nhan": "Backend"}
        du_lieu.update(ghi_de)
        return self.ql.tao_cong_viec(self.da, du_lieu)

    # ---- quyền tạo dự án ở tầng service ----
    def test_thanh_vien_khong_tao_duoc_du_an_cuc_bo(self):
        so_du_an = len(self.ql.lay_danh_sach_du_an())
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.tao_du_an("DA-090", "Trái phép")
        self.assertEqual(len(self.ql.lay_danh_sach_du_an()), so_du_an)

    def test_chua_dang_nhap_khong_tao_duoc_du_an(self):
        self.ql.dang_xuat()
        with self.assertRaises(KhongCoQuyenError):
            self.ql.tao_du_an("DA-091", "Chưa đăng nhập")

    def test_admin_tao_du_an_duoc(self):
        self.assertEqual(self.ql.tao_du_an("DA-092", "Hợp lệ").ma_du_an, "DA-092")

    # ---- biên độ dài: N hợp lệ, N+1 bị chặn và không ghi dữ liệu ----
    def test_tieu_de_viec_bien(self):
        n = config.TIEU_DE_VIEC_TOI_DA
        self.assertEqual(len(self.viec(tieu_de="x" * n).tieu_de), n)
        truoc = len(self.da.cong_viec)
        with self.assertRaises(DuLieuKhongHopLeError):
            self.viec(tieu_de="x" * (n + 1))
        self.assertEqual(len(self.da.cong_viec), truoc)

    def test_mo_ta_viec_bien(self):
        n = config.MO_TA_VIEC_TOI_DA
        self.viec(mo_ta="x" * n)
        truoc = len(self.da.cong_viec)
        with self.assertRaises(DuLieuKhongHopLeError):
            self.viec(mo_ta="x" * (n + 1))
        self.assertEqual(len(self.da.cong_viec), truoc)

    def test_sua_viec_bien(self):
        cv = self.viec()
        self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec, {"tieu_de": "x" * config.TIEU_DE_VIEC_TOI_DA})
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec, {"tieu_de": "x" * (config.TIEU_DE_VIEC_TOI_DA + 1)})
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec, {"mo_ta": "x" * (config.MO_TA_VIEC_TOI_DA + 1)})
        self.assertEqual(len(cv.tieu_de), config.TIEU_DE_VIEC_TOI_DA)

    def test_binh_luan_bien(self):
        cv = self.viec()
        n = config.BINH_LUAN_TOI_DA
        self.ql.them_binh_luan_cong_viec(self.da, cv.ma_cong_viec, "x" * n)
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.them_binh_luan_cong_viec(self.da, cv.ma_cong_viec, "x" * (n + 1))
        self.assertEqual(len(cv.danh_sach_binh_luan), 1)

    def test_ten_du_an_bien(self):
        n = config.TEN_DU_AN_TOI_DA
        self.ql.tao_du_an("DA-100", "x" * n)
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.tao_du_an("DA-101", "x" * (n + 1))
        self.assertIsNone(self.ql.tim_du_an_theo_ma("DA-101"))

    def test_ho_ten_dang_ky_va_sua_thong_tin_bien(self):
        n = config.HO_TEN_TOI_DA
        self.ql.dang_ky("nguoi_ok", "123456", "x" * n, "ok@test.vn")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.dang_ky("nguoi_dai", "123456", "x" * (n + 1), "dai@test.vn")
        self.assertNotIn("nguoi_dai", [u.ten_dang_nhap for u in self.ql.lay_danh_sach_nguoi_dung()])
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.yeu_cau_sua_thong_tin("x" * (n + 1), "moi@test.vn")
        self.ql.yeu_cau_sua_thong_tin("x" * n, "moi@test.vn")

    def test_du_lieu_cu_qua_dai_van_nap_duoc(self):
        """Giới hạn chỉ áp khi tạo/sửa; dữ liệu cũ dài hơn vẫn nạp được và vẫn đổi được trường khác."""
        cv = self.viec()
        cv.tieu_de = "x" * (config.TIEU_DE_VIEC_TOI_DA + 50)
        self.ql.du_an_service.luu_du_lieu()
        ql2 = QuanLyKanban(self.ql.bo_luu_tru.ten_file_du_an, self.ql.bo_luu_tru.ten_file_du_lieu_moc)
        cv2 = ql2.tim_du_an_theo_ma("DA-001").tim_cong_viec_theo_ma(cv.ma_cong_viec)
        self.assertEqual(len(cv2.tieu_de), config.TIEU_DE_VIEC_TOI_DA + 50)
        ql2.dang_nhap("admin", "123456")
        ql2.cap_nhat_cong_viec(ql2.tim_du_an_theo_ma("DA-001"), cv.ma_cong_viec, {"nhan": "Lỗi"})


if __name__ == "__main__":
    unittest.main()
