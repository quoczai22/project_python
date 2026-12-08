import os
import tempfile
import unittest
from datetime import date, timedelta

from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError
from services.QuanLyKaban import QuanLyKanban
from ui.components.workflow_tabs import xac_dinh_loai_yeu_cau


class TestSuaLoiQuyTrinh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.ql = QuanLyKanban(os.path.join(d, "du_an.json"), os.path.join(d, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(d, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(d, "v.jsonl")
        self.ql.dang_ky("lead", "123456", "Leader", "lead@test.vn")
        self.ql.dang_ky("worker", "123456", "Worker", "worker@test.vn")
        self.ql.dang_nhap("admin", "123456")
        hom_nay = date.today()
        self.han_da = hom_nay + timedelta(days=10)
        self.da = self.ql.tao_du_an("DA-999", "Dự án", None, (hom_nay - timedelta(days=30)).isoformat(),
                                    self.han_da.isoformat())
        for u in ("lead", "worker"):
            self.ql.them_thanh_vien_du_an(self.da, u)
        self.ql.cap_quyen_truong_nhom(self.da, "lead")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker")
        self.cv = self.ql.tao_cong_viec(self.da, {
            "ma_cong_viec": "CV-001", "tieu_de": "Việc", "nguoi_phu_trach": "worker",
            "ngay_bat_dau": (hom_nay - timedelta(days=20)).isoformat(),
            "ngay_ket_thuc": (hom_nay - timedelta(days=1)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"})

    def test_gia_han_khong_vuot_han_du_an(self):
        self.ql.dang_nhap("worker", "123456")
        qua = (self.han_da + timedelta(days=1)).isoformat()
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.yeu_cau_gia_han(self.da, "CV-001", qua, "Cần thêm")
        self.ql.yeu_cau_gia_han(self.da, "CV-001", self.han_da.isoformat(), "Cần thêm")

    def test_duyet_gia_han_chan_khi_han_du_an_bi_rut_ngan(self):
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_gia_han(self.da, "CV-001", self.han_da.isoformat(), "Cần thêm")
        self.ql.dang_nhap("admin", "123456")
        self.da.dat_thoi_gian(self.da.ngay_bat_dau, (date.today() + timedelta(days=3)).isoformat())
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.duyet_gia_han(self.da, "CV-001")

    def test_gia_han_bi_tu_choi_van_con_va_gui_lai_duoc(self):
        han = (date.today() + timedelta(days=5)).isoformat()
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_gia_han(self.da, "CV-001", han, "Cần thêm")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_gia_han(self.da, "CV-001", False)
        self.assertIsNone(self.cv.yeu_cau_gia_han)
        self.assertEqual(xac_dinh_loai_yeu_cau(self.cv), "tu_choi")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.gui_lai_cong_viec(self.da, "CV-001")
        self.ql.dang_nhap("worker", "123456")
        self.ql.gui_lai_cong_viec(self.da, "CV-001")
        self.assertEqual(self.cv.yeu_cau_gia_han["han_moi"], han)
        self.assertIsNone(self.cv.yeu_cau_bi_tu_choi)
        self.assertEqual(xac_dinh_loai_yeu_cau(self.cv), "gia_han")

    def test_mo_lai_bi_tu_choi_gui_lai_duoc(self):
        self.cv.trang_thai = "Hoàn thành"
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_mo_lai(self.da, "CV-001", "Sửa lại")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_mo_lai(self.da, "CV-001", False)
        self.assertEqual(xac_dinh_loai_yeu_cau(self.cv), "tu_choi")
        self.ql.dang_nhap("worker", "123456")
        self.ql.gui_lai_cong_viec(self.da, "CV-001")
        self.assertEqual(self.cv.yeu_cau_mo_lai["ly_do"], "Sửa lại")
        self.assertEqual(xac_dinh_loai_yeu_cau(self.cv), "mo_lai")

    def test_yeu_cau_sua_thong_tin_bao_admin_va_ket_qua_bao_nguoi_gui(self):
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_sua_thong_tin("Worker Moi", "moi@test.vn")
        self.ql.dang_nhap("admin", "123456")
        tb = self.ql.LayThongBaoCuaToi(chiChuaDoc=True)
        self.assertTrue(any(t["Loai"] == "sua_thong_tin" and "worker" in t["NoiDung"] for t in tb))
        self.ql.duyet_sua_thong_tin("worker", False, "Sai thông tin")
        self.ql.dang_nhap("worker", "123456")
        self.assertTrue(any("bị từ chối" in t["NoiDung"] for t in self.ql.LayThongBaoCuaToi()))

    def test_tao_ban_sao_luu_ngay(self):
        ds = self.ql.tao_ban_sao_luu()
        self.assertTrue(ds and all(os.path.isfile(p) for p in ds))


if __name__ == "__main__":
    unittest.main()
