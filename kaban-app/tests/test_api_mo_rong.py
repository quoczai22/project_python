import os
import tempfile
import unittest
from datetime import date
from unittest.mock import patch

from services.api_mo_rong import (ap_dung_tai_khoan_mau, cong_ngay_lam_viec, lay_ngay_le_viet_nam,
                                  lay_cau_dong_vien, lay_nguoi_dung_mau, tom_tat_tai_khoan_mau)
from services.QuanLyKaban import QuanLyKanban


class TestApiMoRong(unittest.TestCase):
    def test_bo_qua_cuoi_tuan_va_ngay_le(self):
        self.assertEqual(cong_ngay_lam_viec(date(2026, 1, 1), 1, {date(2026, 1, 2)}),
                         date(2026, 1, 5))

    @patch("services.api_mo_rong.lay_du_lieu_api")
    def test_ngay_le(self, api):
        api.return_value = ({"holidays": [{"date": "2026-01-01"}]}, None)
        self.assertEqual(lay_ngay_le_viet_nam(2026)[0], {date(2026, 1, 1)})

    @patch("services.api_mo_rong.lay_du_lieu_api")
    def test_quote(self, api):
        api.return_value = ({"quote": "Keep going", "author": "A"}, None)
        self.assertEqual(lay_cau_dong_vien()[0]["noi_dung"], "Keep going")

    @patch("services.api_mo_rong.lay_du_lieu_api")
    def test_users(self, api):
        api.return_value = ([{"id": 1, "name": "Alice", "email": "alice@example.org"}], None)
        self.assertEqual(lay_nguoi_dung_mau()[0][0]["ten_dang_nhap"], "demo_1")


    @patch("services.api_mo_rong.lay_du_lieu_api")
    def test_users_loi_mang_va_du_lieu_sai(self, api):
        api.return_value = (None, "timed out")
        self.assertEqual(lay_nguoi_dung_mau(), (None, "timed out"))
        api.return_value = ({"users": []}, None)
        self.assertIsNone(lay_nguoi_dung_mau()[0])
        api.return_value = ([{"id": 2, "name": None, "email": "x@y.z"}, "rac"], None)
        self.assertEqual(lay_nguoi_dung_mau(), ([], None))


class TestApDungTaiKhoanMau(unittest.TestCase):
    """Nút 'Tạo tài khoản demo': tạo tài khoản còn thiếu và thêm cả tài khoản demo đã có vào dự án."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ql = QuanLyKanban(os.path.join(self.tmp.name, "du_an.json"),
                               os.path.join(self.tmp.name, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.tmp.name, "nhat_ky.json")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-997", "Demo")
        self.ql.dang_ky("demo_1", "123456", "Leanne Graham", "Sincere@april.biz")   # demo có sẵn, chưa ở dự án
        self.ql.dang_ky("demo_2", "123456", "Người khác", "khac@test.vn")         # trùng tên, khác email
        self.ql.dang_ky("demo_3", "123456", "Clementine", "Nathan@yesenia.net")
        self.ql.them_thanh_vien_du_an(self.da, "demo_3")                            # đã ở dự án
        self.ds = [
            {"ten_dang_nhap": "demo_1", "ho_ten": "Leanne Graham", "email": "sincere@april.biz"},
            {"ten_dang_nhap": "demo_2", "ho_ten": "Ervin Howell", "email": "Shanna@melissa.tv"},
            {"ten_dang_nhap": "demo_3", "ho_ten": "Clementine", "email": "Nathan@yesenia.net"},
            {"ten_dang_nhap": "demo_4", "ho_ten": "Patricia", "email": "Julianne.OConner@kory.org"},
        ]

    def test_them_tai_khoan_co_san_tao_tai_khoan_thieu_va_bo_qua_nguoi_la(self):
        kq = ap_dung_tai_khoan_mau(self.ql, self.da, self.ds, sinh_mat_khau=lambda: "MatKhau9")
        self.assertEqual(kq["tao_moi"], [("demo_4", "MatKhau9")])
        self.assertEqual(kq["them_vao_du_an"], ["demo_1", "demo_4"])
        self.assertEqual(kq["da_trong_du_an"], ["demo_3"])
        self.assertEqual([ten for ten, _ in kq["bo_qua"]], ["demo_2"])
        self.assertIn("demo_1", self.da.thanh_vien_tham_gia)
        self.assertNotIn("demo_2", self.da.thanh_vien_tham_gia)
        self.ql.dang_nhap("demo_4", "MatKhau9")
        thong_bao = tom_tat_tai_khoan_mau(kq)
        self.assertIn("demo_4: MatKhau9", thong_bao)
        self.assertIn("Đã thêm vào dự án: demo_1, demo_4", thong_bao)

    def test_chay_lai_lan_hai_khong_tao_trung(self):
        ap_dung_tai_khoan_mau(self.ql, self.da, self.ds)
        kq = ap_dung_tai_khoan_mau(self.ql, self.da, self.ds)
        self.assertEqual((kq["tao_moi"], kq["them_vao_du_an"]), ([], []))
        self.assertEqual(kq["da_trong_du_an"], ["demo_1", "demo_3", "demo_4"])


if __name__ == "__main__":
    unittest.main()
