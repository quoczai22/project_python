"""Test tính năng mở rộng kiểu Trello đợt 1: checklist, sao chép / chuyển thẻ, lưu trữ dự án."""
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from services.QuanLyKaban import QuanLyKanban
from models.CongViec import CongViec
from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError, KhongTimThayError, LoiLuuTruError


class TestMoRongTrello(unittest.TestCase):
    def setUp(self):
        thuMucTam = tempfile.TemporaryDirectory()
        self.addCleanup(thuMucTam.cleanup)
        self.thuMuc = thuMucTam.name
        self.ql = self.TaoQuanLy()
        self.ql.dang_ky("lead", "123456", "Leader", "lead@test.vn")
        self.ql.dang_ky("worker", "123456", "Worker", "worker@test.vn")
        self.ql.dang_ky("khac", "123456", "Người khác", "khac@test.vn")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-901", "Dự án nguồn")
        self.daDich = self.ql.tao_du_an("DA-902", "Dự án đích")
        for duAn in (self.da, self.daDich):
            self.ql.them_thanh_vien_du_an(duAn, "lead")
            self.ql.them_thanh_vien_du_an(duAn, "worker")
            self.ql.cap_quyen_truong_nhom(duAn, "lead")
            self.ql.gan_thanh_vien_nhom(duAn, "lead", "worker")
        self.cv = self.TaoViec(self.da, "CV-001")

    def TaoQuanLy(self):
        ql = QuanLyKanban(os.path.join(self.thuMuc, "du_an.json"), os.path.join(self.thuMuc, "users.json"))
        ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.thuMuc, "nhat_ky.json")
        ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(self.thuMuc, "viec_chua_hoan_thanh.jsonl")
        return ql

    def TaoViec(self, duAn, ma, nguoi="worker"):
        homNay = date.today()
        return self.ql.tao_cong_viec(duAn, {
            "ma_cong_viec": ma, "tieu_de": "Việc thử", "mo_ta": "Mô tả", "nguoi_phu_trach": nguoi,
            "ngay_bat_dau": homNay.isoformat(), "ngay_ket_thuc": (homNay + timedelta(days=5)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Cao", "nhan": "Backend"})

    # ==================== CHECKLIST ====================
    def test_checklist_them_danh_dau_sua_xoa_va_luu_file(self):
        self.ql.dang_nhap("worker", "123456")
        muc1 = self.ql.ThemMucChecklist(self.da, "CV-001", "  Viết model  ")
        muc2 = self.ql.ThemMucChecklist(self.da, "CV-001", "Viết test")
        self.assertEqual((muc1["MaMuc"], muc1["NoiDung"], muc2["MaMuc"]), ("CL-1", "Viết model", "CL-2"))
        self.ql.DanhDauMucChecklist(self.da, "CV-001", "CL-1")
        self.ql.SuaMucChecklist(self.da, "CV-001", "CL-2", "Viết unit test")
        self.assertEqual(self.cv.TinhTienDoChecklist(), (1, 2))
        self.ql.XoaMucChecklist(self.da, "CV-001", "CL-1")
        self.assertEqual(self.ql.ThemMucChecklist(self.da, "CV-001", "Mục mới")["MaMuc"], "CL-3")

        cvNapLai = self.TaoQuanLy().tim_du_an_theo_ma("DA-901").tim_cong_viec_theo_ma("CV-001")
        self.assertEqual([m["NoiDung"] for m in cvNapLai.checklist], ["Viết unit test", "Mục mới"])

    def test_checklist_validate_va_quyen(self):
        self.ql.dang_nhap("worker", "123456")
        for noiDungSai in ("", "   ", "x" * 201):
            with self.assertRaises(DuLieuKhongHopLeError):
                self.ql.ThemMucChecklist(self.da, "CV-001", noiDungSai)
        with self.assertRaises(KhongTimThayError):
            self.ql.DanhDauMucChecklist(self.da, "CV-001", "CL-99")
        self.ql.dang_nhap("khac", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.ThemMucChecklist(self.da, "CV-001", "Không được thêm")

    def test_checklist_bi_khoa_khi_viec_da_huy(self):
        self.ql.huy_cong_viec(self.da, "CV-001", "Không cần nữa")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.ThemMucChecklist(self.da, "CV-001", "Mục")

    def test_checklist_rollback_khi_luu_loi(self):
        self.ql.ThemMucChecklist(self.da, "CV-001", "Mục gốc")
        with patch.object(self.ql.du_an_service, "luu_du_lieu", side_effect=OSError("đĩa đầy")):
            with self.assertRaises(LoiLuuTruError):
                self.ql.ThemMucChecklist(self.da, "CV-001", "Mục lỗi")
        self.assertEqual([m["NoiDung"] for m in self.cv.checklist], ["Mục gốc"])

    def test_du_lieu_cu_khong_co_checklist_van_doc_duoc(self):
        duLieu = self.cv.to_dict()
        duLieu.pop("Checklist")
        self.assertEqual(CongViec.from_dict(duLieu).checklist, [])
        duLieu["Checklist"] = [{"MaMuc": "CL-1", "NoiDung": "Hợp lệ"}, {"NoiDung": "Thiếu mã"}, "rác"]
        self.assertEqual(CongViec.from_dict(duLieu).checklist,
                         [{"MaMuc": "CL-1", "NoiDung": "Hợp lệ", "DaXong": False},
                          {"MaMuc": "CL-2", "NoiDung": "Thiếu mã", "DaXong": False}])

    def test_checklist_chuan_hoa_khi_nap_file_sua_tay(self):
        duLieu = self.cv.to_dict()
        duLieu["Checklist"] = [
            {"MaMuc": "CL-1", "NoiDung": "a", "DaXong": "true"},
            {"MaMuc": "CL-1", "NoiDung": "b", "DaXong": "false"},
            {"MaMuc": "abc", "NoiDung": "x" * 300, "DaXong": 1},
            {"MaMuc": "CL-5", "NoiDung": "   "},
        ] + [{"MaMuc": f"CL-{i}", "NoiDung": f"m{i}"} for i in range(10, 70)]
        checklist = CongViec.from_dict(duLieu).checklist
        self.assertEqual(len(checklist), 50)
        self.assertEqual(len({m["MaMuc"] for m in checklist}), 50, "Mã mục không được trùng")
        self.assertEqual([m["DaXong"] for m in checklist[:3]], [True, False, True])
        self.assertEqual(len(checklist[2]["NoiDung"]), 200)

    def test_danh_dau_checklist_chi_nhan_bool(self):
        self.ql.ThemMucChecklist(self.da, "CV-001", "Mục")
        for giaTriSai in ("false", "true", 0, None):
            with self.assertRaises(DuLieuKhongHopLeError):
                self.ql.DanhDauMucChecklist(self.da, "CV-001", "CL-1", giaTriSai)
        self.assertFalse(self.cv.checklist[0]["DaXong"])

    def test_doc_co_luu_tru_tu_json(self):
        from models.DuAn import DuAn
        for giaTri, mongDoi in ((True, True), ("true", True), ("True", True), (1, True),
                                (False, False), ("false", False), ("False", False), (0, False), (None, False)):
            duAn = DuAn.from_dict({"MaDuAn": "DA-777", "TenDuAn": "x", "DaLuuTru": giaTri})
            self.assertIs(duAn.da_luu_tru, mongDoi, giaTri)

    # ==================== SAO CHÉP ====================
    def test_sao_chep_cung_du_an_va_sang_du_an_khac(self):
        self.ql.ThemMucChecklist(self.da, "CV-001", "Bước 1")
        self.ql.DanhDauMucChecklist(self.da, "CV-001", "CL-1")
        self.ql.them_binh_luan_cong_viec(self.da, "CV-001", "Bình luận gốc")

        banSao = self.ql.SaoChepCongViec(self.da, "CV-001")
        self.assertEqual(banSao.ma_cong_viec, "CV-002")
        self.assertEqual(banSao.tieu_de, "Việc thử (bản sao)")
        self.assertEqual((banSao.trang_thai, banSao.muc_uu_tien, banSao.nguoi_phu_trach),
                         ("Cần làm", "Cao", "worker"))
        self.assertEqual(banSao.checklist, [{"MaMuc": "CL-1", "NoiDung": "Bước 1", "DaXong": False}])
        self.assertEqual(banSao.danh_sach_binh_luan, [])
        self.assertTrue(self.cv.checklist[0]["DaXong"], "Không được làm thay đổi thẻ gốc")

        sangDuAnKhac = self.ql.SaoChepCongViec(self.da, "CV-001", self.daDich)
        self.assertIs(self.daDich.tim_cong_viec_theo_ma(sangDuAnKhac.ma_cong_viec), sangDuAnKhac)
        self.assertTrue(any(n.get("hanh_dong") == "sao_chep_cong_viec" for n in self.ql.lay_nhat_ky()))

    def test_sao_chep_cua_thanh_vien_phai_cho_duyet(self):
        self.ql.dang_nhap("worker", "123456")
        banSao = self.ql.SaoChepCongViec(self.da, "CV-001")
        self.assertEqual((banSao.nguoi_phu_trach, banSao.trang_thai_duyet), ("worker", "cho_duyet"))

    def test_sao_chep_can_quyen_xem_du_an_nguon(self):
        self.ql.dang_nhap("khac", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.SaoChepCongViec(self.da, "CV-001")

    # ==================== CHUYỂN DỰ ÁN ====================
    def test_admin_chuyen_viec_giu_du_lieu_va_doi_ma_khi_trung(self):
        self.TaoViec(self.daDich, "CV-001")
        self.ql.ThemMucChecklist(self.da, "CV-001", "Bước 1")
        self.ql.them_binh_luan_cong_viec(self.da, "CV-001", "Giữ lại")

        daChuyen = self.ql.ChuyenCongViecSangDuAn(self.da, "CV-001", self.daDich)
        self.assertIsNone(self.da.tim_cong_viec_theo_ma("CV-001"))
        self.assertEqual(daChuyen.ma_cong_viec, "CV-002")
        self.assertEqual(len(daChuyen.danh_sach_binh_luan), 1)
        self.assertEqual(len(daChuyen.checklist), 1)
        nhatKy = [n for n in self.ql.lay_nhat_ky() if n.get("hanh_dong") == "chuyen_du_an"]
        self.assertEqual(nhatKy[-1]["chi_tiet"], "Từ DA-901/CV-001")

        napLai = self.TaoQuanLy()
        self.assertIsNone(napLai.tim_du_an_theo_ma("DA-901").tim_cong_viec_theo_ma("CV-001"))
        self.assertIsNotNone(napLai.tim_du_an_theo_ma("DA-902").tim_cong_viec_theo_ma("CV-002"))

    def test_chuyen_viec_kiem_tra_quyen_trang_thai_va_thanh_vien(self):
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.ChuyenCongViecSangDuAn(self.da, "CV-001", self.da)
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.ChuyenCongViecSangDuAn(self.da, "CV-001", self.daDich)
        self.ql.dang_nhap("lead", "123456")
        self.ql.ChuyenCongViecSangDuAn(self.da, "CV-001", self.daDich)  # Leader quản lý worker ở cả hai dự án

        self.ql.dang_nhap("admin", "123456")
        self.ql.chuyen_trang_thai(self.daDich, "CV-001", "Kiểm tra")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.ChuyenCongViecSangDuAn(self.daDich, "CV-001", self.da)

        daThu3 = self.ql.tao_du_an("DA-903", "Không có worker")
        cv2 = self.TaoViec(self.da, "CV-005")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.ChuyenCongViecSangDuAn(self.da, cv2.ma_cong_viec, daThu3)
        self.assertIs(self.da.tim_cong_viec_theo_ma("CV-005"), cv2)

    def test_chuyen_viec_rollback_khi_luu_loi(self):
        with patch.object(self.ql.du_an_service, "luu_du_lieu", side_effect=OSError("đĩa đầy")):
            with self.assertRaises(LoiLuuTruError):
                self.ql.ChuyenCongViecSangDuAn(self.da, "CV-001", self.daDich)
        self.assertIs(self.da.tim_cong_viec_theo_ma("CV-001"), self.cv)
        self.assertEqual(self.daDich.cong_viec, [])

    # ==================== LƯU TRỮ DỰ ÁN ====================
    def test_luu_tru_va_khoi_phuc_du_an(self):
        self.ql.LuuTruDuAn("DA-901")
        self.assertNotIn(self.da, self.ql.LayDanhSachDuAnDangHoatDong())
        self.assertIn(self.da, self.ql.LayDanhSachDuAnDaLuuTru())
        self.assertEqual(self.ql.tim_kiem_toan_bo("Việc thử"), [])
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.LuuTruDuAn("DA-901")

        napLai = self.TaoQuanLy()
        duAnNapLai = napLai.tim_du_an_theo_ma("DA-901")
        self.assertTrue(duAnNapLai.da_luu_tru)
        self.assertEqual(duAnNapLai.nguoi_luu_tru, "admin")

        self.ql.KhoiPhucDuAn("DA-901")
        self.assertIn(self.da, self.ql.LayDanhSachDuAnDangHoatDong())
        self.assertEqual(self.da.nguoi_luu_tru, "")
        hanhDong = [n.get("hanh_dong") for n in self.ql.lay_nhat_ky()]
        self.assertIn("luu_tru_du_an", hanhDong)
        self.assertIn("khoi_phuc_du_an", hanhDong)

    def test_du_an_luu_tru_chi_doc(self):
        self.ql.LuuTruDuAn("DA-901")
        thaoTacBiChan = [
            lambda: self.TaoViec(self.da, "CV-009"),
            lambda: self.ql.cap_nhat_cong_viec(self.da, "CV-001", {"tieu_de": "Mới"}),
            lambda: self.ql.chuyen_trang_thai(self.da, "CV-001", "Đang làm"),
            lambda: self.ql.them_binh_luan_cong_viec(self.da, "CV-001", "x"),
            lambda: self.ql.huy_cong_viec(self.da, "CV-001", "lý do"),
            lambda: self.ql.ThemMucChecklist(self.da, "CV-001", "x"),
            lambda: self.ql.them_thanh_vien_du_an(self.da, "khac"),
            lambda: self.ql.ChuyenCongViecSangDuAn(self.da, "CV-001", self.daDich),
            lambda: self.ql.SaoChepCongViec(self.da, "CV-001", self.da),
        ]
        for thaoTac in thaoTacBiChan:
            with self.assertRaises(KhongCoQuyenError):
                thaoTac()
        # Vẫn sao chép được TỪ dự án lưu trữ sang dự án đang hoạt động.
        self.assertIsNotNone(self.ql.SaoChepCongViec(self.da, "CV-001", self.daDich))

    def test_du_an_luu_tru_khong_doi_duoc_nhom_va_leader(self):
        self.ql.dang_ky("moi1", "123456", "Mới", "moi1@test.vn")
        self.ql.them_thanh_vien_du_an(self.da, "moi1")
        self.ql.LuuTruDuAn("DA-901")
        nhomCu = {k: list(v) for k, v in self.da.nhom.items()}
        thaoTacBiChan = [
            lambda: self.ql.cap_quyen_truong_nhom(self.da, "moi1"),
            lambda: self.ql.gan_thanh_vien_nhom(self.da, "lead", "moi1"),
            lambda: self.ql.chuyen_thanh_vien_nhom(self.da, "worker", ""),
            lambda: self.ql.tao_tai_khoan_truong_nhom(self.da, "leadmoi", "123456", "Leader mới", "lm@test.vn"),
        ]
        for thaoTac in thaoTacBiChan:
            with self.assertRaises(KhongCoQuyenError):
                thaoTac()
        self.assertEqual(self.da.nhom, nhomCu)
        self.assertFalse(any(nd.ten_dang_nhap == "leadmoi" for nd in self.ql.lay_danh_sach_nguoi_dung()),
                         "Không được tạo dở tài khoản Leader khi dự án đang lưu trữ")

    def test_chi_admin_luu_tru_va_rollback(self):
        self.ql.dang_nhap("lead", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.LuuTruDuAn("DA-901")
        self.ql.dang_nhap("admin", "123456")
        with patch.object(self.ql.du_an_service, "luu_du_lieu", side_effect=OSError("đĩa đầy")):
            with self.assertRaises(LoiLuuTruError):
                self.ql.LuuTruDuAn("DA-901")
        self.assertFalse(self.da.da_luu_tru)


if __name__ == "__main__":
    unittest.main()
