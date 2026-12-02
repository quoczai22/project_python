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

    def test_import_tu_backup_json_va_jsonl_khong_ghi_de(self):
        from exceptions import KhongCoQuyenError
        from services.nhap_backup import doc_cong_viec_tu_file_backup
        da = self.ql.tao_du_an("DA-301", "Dự án khôi phục")
        self.ql.dang_ky("mem", "123456", "Member", "mem@test.vn")
        self.ql.them_thanh_vien_du_an(da, "mem")
        self.ql.tao_cong_viec(da, {
            "ma_cong_viec": "CV-001", "tieu_de": "Việc gốc đang chạy", "nguoi_phu_trach": "admin",
            "ngay_bat_dau": date.today().isoformat(),
            "ngay_ket_thuc": (date.today() + timedelta(days=3)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Cao", "nhan": "Backend",
        })
        self.ql.chuyen_trang_thai(da, "CV-001", "Đang làm")
        self.ql.tao_cong_viec(da, {
            "ma_cong_viec": "CV-002", "tieu_de": "Việc sẽ bị hủy", "nguoi_phu_trach": "admin",
            "ngay_bat_dau": date.today().isoformat(),
            "ngay_ket_thuc": (date.today() + timedelta(days=3)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend",
        })
        # Hủy CV-002 -> ghi vào viec_chua_hoan_thanh.jsonl; rồi giả lập CV-002 bị mất khỏi du_an
        self.ql.huy_cong_viec(da, "CV-002", "Hủy tạm")
        f_bk_json = os.path.join(self.tmp.name, "du_an_backup.json")
        self.ql.bo_luu_tru.ghi_json(f_bk_json, [da.to_dict()])
        da.xoa_cong_viec("CV-002")
        self.assertIsNone(da.tim_cong_viec_theo_ma("CV-002"))

        # Thành viên thường bị chặn import từ backup
        self.ql.dang_nhap("mem", "123456")
        ds_jsonl = doc_cong_viec_tu_file_backup(self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh)
        with self.assertRaises(KhongCoQuyenError):
            self.ql.nhap_cong_viec_tu_backup(da, [m["cong_viec"] for m in ds_jsonl])

        # Admin import CV-002 từ .jsonl -> khôi phục về Cần làm, giữ nguyên CV-001
        self.ql.dang_nhap("admin", "123456")
        kq1 = self.ql.nhap_cong_viec_tu_backup(da, [m["cong_viec"] for m in ds_jsonl], cap_ma_moi_neu_trung=False)
        self.assertEqual((kq1["them"], kq1["bo_qua_trung"]), (1, 0))
        cv2 = da.tim_cong_viec_theo_ma("CV-002")
        self.assertIsNotNone(cv2)
        self.assertEqual(cv2.trang_thai, "Cần làm")

        # Import từ file backup JSON có cả CV-001 (trùng): chế độ bỏ qua không ghi đè, chế độ cấp mã mới sinh CV-003
        ds_json = doc_cong_viec_tu_file_backup(f_bk_json)
        kq2 = self.ql.nhap_cong_viec_tu_backup(da, [m["cong_viec"] for m in ds_json], cap_ma_moi_neu_trung=False)
        self.assertEqual((kq2["them"], kq2["bo_qua_trung"]), (0, 2))
        self.assertEqual(da.tim_cong_viec_theo_ma("CV-001").tieu_de, "Việc gốc đang chạy")

        kq3 = self.ql.nhap_cong_viec_tu_backup(da, [ds_json[0]["cong_viec"]], cap_ma_moi_neu_trung=True)
        self.assertEqual(kq3["them"], 1)
        self.assertEqual(kq3["ma_da_them"], ["CV-003"])
        self.assertEqual(da.tim_cong_viec_theo_ma("CV-001").tieu_de, "Việc gốc đang chạy")


if __name__ == "__main__":
    unittest.main()
