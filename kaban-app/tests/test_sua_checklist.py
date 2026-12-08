"""Unit test cho tính năng sửa nội dung một mục checklist (QuanLyKanban.SuaMucChecklist)."""
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from exceptions import (
    DuLieuKhongHopLeError,
    KanbanException,
    KhongCoQuyenError,
    KhongTimThayError,
    LoiLuuTruError,
)
from models.CongViec.CongViecBase import SO_KY_TU_MUC_CHECKLIST_TOI_DA
from services.QuanLyKaban import QuanLyKanban


def iso(so_ngay: int) -> str:
    return (date.today() + timedelta(days=so_ngay)).isoformat()


class TestSuaChecklist(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.thu_muc = self.tmp.name

        self.ql = self._tao_quan_ly()
        self.ql.dang_ky("lead", "123456", "Trưởng nhóm", "lead@test.vn")
        self.ql.dang_ky("worker", "123456", "Người phụ trách", "worker@test.vn")
        self.ql.dang_ky("dong_nghiep", "123456", "Thành viên khác", "dong_nghiep@test.vn")
        self.ql.dang_ky("nguoi_ngoai", "123456", "Ngoài dự án", "ngoai@test.vn")

        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-201", "Dự án checklist", None, iso(0), iso(20))
        for ten in ("lead", "worker", "dong_nghiep"):
            self.ql.them_thanh_vien_du_an(self.da, ten)
        self.ql.cap_quyen_truong_nhom(self.da, "lead")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker")

        self.cv = self.ql.tao_cong_viec(self.da, {
            "ma_cong_viec": "CV-001",
            "tieu_de": "Xây dựng checklist",
            "mo_ta": "Kiểm thử sửa mục checklist",
            "nguoi_phu_trach": "worker",
            "ngay_bat_dau": iso(0),
            "ngay_ket_thuc": iso(10),
            "muc_uu_tien": "Cao",
            "nhan": "Backend",
        })
        self.muc1 = self.ql.ThemMucChecklist(self.da, "CV-001", "Bước ban đầu")
        self.muc2 = self.ql.ThemMucChecklist(self.da, "CV-001", "Bước đã xong")
        self.ql.DanhDauMucChecklist(self.da, "CV-001", self.muc2["MaMuc"], True)

    def _tao_quan_ly(self):
        d = self.thu_muc
        ql = QuanLyKanban(os.path.join(d, "du_an.json"), os.path.join(d, "users.json"))
        ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(d, "nhat_ky.json")
        ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(d, "viec_chua_hoan_thanh.jsonl")
        return ql

    def test_sua_thanh_cong_va_giu_nguyen_trang_thai_xong(self):
        self.ql.dang_nhap("worker", "123456")

        kq_chua_xong = self.ql.SuaMucChecklist(
            self.da, "CV-001", self.muc1["MaMuc"], noiDungMoi="  Bước 1 đã cập nhật  "
        )
        self.assertEqual(kq_chua_xong["MaMuc"], self.muc1["MaMuc"])
        self.assertEqual(kq_chua_xong["NoiDung"], "Bước 1 đã cập nhật")
        self.assertFalse(kq_chua_xong["DaXong"])

        kq_da_xong = self.ql.SuaMucChecklist(
            self.da, "CV-001", self.muc2["MaMuc"], "Bước 2 đã sửa nội dung"
        )
        self.assertEqual(kq_da_xong["MaMuc"], self.muc2["MaMuc"])
        self.assertEqual(kq_da_xong["NoiDung"], "Bước 2 đã sửa nội dung")
        self.assertTrue(kq_da_xong["DaXong"])
        self.assertEqual(self.cv.TinhTienDoChecklist(), (1, 2))

    def test_tu_choi_noi_dung_rong_va_chi_khoang_trang(self):
        self.ql.dang_nhap("worker", "123456")
        for noi_dung_sai in ("", "   ", "\t\n  ", None):
            with self.assertRaises(DuLieuKhongHopLeError) as ctx:
                self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], noi_dung_sai)
            self.assertIsInstance(ctx.exception, KanbanException)
            self.assertTrue(ctx.exception.thong_diep)
        self.assertEqual(self.cv.checklist[0]["NoiDung"], "Bước ban đầu")

    def test_tu_choi_noi_dung_qua_dai_nhung_chap_nhan_dung_gioi_han(self):
        self.ql.dang_nhap("worker", "123456")
        noi_dung_qua_dai = "a" * (SO_KY_TU_MUC_CHECKLIST_TOI_DA + 1)
        with self.assertRaises(DuLieuKhongHopLeError) as ctx:
            self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], noi_dung_qua_dai)
        self.assertTrue(ctx.exception.thong_diep)
        self.assertEqual(self.cv.checklist[0]["NoiDung"], "Bước ban đầu")

        noi_dung_vua_du = "b" * SO_KY_TU_MUC_CHECKLIST_TOI_DA
        kq = self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], f"  {noi_dung_vua_du}  ")
        self.assertEqual(kq["NoiDung"], noi_dung_vua_du)
        self.assertEqual(len(kq["NoiDung"]), SO_KY_TU_MUC_CHECKLIST_TOI_DA)

    def test_ma_muc_hoac_ma_cong_viec_khong_ton_tai(self):
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(KhongTimThayError) as ctx:
            self.ql.SuaMucChecklist(self.da, "CV-001", "CL-999", "Nội dung mới")
        self.assertTrue(ctx.exception.thong_diep)

        with self.assertRaises(KhongTimThayError):
            self.ql.SuaMucChecklist(self.da, "CV-999", self.muc1["MaMuc"], "Nội dung mới")

    def test_phan_quyen_khop_voi_them_muc_checklist(self):
        # Thành viên cùng dự án nhưng không phụ trách: bị chặn ở cả ThemMucChecklist lẫn SuaMucChecklist
        self.ql.dang_nhap("dong_nghiep", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.ThemMucChecklist(self.da, "CV-001", "Thử thêm")
        with self.assertRaises(KhongCoQuyenError) as ctx:
            self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], "Sửa trái phép")
        self.assertTrue(ctx.exception.thong_diep)

        # Người ngoài dự án bị chặn
        self.ql.dang_nhap("nguoi_ngoai", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], "Ngoài dự án")

        # Trưởng nhóm quản lý người phụ trách được phép sửa
        self.ql.dang_nhap("lead", "123456")
        kq_lead = self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], "Lead đã sửa")
        self.assertEqual(kq_lead["NoiDung"], "Lead đã sửa")

        # Admin được phép sửa
        self.ql.dang_nhap("admin", "123456")
        kq_admin = self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], "Admin đã sửa")
        self.assertEqual(kq_admin["NoiDung"], "Admin đã sửa")

    def test_du_an_luu_tru_bi_chan(self):
        self.ql.dang_nhap("admin", "123456")
        self.ql.LuuTruDuAn("DA-201")
        with self.assertRaises(KhongCoQuyenError) as ctx:
            self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], "Sửa khi đã lưu trữ")
        self.assertTrue(ctx.exception.thong_diep)
        self.assertEqual(self.cv.checklist[0]["NoiDung"], "Bước ban đầu")

    def test_viec_da_khoa_trang_thai_bi_chan(self):
        self.ql.dang_nhap("admin", "123456")
        for trang_thai in ("Hoàn thành", "Chưa hoàn thành", "Đã hủy"):
            self.cv.trang_thai = trang_thai
            with self.assertRaises(KhongCoQuyenError):
                self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], f"Sửa khi {trang_thai}")
        self.assertEqual(self.cv.checklist[0]["NoiDung"], "Bước ban đầu")

    def test_luu_xuong_file_va_nap_lai(self):
        self.ql.dang_nhap("worker", "123456")
        self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], "Nội dung đã lưu đĩa")
        self.ql.SuaMucChecklist(self.da, "CV-001", self.muc2["MaMuc"], "Mục xong đã sửa")

        ql_nap_lai = self._tao_quan_ly()
        cv_nap_lai = ql_nap_lai.tim_du_an_theo_ma("DA-201").tim_cong_viec_theo_ma("CV-001")
        self.assertEqual(
            cv_nap_lai.checklist,
            [
                {"MaMuc": self.muc1["MaMuc"], "NoiDung": "Nội dung đã lưu đĩa", "DaXong": False},
                {"MaMuc": self.muc2["MaMuc"], "NoiDung": "Mục xong đã sửa", "DaXong": True},
            ],
        )

    def test_rollback_khi_luu_file_loi(self):
        self.ql.dang_nhap("worker", "123456")
        with patch.object(self.ql.du_an_service, "luu_du_lieu", side_effect=OSError("đĩa đầy")):
            with self.assertRaises(LoiLuuTruError):
                self.ql.SuaMucChecklist(self.da, "CV-001", self.muc1["MaMuc"], "Nội dung thất bại")
        self.assertEqual(self.cv.checklist[0]["NoiDung"], "Bước ban đầu")


if __name__ == "__main__":
    unittest.main()
