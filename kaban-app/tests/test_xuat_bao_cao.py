"""Kiểm thử xuất nhật ký hoạt động và tổng hợp tất cả dự án ra CSV / TXT."""
import csv
import os
import tempfile
import unittest
from datetime import date, timedelta

from services.QuanLyKaban import QuanLyKanban
from services.thong_ke import xuat_nhat_ky_file, xuat_tat_ca_du_an_file


class TestXuatBaoCaoVaNhatKy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ql = QuanLyKanban(
            os.path.join(self.tmp.name, "du_an.json"),
            os.path.join(self.tmp.name, "users.json"),
        )
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.tmp.name, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(self.tmp.name, "viec_cht.jsonl")
        self.ql.dang_nhap("admin", "123456")

    def test_xuat_nhat_ky_csv_va_txt(self):
        da = self.ql.tao_du_an("DA-101", "Dự án một")
        self.ql.tao_cong_viec(da, {
            "ma_cong_viec": "CV-001", "tieu_de": "Việc 1", "nguoi_phu_trach": "admin",
            "ngay_bat_dau": date.today().isoformat(),
            "ngay_ket_thuc": (date.today() + timedelta(days=3)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Cao", "nhan": "Backend",
        })
        self.ql.chuyen_trang_thai(da, "CV-001", "Đang làm")

        f_csv = os.path.join(self.tmp.name, "nhat_ky.csv")
        f_txt = os.path.join(self.tmp.name, "nhat_ky.txt")
        xuat_nhat_ky_file(self.ql.lay_nhat_ky(), f_csv)
        xuat_nhat_ky_file(self.ql.lay_nhat_ky(), f_txt)

        with open(f_csv, encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(rows[0][0], "Thời gian")
        with open(f_txt, encoding="utf-8") as f:
            noi_dung = f.read()
        self.assertIn("NHẬT KÝ HOẠT ĐỘNG", noi_dung)
        self.assertIn("CV-001", noi_dung)

    def test_xuat_tat_ca_du_an_csv_va_txt(self):
        da1 = self.ql.tao_du_an("DA-201", "Dự án A")
        da2 = self.ql.tao_du_an("DA-202", "Dự án B")
        for da, ma, ten in ((da1, "CV-001", "Việc A"), (da2, "CV-002", "Việc B")):
            self.ql.tao_cong_viec(da, {
                "ma_cong_viec": ma, "tieu_de": ten, "nguoi_phu_trach": "admin",
                "ngay_bat_dau": date.today().isoformat(),
                "ngay_ket_thuc": (date.today() + timedelta(days=5)).isoformat(),
                "trang_thai": "Cần làm", "muc_uu_tien": "Trung bình", "nhan": "Backend",
            })

        f_csv = os.path.join(self.tmp.name, "tat_ca.csv")
        f_txt = os.path.join(self.tmp.name, "tat_ca.txt")
        xuat_tat_ca_du_an_file(self.ql.lay_danh_sach_du_an(), f_csv)
        xuat_tat_ca_du_an_file(self.ql.lay_danh_sach_du_an(), f_txt)

        with open(f_csv, encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        self.assertEqual(len(rows), 3)  # 1 header + 2 công việc
        with open(f_txt, encoding="utf-8") as f:
            noi_dung = f.read()
        self.assertIn("DA-201", noi_dung)
        self.assertIn("DA-202", noi_dung)


if __name__ == "__main__":
    unittest.main()
