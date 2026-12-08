import os
import tempfile
import unittest
from datetime import date, timedelta

from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError
from services.QuanLyKaban import QuanLyKanban
from services.nhap_backup import nhap_cong_viec_tu_backup


def iso(n):
    return (date.today() + timedelta(days=n)).isoformat()


class TestSuaLoiNho(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.ql = QuanLyKanban(os.path.join(d, "du_an.json"), os.path.join(d, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(d, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(d, "v.jsonl")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-101", "A", None, iso(-20), iso(10))
        self.ql.them_thanh_vien_du_an(self.da, "admin")

    def viec(self, ma, bat_dau, ket_thuc):
        return self.ql.tao_cong_viec(self.da, {
            "ma_cong_viec": ma, "tieu_de": "x", "nguoi_phu_trach": "admin",
            "ngay_bat_dau": bat_dau, "ngay_ket_thuc": ket_thuc,
            "muc_uu_tien": "Thấp", "nhan": "Backend"})

    def test_tao_viec_khi_chua_chon_du_an_la_loi_nghiep_vu(self):
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.tao_cong_viec(None, {"ma_cong_viec": "CV-001"})

    def test_ly_do_none_khong_gay_attribute_error(self):
        self.viec("CV-001", iso(-10), iso(-2))
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.yeu_cau_gia_han(self.da, "CV-001", iso(5), None)
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.huy_cong_viec(self.da, "CV-001", None)

    def test_nhap_backup_vao_du_an_luu_tru_bi_chan(self):
        self.ql.LuuTruDuAn("DA-101")
        with self.assertRaises(KhongCoQuyenError):
            nhap_cong_viec_tu_backup(self.ql, self.da, [])


if __name__ == "__main__":
    unittest.main()
