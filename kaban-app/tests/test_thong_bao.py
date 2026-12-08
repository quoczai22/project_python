"""Test đợt 2: thông báo trong ứng dụng, @nhắc tên, nhắc việc sắp tới hạn."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from services.QuanLyKaban import QuanLyKanban
from exceptions import KhongTimThayError


class TestThongBao(unittest.TestCase):
    def setUp(self):
        thuMucTam = tempfile.TemporaryDirectory()
        self.addCleanup(thuMucTam.cleanup)
        self.thuMuc = thuMucTam.name
        self.ql = QuanLyKanban(os.path.join(self.thuMuc, "du_an.json"), os.path.join(self.thuMuc, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.thuMuc, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(self.thuMuc, "x.jsonl")
        for ten in ("lead", "worker", "worker2", "nguoingoai"):
            self.ql.dang_ky(ten, "123456", ten.title(), f"{ten}@test.vn")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-951", "Dự án thông báo", ngay_bat_dau=(date.today() - timedelta(days=60)).isoformat(), han_ket_thuc=(date.today() + timedelta(days=60)).isoformat())
        for ten in ("lead", "worker", "worker2"):
            self.ql.them_thanh_vien_du_an(self.da, ten)
        self.ql.cap_quyen_truong_nhom(self.da, "lead")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker2")

    def TaoViec(self, ma="CV-001", nguoi="worker", soNgayToiHan=5, batDauTruoc=0):
        homNay = date.today()
        return self.ql.tao_cong_viec(self.da, {
            "ma_cong_viec": ma, "tieu_de": "Việc thử", "nguoi_phu_trach": nguoi,
            "ngay_bat_dau": (homNay - timedelta(days=batDauTruoc)).isoformat(),
            "ngay_ket_thuc": (homNay + timedelta(days=soNgayToiHan)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"})

    def ThongBaoCua(self, ten, chiChuaDoc=False):
        self.ql.dang_nhap(ten, "123456")
        return self.ql.LayThongBaoCuaToi(chiChuaDoc)

    def test_giao_viec_va_doi_nguoi_phu_trach(self):
        self.TaoViec()
        self.ql.cap_nhat_cong_viec(self.da, "CV-001", {"nguoi_phu_trach": "worker2"})
        tbWorker = self.ThongBaoCua("worker")
        self.assertEqual([tb["Loai"] for tb in tbWorker], ["giao_viec"])
        self.assertEqual((tbWorker[0]["MaDuAn"], tbWorker[0]["MaCongViec"], tbWorker[0]["NguoiGui"]),
                         ("DA-951", "CV-001", "admin"))
        self.assertEqual([tb["Loai"] for tb in self.ThongBaoCua("worker2")], ["giao_viec"])
        self.assertEqual(self.ThongBaoCua("admin"), [], "Không tự gửi thông báo cho chính mình")

    def test_nhac_ten_trong_binh_luan(self):
        self.TaoViec()
        self.ql.dang_nhap("worker", "123456")
        self.ql.them_binh_luan_cong_viec(
            self.da, "CV-001", "Nhờ @lead và @worker2 xem, @worker2 lặp, @nguoingoai, @khongtontai, email a@b.vn, @worker")
        tbLead = self.ThongBaoCua("lead")
        self.assertTrue(any(tb["Loai"] == "nhac_ten" and "worker nhắc bạn" in tb["NoiDung"] for tb in tbLead))
        self.assertEqual(sum(tb["Loai"] == "nhac_ten" for tb in self.ThongBaoCua("worker2")), 1)
        self.assertEqual(self.ThongBaoCua("nguoingoai"), [], "Người ngoài dự án không được nhắc")
        self.assertFalse(any(tb["Loai"] == "nhac_ten" for tb in self.ThongBaoCua("worker")))

    def test_binh_luan_bao_cho_nguoi_phu_trach_va_admin_duoc_nhac(self):
        self.TaoViec()
        self.ql.dang_nhap("lead", "123456")
        self.ql.them_binh_luan_cong_viec(self.da, "CV-001", "Cần sửa lại, @admin xem giúp")
        self.assertIn("binh_luan", [tb["Loai"] for tb in self.ThongBaoCua("worker")])
        self.assertIn("nhac_ten", [tb["Loai"] for tb in self.ThongBaoCua("admin")])

    def test_luong_duyet_tao_va_hoan_thanh(self):
        self.ql.dang_nhap("worker", "123456")
        self.TaoViec()
        self.assertIn("cho_duyet", [tb["Loai"] for tb in self.ThongBaoCua("lead")])
        self.ql.duyet_cong_viec(self.da, "CV-001")
        self.assertTrue(any("được duyệt" in tb["NoiDung"] for tb in self.ThongBaoCua("worker")))

        self.ql.dang_nhap("worker", "123456")
        self.ql.chuyen_trang_thai(self.da, "CV-001", "Kiểm tra")
        self.assertTrue(any("chờ duyệt hoàn thành" in tb["NoiDung"] for tb in self.ThongBaoCua("lead")))
        self.ql.duyet_hoan_thanh(self.da, "CV-001", chap_nhan=False, ly_do="Thiếu test")
        self.assertTrue(any("bị từ chối hoàn thành: Thiếu test" in tb["NoiDung"] for tb in self.ThongBaoCua("worker")))

    def test_yeu_cau_gia_han_va_ket_qua(self):
        self.TaoViec(soNgayToiHan=-1, batDauTruoc=5)
        self.ql.dang_nhap("worker", "123456")
        hanMoi = (date.today() + timedelta(days=3)).isoformat()
        self.ql.yeu_cau_gia_han(self.da, "CV-001", hanMoi, "Cần thêm thời gian")
        self.assertTrue(any(f"gia hạn tới {hanMoi}" in tb["NoiDung"] for tb in self.ThongBaoCua("lead")))
        self.ql.duyet_gia_han(self.da, "CV-001", chap_nhan=True)
        self.assertTrue(any("Yêu cầu gia hạn" in tb["NoiDung"] and "được chấp nhận" in tb["NoiDung"]
                            for tb in self.ThongBaoCua("worker")))

    def test_huy_viec_bao_nguoi_phu_trach(self):
        self.TaoViec()
        self.ql.huy_cong_viec(self.da, "CV-001", "Đổi phạm vi")
        self.assertTrue(any("đã bị hủy: Đổi phạm vi" in tb["NoiDung"] for tb in self.ThongBaoCua("worker")))

    def test_danh_dau_da_doc_va_chi_xem_cua_minh(self):
        self.TaoViec("CV-001")
        self.TaoViec("CV-002")
        thongBao = self.ThongBaoCua("worker")
        self.assertEqual(self.ql.DemThongBaoChuaDoc(), 2)
        self.ql.DanhDauThongBaoDaDoc(thongBao[0]["MaThongBao"])
        self.assertEqual(self.ql.DemThongBaoChuaDoc(), 1)
        self.assertEqual(self.ql.DanhDauTatCaThongBaoDaDoc(), 1)
        self.assertEqual(self.ql.LayThongBaoCuaToi(chiChuaDoc=True), [])
        self.assertEqual([tb["MaCongViec"] for tb in thongBao], ["CV-002", "CV-001"], "Mới nhất trước")

        self.ql.dang_nhap("worker2", "123456")
        with self.assertRaises(KhongTimThayError):
            self.ql.DanhDauThongBaoDaDoc(thongBao[0]["MaThongBao"])

    def test_luu_file_va_gioi_han_so_luong(self):
        self.TaoViec()
        duongDan = os.path.join(self.thuMuc, "thong_bao.json")
        with open(duongDan, encoding="utf-8") as f:
            self.assertEqual(json.load(f)[0]["NguoiNhan"], "worker")
        with patch("services.ThongBaoService.SO_THONG_BAO_TOI_DA", 3):
            for i in range(5):
                self.ql.thong_bao.GuiThongBao(["worker"], "trang_thai", f"Tin {i}")
        with open(duongDan, encoding="utf-8") as f:
            self.assertEqual([tb["NoiDung"] for tb in json.load(f)], ["Tin 2", "Tin 3", "Tin 4"])

    def test_loi_ghi_thong_bao_khong_lam_hong_thao_tac_chinh(self):
        with patch.object(self.ql.bo_luu_tru, "ghi_json", wraps=self.ql.bo_luu_tru.ghi_json) as ghi:
            def GhiLoi(tenFile, duLieu):
                if str(tenFile).endswith("thong_bao.json"):
                    raise OSError("đĩa đầy")
                return self.ql.bo_luu_tru.__class__.ghi_json(self.ql.bo_luu_tru, tenFile, duLieu)
            ghi.side_effect = GhiLoi
            congViec = self.TaoViec()
        self.assertIs(self.da.tim_cong_viec_theo_ma("CV-001"), congViec)

    def test_file_thong_bao_hong_van_doc_duoc(self):
        with open(os.path.join(self.thuMuc, "thong_bao.json"), "w", encoding="utf-8") as f:
            f.write("{hỏng")
        self.ql.dang_nhap("worker", "123456")
        self.assertEqual(self.ql.LayThongBaoCuaToi(), [])

    def test_viec_sap_toi_han(self):
        self.TaoViec("CV-001", soNgayToiHan=1)
        self.TaoViec("CV-002", soNgayToiHan=10)
        self.TaoViec("CV-003", soNgayToiHan=-2, batDauTruoc=5)
        self.TaoViec("CV-004", nguoi="worker2", soNgayToiHan=0)
        self.TaoViec("CV-005", soNgayToiHan=2)
        self.ql.huy_cong_viec(self.da, "CV-005", "Không cần")
        self.ql.dang_nhap("worker", "123456")
        ketQua = self.ql.LayViecSapToiHan()
        self.assertEqual([(cv.ma_cong_viec, soNgay) for _, cv, soNgay in ketQua], [("CV-003", -2), ("CV-001", 1)])

        self.ql.dang_nhap("admin", "123456")
        self.ql.LuuTruDuAn("DA-951")
        self.ql.dang_nhap("worker", "123456")
        self.assertEqual(self.ql.LayViecSapToiHan(), [], "Dự án lưu trữ không nhắc hạn")


if __name__ == "__main__":
    unittest.main()
