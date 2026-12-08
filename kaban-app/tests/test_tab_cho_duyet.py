import os
import tempfile
import tkinter as tk
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from services.QuanLyKaban import QuanLyKanban
from ui.components.workflow_tabs import NHAN_LOAI_YEU_CAU, TabChoDuyetComponent, xac_dinh_loai_yeu_cau


def viec(trang_thai="Đang làm", duyet="da_duyet", gia_han=None, mo_lai=None):
    return SimpleNamespace(trang_thai=trang_thai, trang_thai_duyet=duyet,
                           yeu_cau_gia_han=gia_han or {}, yeu_cau_mo_lai=mo_lai or {})


class TestXacDinhLoaiYeuCau(unittest.TestCase):
    def test_kiem_tra_dang_xin_gia_han_la_cho_gia_han_khong_phai_cho_hoan_thanh(self):
        cv = viec("Kiểm tra", gia_han={"han_moi": "2026-12-20", "nguoi": "worker", "ly_do": "x"})
        self.assertEqual(xac_dinh_loai_yeu_cau(cv), "gia_han")
        self.assertEqual(NHAN_LOAI_YEU_CAU["gia_han"], "Chờ duyệt gia hạn")

    def test_thu_tu_uu_tien_va_khong_co_yeu_cau(self):
        self.assertEqual(xac_dinh_loai_yeu_cau(viec(duyet="cho_duyet", gia_han={"a": 1})), "tao")
        self.assertEqual(xac_dinh_loai_yeu_cau(viec(duyet="tu_choi")), "tu_choi")
        self.assertEqual(xac_dinh_loai_yeu_cau(viec("Hoàn thành", mo_lai={"a": 1})), "mo_lai")
        self.assertEqual(xac_dinh_loai_yeu_cau(viec("Kiểm tra")), "hoan_thanh")
        self.assertIsNone(xac_dinh_loai_yeu_cau(viec("Đang làm")))
        self.assertIsNone(xac_dinh_loai_yeu_cau(viec("Đã hủy", gia_han={"a": 1})))


class TestTabChoDuyetHaiNut(unittest.TestCase):
    """Bấm nút Duyệt / Từ chối thật trên tab và kiểm tra đúng nghiệp vụ được gọi."""

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as loi:
            self.skipTest(f"Không có màn hình để chạy Tk: {loi}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ql = QuanLyKanban(os.path.join(self.tmp.name, "du_an.json"),
                               os.path.join(self.tmp.name, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.tmp.name, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(self.tmp.name, "viec_chua_hoan_thanh.jsonl")
        self.ql.dang_ky("lead", "123456", "Leader", "lead@test.vn")
        self.ql.dang_ky("worker", "123456", "Worker", "worker@test.vn")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-998", "Tab chờ duyệt", ngay_bat_dau=(date.today() - timedelta(days=60)).isoformat(), han_ket_thuc=(date.today() + timedelta(days=60)).isoformat())
        self.ql.them_thanh_vien_du_an(self.da, "lead")
        self.ql.them_thanh_vien_du_an(self.da, "worker")
        self.ql.cap_quyen_truong_nhom(self.da, "lead")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker")
        hom_nay = date.today()
        self.cv = self.ql.tao_cong_viec(self.da, {
            "ma_cong_viec": "CV-001", "tieu_de": "Việc quá hạn", "nguoi_phu_trach": "worker",
            "ngay_bat_dau": (hom_nay - timedelta(days=10)).isoformat(),
            "ngay_ket_thuc": (hom_nay - timedelta(days=1)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"})
        self.ql.dang_nhap("worker", "123456")
        self.ql.chuyen_trang_thai(self.da, "CV-001", "Đang làm")
        self.ql.chuyen_trang_thai(self.da, "CV-001", "Kiểm tra")
        self.tab = TabChoDuyetComponent(self.root)
        self.so_lan_ve_lai = 0

    def nap_va_chon(self):
        self.tab.cap_nhat(self.ql, self.da, {}, khi_xong=self.dem_ve_lai)
        self.tab.tree.selection_set("CV-001")

    def dem_ve_lai(self):
        self.so_lan_ve_lai += 1

    def xin_gia_han(self):
        self.ql.yeu_cau_gia_han(self.da, "CV-001", (date.today() + timedelta(days=5)).isoformat(), "Cần thêm thời gian")
        self.ql.dang_nhap("lead", "123456")

    def test_nhan_hien_cho_gia_han_va_nut_duyet_chi_duyet_gia_han(self):
        self.xin_gia_han()
        self.nap_va_chon()
        self.assertEqual(self.tab.tree.set("CV-001", "loai"), "Chờ duyệt gia hạn")
        self.tab._duyet()
        self.assertFalse(self.cv.yeu_cau_gia_han)
        self.assertEqual(len(self.cv.lich_su_gia_han), 1)
        self.assertEqual(self.cv.trang_thai, "Kiểm tra")   # chưa bị duyệt hoàn thành
        self.assertEqual(self.so_lan_ve_lai, 1)

    def test_nut_tu_choi_chi_tu_choi_gia_han(self):
        self.xin_gia_han()
        self.nap_va_chon()
        self.tab._tu_choi()
        self.assertFalse(self.cv.yeu_cau_gia_han)
        self.assertEqual(self.cv.lich_su_gia_han, [])
        self.assertEqual(self.cv.trang_thai, "Kiểm tra")

    def test_khong_xin_gia_han_thi_duyet_hoan_thanh(self):
        self.ql.dang_nhap("lead", "123456")
        self.nap_va_chon()
        self.assertEqual(self.tab.tree.set("CV-001", "loai"), "Chờ duyệt hoàn thành")
        self.tab._duyet()
        self.assertEqual(self.cv.trang_thai, "Hoàn thành")


if __name__ == "__main__":
    unittest.main()
