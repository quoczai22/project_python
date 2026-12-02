import os
import tempfile
import unittest
from datetime import date
from unittest import mock

from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError, LoiLuuTruError
from models.DuAn import DuAn
from services.QuanLyKaban import QuanLyKanban


class TestModelThoiGianDuAn(unittest.TestCase):
    def test_mac_dinh_bat_dau_bang_ngay_tao_va_chua_dat_han(self):
        da = DuAn("DA-001", "Dự án", ngay_tao="2026-10-07")
        self.assertEqual(da.ngay_bat_dau, "2026-10-07")
        self.assertEqual(da.han_ket_thuc, "")
        self.assertIsNone(da.so_ngay_con_lai())

    def test_han_truoc_ngay_bat_dau_bi_chan(self):
        with self.assertRaises(DuLieuKhongHopLeError):
            DuAn("DA-001", "Dự án", ngay_bat_dau="2026-12-10", han_ket_thuc="2026-12-01")
        da = DuAn("DA-001", "Dự án", ngay_bat_dau="2026-12-01", han_ket_thuc="2026-12-31")
        with self.assertRaises(DuLieuKhongHopLeError):
            da.dat_thoi_gian("2026-12-01", "2026-11-30")
        self.assertEqual((da.ngay_bat_dau, da.han_ket_thuc), ("2026-12-01", "2026-12-31"))

    def test_ngay_sai_dinh_dang_hoac_khong_co_trong_lich(self):
        for bat_dau, han in (("01/12/2026", ""), ("2026-02-30", ""), ("2026-12-01", "31-12-2026")):
            with self.assertRaises(DuLieuKhongHopLeError):
                DuAn("DA-001", "Dự án", ngay_bat_dau=bat_dau, han_ket_thuc=han)

    def test_so_ngay_con_lai(self):
        da = DuAn("DA-001", "Dự án", ngay_bat_dau="2026-12-01", han_ket_thuc="2026-12-10")
        self.assertEqual(da.so_ngay_con_lai(date(2026, 12, 2)), 8)
        self.assertEqual(da.so_ngay_con_lai(date(2026, 12, 10)), 0)
        self.assertEqual(da.so_ngay_con_lai(date(2026, 12, 12)), -2)

    def test_to_dict_from_dict_va_du_lieu_cu_khong_co_truong_moi(self):
        da = DuAn("DA-001", "Dự án", ngay_tao="2026-10-07",
                  ngay_bat_dau="2026-10-10", han_ket_thuc="2026-12-31")
        d = da.to_dict()
        self.assertEqual((d["NgayBatDau"], d["HanKetThuc"]), ("2026-10-10", "2026-12-31"))
        da2 = DuAn.from_dict(d)
        self.assertEqual((da2.ngay_bat_dau, da2.han_ket_thuc), ("2026-10-10", "2026-12-31"))
        del d["NgayBatDau"], d["HanKetThuc"]
        cu = DuAn.from_dict(d)
        self.assertEqual((cu.ngay_bat_dau, cu.han_ket_thuc), ("2026-10-07", ""))


class TestDichVuThoiGianDuAn(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ql = self.TaoQuanLy()
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.tmp.name, "nhat_ky.json")
        self.ql.dang_ky("worker", "123456", "Worker", "worker@test.vn")
        self.ql.dang_nhap("admin", "123456")

    def TaoQuanLy(self):
        return QuanLyKanban(os.path.join(self.tmp.name, "du_an.json"),
                            os.path.join(self.tmp.name, "users.json"))

    def test_tao_du_an_kem_thoi_gian_va_nap_lai(self):
        self.ql.tao_du_an("DA-990", "Có hạn", ngay_bat_dau="2026-12-01", han_ket_thuc="2027-01-15")
        da = self.TaoQuanLy().tim_du_an_theo_ma("DA-990")
        self.assertEqual((da.ngay_bat_dau, da.han_ket_thuc), ("2026-12-01", "2027-01-15"))

    def test_tao_du_an_han_sai_thi_khong_them_du_an(self):
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.tao_du_an("DA-991", "Sai hạn", ngay_bat_dau="2026-12-10", han_ket_thuc="2026-12-01")
        self.assertIsNone(self.ql.tim_du_an_theo_ma("DA-991"))

    def test_admin_sua_thoi_gian_duoc_luu_va_ghi_nhat_ky(self):
        da = self.ql.tao_du_an("DA-992", "Sửa hạn")
        self.ql.cap_nhat_thoi_gian_du_an(da, "2026-12-05", "2026-12-20")
        da2 = self.TaoQuanLy().tim_du_an_theo_ma("DA-992")
        self.assertEqual((da2.ngay_bat_dau, da2.han_ket_thuc), ("2026-12-05", "2026-12-20"))
        self.assertTrue(any(m.get("hanh_dong") == "sua_thoi_gian_du_an"
                            for m in self.ql.bo_luu_tru.doc_nhat_ky()))

    def test_khong_phai_admin_khong_sua_duoc(self):
        da = self.ql.tao_du_an("DA-993", "Quyền")
        self.ql.them_thanh_vien_du_an(da, "worker")
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.cap_nhat_thoi_gian_du_an(da, "2026-12-05", "2026-12-20")
        self.assertEqual(da.han_ket_thuc, "")

    def test_du_an_luu_tru_chi_doc(self):
        da = self.ql.tao_du_an("DA-994", "Lưu trữ")
        self.ql.LuuTruDuAn("DA-994")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.cap_nhat_thoi_gian_du_an(da, "2026-12-05", "2026-12-20")

    def test_loi_luu_thi_rollback(self):
        da = self.ql.tao_du_an("DA-995", "Rollback", ngay_bat_dau="2026-12-01", han_ket_thuc="2026-12-31")
        with mock.patch.object(self.ql.du_an_service, "luu_du_lieu", side_effect=OSError("disk full")):
            with self.assertRaises(LoiLuuTruError):
                self.ql.cap_nhat_thoi_gian_du_an(da, "2026-12-05", "2027-02-01")
        self.assertEqual((da.ngay_bat_dau, da.han_ket_thuc), ("2026-12-01", "2026-12-31"))


if __name__ == "__main__":
    unittest.main()
