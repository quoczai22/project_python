import os
import tempfile
import unittest
from datetime import date, timedelta

from exceptions import DuLieuKhongHopLeError
from services.QuanLyKaban import QuanLyKanban
from services.nhap_api import nhap_todos_da_chon


def iso(n):
    return (date.today() + timedelta(days=n)).isoformat()


class TestKhoangNgayViec(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.ql = QuanLyKanban(os.path.join(d, "du_an.json"), os.path.join(d, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(d, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(d, "v.jsonl")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-101", "A", None, iso(0), iso(10))
        self.ql.them_thanh_vien_du_an(self.da, "admin")

    def viec(self, ma, bat_dau, ket_thuc, da=None):
        return self.ql.tao_cong_viec(da or self.da, {
            "ma_cong_viec": ma, "tieu_de": "x", "nguoi_phu_trach": "admin",
            "ngay_bat_dau": bat_dau, "ngay_ket_thuc": ket_thuc,
            "muc_uu_tien": "Thấp", "nhan": "Backend"})

    def test_tao_viec_ngoai_khoang_bi_chan(self):
        with self.assertRaises(DuLieuKhongHopLeError):
            self.viec("CV-001", iso(1), iso(60))
        with self.assertRaises(DuLieuKhongHopLeError):
            self.viec("CV-002", iso(-30), iso(5))
        self.assertEqual(len(self.da.cong_viec), 0)
        self.viec("CV-003", iso(0), iso(10))

    def test_du_an_khong_dat_han_khong_gioi_han_phia_sau(self):
        da = self.ql.tao_du_an("DA-102", "B", None, iso(0), "")
        self.ql.them_thanh_vien_du_an(da, "admin")
        self.viec("CV-001", iso(0), iso(500), da)

    def test_sua_viec_chi_kiem_tra_ngay_bi_doi(self):
        cv = self.viec("CV-001", iso(1), iso(5))
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.cap_nhat_cong_viec(self.da, "CV-001", {"ngay_ket_thuc": iso(90)})
        self.assertEqual(cv.ngay_ket_thuc, iso(5))
        self.ql.cap_nhat_cong_viec(self.da, "CV-001", {"ngay_ket_thuc": iso(9)})
        # Việc cũ đã lệch khoảng vẫn sửa được tiêu đề (không đổi ngày)
        cv.ngay_ket_thuc = iso(90)
        self.ql.cap_nhat_cong_viec(self.da, "CV-001", {"tieu_de": "Đổi tên"})
        self.assertEqual(cv.tieu_de, "Đổi tên")

    def test_rut_han_du_an_bi_chan_neu_con_viec_ngoai_khoang(self):
        self.viec("CV-001", iso(1), iso(8))
        with self.assertRaises(DuLieuKhongHopLeError) as ctx:
            self.ql.cap_nhat_thoi_gian_du_an(self.da, iso(0), iso(2))
        self.assertIn("CV-001", ctx.exception.thong_diep)
        self.assertEqual(self.da.han_ket_thuc, iso(10))
        self.ql.cap_nhat_thoi_gian_du_an(self.da, iso(0), iso(20))
        self.assertEqual(self.da.han_ket_thuc, iso(20))

    def test_rut_han_bo_qua_viec_da_xong_hoac_huy(self):
        cv = self.viec("CV-001", iso(1), iso(8))
        cv.trang_thai = "Hoàn thành"
        self.ql.cap_nhat_thoi_gian_du_an(self.da, iso(0), iso(2))
        self.assertEqual(self.da.han_ket_thuc, iso(2))

    def test_nhap_api_co_han_theo_du_an(self):
        todos = [{"id": 1, "tieu_de": "A", "hoan_thanh": False}, {"id": 2, "tieu_de": "B", "hoan_thanh": True}]
        da = self.ql.tao_du_an("DA-103", "C", None, iso(0), iso(3))
        self.ql.them_thanh_vien_du_an(da, "admin")
        kq = nhap_todos_da_chon(self.ql, da, todos)
        self.assertEqual((kq["them"], kq["loi"]), (2, 0))
        self.assertTrue(all(cv.ngay_ket_thuc == iso(3) for cv in da.cong_viec))

    def test_nhap_api_du_an_het_han_bao_loi(self):
        todos = [{"id": 1, "tieu_de": "A", "hoan_thanh": False}]
        da = self.ql.tao_du_an("DA-104", "D", None, iso(-20), iso(-5))
        self.ql.them_thanh_vien_du_an(da, "admin")
        kq = nhap_todos_da_chon(self.ql, da, todos)
        self.assertEqual((kq["them"], kq["loi"]), (0, 1))

    def test_sao_chep_sang_du_an_ngan_hon_bi_chan(self):
        self.viec("CV-001", iso(1), iso(9))
        da2 = self.ql.tao_du_an("DA-105", "E", None, iso(0), iso(3))
        self.ql.them_thanh_vien_du_an(da2, "admin")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.SaoChepCongViec(self.da, "CV-001", da2)

    def test_chuyen_the_cho_phep_nhung_co_the_nhan_biet_lech_khoang(self):
        cv = self.viec("CV-001", iso(1), iso(9))
        da2 = self.ql.tao_du_an("DA-106", "F", None, iso(0), iso(3))
        self.ql.them_thanh_vien_du_an(da2, "admin")
        daChuyen = self.ql.ChuyenCongViecSangDuAn(self.da, "CV-001", da2)
        self.assertIs(daChuyen, cv)
        self.assertIn("vượt quá hạn", da2.khoang_ngay_viec_sai(cv.ngay_bat_dau, cv.ngay_ket_thuc))

    def test_nhap_backup_dem_viec_ngoai_khoang(self):
        mau = self.viec("CV-001", iso(1), iso(5)).to_dict()
        trong = {**mau, "MaCongViec": "CV-050"}
        ngoai = {**mau, "MaCongViec": "CV-051", "NgayBatDau": iso(-30), "NgayKetThuc": iso(-20)}
        kq = self.ql.nhap_cong_viec_tu_backup(self.da, [trong, ngoai])
        self.assertEqual((kq["them"], kq["ngoai_khoang"]), (2, 1))


if __name__ == "__main__":
    unittest.main()
