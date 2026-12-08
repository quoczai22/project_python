import os
import tempfile
import unittest
from unittest import mock
from datetime import date, timedelta

from services.QuanLyKaban import QuanLyKanban
from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError


class TestQuyTrinh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ql = QuanLyKanban(os.path.join(self.tmp.name, "du_an.json"),
                               os.path.join(self.tmp.name, "users.json"))
        self.ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(self.tmp.name, "nhat_ky.json")
        self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(self.tmp.name, "viec_chua_hoan_thanh.jsonl")
        self.ql.dang_ky("lead", "123456", "Leader", "lead@test.vn")
        self.ql.dang_ky("worker", "123456", "Worker", "worker@test.vn")
        self.ql.dang_nhap("admin", "123456")
        self.da = self.ql.tao_du_an("DA-999", "Dự án kiểm thử", ngay_bat_dau=(date.today() - timedelta(days=60)).isoformat(), han_ket_thuc=(date.today() + timedelta(days=60)).isoformat())
        self.ql.them_thanh_vien_du_an(self.da, "lead")
        self.ql.them_thanh_vien_du_an(self.da, "worker")
        self.ql.cap_quyen_truong_nhom(self.da, "lead")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker")

    def tao(self, ma="CV-001", nguoi="worker", han=None):
        hom_nay = date.today()
        return self.ql.tao_cong_viec(self.da, {
            "ma_cong_viec": ma, "tieu_de": "Việc thử", "nguoi_phu_trach": nguoi,
            "ngay_bat_dau": (hom_nay-timedelta(days=10)).isoformat(),
            "ngay_ket_thuc": han or (hom_nay-timedelta(days=1)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"})

    def test_duyet_viec_va_nhom(self):
        self.ql.dang_nhap("worker", "123456")
        cv = self.tao()
        self.assertEqual(cv.trang_thai_duyet, "cho_duyet")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.chuyen_trang_thai(self.da, cv.ma_cong_viec, "Đang làm")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_cong_viec(self.da, cv.ma_cong_viec)
        self.assertEqual(cv.trang_thai_duyet, "da_duyet")

    def test_leader_can_admin_duyet(self):
        self.ql.dang_nhap("lead", "123456")
        cv = self.tao(nguoi="lead")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.duyet_cong_viec(self.da, cv.ma_cong_viec)
        self.ql.dang_nhap("admin", "123456")
        self.ql.duyet_cong_viec(self.da, cv.ma_cong_viec)

    def test_gia_han_toi_da_ba_lan(self):
        cv = self.tao()
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec,
                                (date.today()+timedelta(days=5)).isoformat(), "Cần thêm thời gian")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_gia_han(self.da, cv.ma_cong_viec)
        self.assertEqual(len(cv.lich_su_gia_han), 1)
        for lan in (2, 3):
            cv.ngay_ket_thuc = (date.today()-timedelta(days=1)).isoformat()
            self.ql.dang_nhap("worker", "123456")
            self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec,
                                    (date.today()+timedelta(days=5+lan)).isoformat(), "Cần thêm thời gian")
            self.ql.dang_nhap("lead", "123456")
            self.ql.duyet_gia_han(self.da, cv.ma_cong_viec)
        self.assertEqual(len(cv.lich_su_gia_han), 3)
        cv.ngay_ket_thuc = (date.today()-timedelta(days=1)).isoformat()
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec,
                                    (date.today()+timedelta(days=20)).isoformat(), "Lần thứ tư")

    def test_huy_va_khoi_phuc_khong_mat_du_lieu(self):
        cv = self.tao()
        self.ql.huy_cong_viec(self.da, cv.ma_cong_viec, "Không còn cần")
        self.assertEqual(cv.trang_thai, "Đã hủy")
        self.assertIs(self.da.tim_cong_viec_theo_ma(cv.ma_cong_viec), cv)
        self.ql.khoi_phuc_cong_viec(self.da, cv.ma_cong_viec)
        self.assertEqual(cv.trang_thai, "Cần làm")

    def test_khong_go_thanh_vien_con_viec(self):
        self.tao()
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.xoa_thanh_vien_du_an(self.da, "worker")

    def test_go_thanh_vien_da_hoan_thanh_giu_lich_su(self):
        cv = self.tao()
        cv.trang_thai = "Hoàn thành"
        self.ql.xoa_thanh_vien_du_an(self.da, "worker")
        self.assertIn("worker", self.da.thanh_vien_da_roi)
        self.assertEqual(cv.nguoi_phu_trach, "worker")
        self.assertIn(cv, self.da.cong_viec)

    def test_mo_lai_can_leader_duyet(self):
        cv = self.tao()
        cv.trang_thai = "Hoàn thành"
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.chuyen_trang_thai(self.da, cv.ma_cong_viec, "Cần làm")
        self.ql.yeu_cau_mo_lai(self.da, cv.ma_cong_viec, "Cần sửa lại")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_mo_lai(self.da, cv.ma_cong_viec)
        self.assertEqual(cv.trang_thai, "Cần làm")

    def test_khoa_tai_khoan(self):
        self.ql.dat_khoa_tai_khoan("lead")
        self.ql.dang_xuat()
        from exceptions import XacThucThatBaiError
        with self.assertRaises(XacThucThatBaiError):
            self.ql.dang_nhap("lead", "123456")

    def test_leader_chi_them_go_thanh_vien_nhom_minh(self):
        self.ql.dang_ky("newbie", "123456", "New", "newbie@test.vn")
        self.ql.dang_nhap("lead", "123456")
        self.ql.them_thanh_vien_du_an(self.da, "newbie")
        self.assertIn("newbie", self.da.nhom["lead"])
        self.ql.xoa_thanh_vien_du_an(self.da, "newbie")
        self.assertIn("newbie", self.da.thanh_vien_da_roi)

    def test_viec_bi_tu_choi_duoc_gui_lai(self):
        self.ql.dang_nhap("worker", "123456")
        cv = self.tao()
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_cong_viec(self.da, cv.ma_cong_viec, False)
        self.assertEqual(cv.trang_thai_duyet, "tu_choi")
        self.ql.dang_nhap("worker", "123456")
        self.ql.gui_lai_cong_viec(self.da, cv.ma_cong_viec)
        self.assertEqual(cv.trang_thai_duyet, "cho_duyet")

    def test_luu_lai_metadata_sau_khi_doc_json(self):
        cv = self.tao()
        self.ql.huy_cong_viec(self.da, cv.ma_cong_viec, "Lỗi yêu cầu")
        moi = QuanLyKanban(os.path.join(self.tmp.name, "du_an.json"),
                           os.path.join(self.tmp.name, "users.json"))
        da = moi.tim_du_an_theo_ma("DA-999")
        self.assertEqual(da.tim_cong_viec_theo_ma("CV-001").trang_thai, "Đã hủy")
        self.assertIn("lead", da.nhom)

    def test_audit_file_chi_noi_them(self):
        self.tao()
        audit = self.ql.bo_luu_tru.ten_file_nhat_ky + "l"
        self.assertTrue(os.path.exists(audit))
        with open(audit, encoding="utf-8") as f:
            before = f.read()
        self.ql.huy_cong_viec(self.da, "CV-001", "Lỗi yêu cầu")
        with open(audit, encoding="utf-8") as f:
            after = f.read()
        self.assertTrue(after.startswith(before))

    def test_chuyen_nhom_va_thu_hoi_leader(self):
        self.ql.dang_ky("lead2", "123456", "Leader 2", "lead2@test.vn")
        self.ql.them_thanh_vien_du_an(self.da, "lead2")
        self.ql.cap_quyen_truong_nhom(self.da, "lead2")
        self.ql.chuyen_thanh_vien_nhom(self.da, "worker", "lead2")
        self.assertNotIn("worker", self.da.nhom["lead"])
        self.assertIn("worker", self.da.nhom["lead2"])
        self.ql.thu_hoi_quyen_truong_nhom("lead")
        self.assertNotIn("lead", self.da.nhom)
        self.ql.chuyen_thanh_vien_nhom(self.da, "worker", None)
        self.assertNotIn("worker", self.da.nhom["lead2"])

    def test_leader_ban_giao_viec_trong_nhom_roi_go_thanh_vien(self):
        self.ql.dang_ky("worker2", "123456", "Worker 2", "worker2@test.vn")
        self.ql.them_thanh_vien_du_an(self.da, "worker2")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker2")
        cv = self.tao(nguoi="worker")
        self.ql.dang_nhap("lead", "123456")
        self.assertTrue(self.ql.kiem_tra_quyen_cong_viec(cv, du_an=self.da))
        self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec, {"nguoi_phu_trach": "worker2"})
        self.assertEqual(cv.nguoi_phu_trach, "worker2")
        self.ql.xoa_thanh_vien_du_an(self.da, "worker")
        self.assertIn("worker", self.da.thanh_vien_da_roi)

    def test_tu_choi_mo_lai_va_gia_han_cho_gui_lai(self):
        cv = self.tao()
        self.ql.dang_nhap("worker", "123456")
        han_moi = (date.today() + timedelta(days=5)).isoformat()
        self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec, han_moi, "Cần thêm thời gian")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_gia_han(self.da, cv.ma_cong_viec, chap_nhan=False)
        self.assertIsNone(cv.yeu_cau_gia_han)
        self.assertEqual(len(cv.lich_su_gia_han), 0)
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec, han_moi, "Gửi lại gia hạn")
        self.assertIsNotNone(cv.yeu_cau_gia_han)

        cv.trang_thai = "Hoàn thành"
        self.ql.yeu_cau_mo_lai(self.da, cv.ma_cong_viec, "Cần kiểm tra lại")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_mo_lai(self.da, cv.ma_cong_viec, chap_nhan=False)
        self.assertIsNone(cv.yeu_cau_mo_lai)
        self.assertEqual(cv.trang_thai, "Hoàn thành")

    def test_khoi_phuc_don_sach_metadata_huy(self):
        cv = self.tao()
        self.ql.huy_cong_viec(self.da, cv.ma_cong_viec, "Hủy tạm")
        self.ql.khoi_phuc_cong_viec(self.da, cv.ma_cong_viec)
        self.assertEqual(cv.ly_do_huy, "")
        self.assertEqual(cv.nguoi_huy, "")
        self.assertEqual(cv.thoi_gian_huy, "")

    def test_duyet_hoan_thanh_cong_viec(self):
        cv = self.tao(nguoi="worker")
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.chuyen_trang_thai(self.da, cv.ma_cong_viec, "Hoàn thành")
        self.ql.chuyen_trang_thai(self.da, cv.ma_cong_viec, "Kiểm tra")
        self.assertEqual(cv.trang_thai, "Kiểm tra")

        # Leader từ chối không lý do bị chặn, có lý do -> về Đang làm
        self.ql.dang_nhap("lead", "123456")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.duyet_hoan_thanh(self.da, cv.ma_cong_viec, chap_nhan=False, ly_do="   ")
        self.ql.duyet_hoan_thanh(self.da, cv.ma_cong_viec, chap_nhan=False, ly_do="Thiếu kiểm thử")
        self.assertEqual(cv.trang_thai, "Đang làm")
        self.assertEqual(cv.ly_do_tu_choi_hoan_thanh, "Thiếu kiểm thử")

        # Chuyển lại sang Kiểm tra -> Leader duyệt -> Hoàn thành (và ghi nhận trễ hạn)
        self.ql.dang_nhap("worker", "123456")
        self.ql.chuyen_trang_thai(self.da, cv.ma_cong_viec, "Kiểm tra")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_hoan_thanh(self.da, cv.ma_cong_viec, chap_nhan=True)
        self.assertEqual(cv.trang_thai, "Hoàn thành")
        self.assertTrue(cv.hoan_thanh_tre)

    def test_leader_khong_duyet_hoan_thanh_cua_minh_hoac_ngoai_nhom_va_admin_tu_duyet(self):
        self.ql.dang_ky("ngoai", "123456", "Ngoai", "ngoai@test.vn")
        self.ql.them_thanh_vien_du_an(self.da, "ngoai")
        cv_lead = self.tao(ma="CV-010", nguoi="lead")
        cv_ngoai = self.tao(ma="CV-011", nguoi="ngoai")
        cv_admin = self.tao(ma="CV-012", nguoi="admin")

        # Admin tự chuyển sang Hoàn thành được
        self.ql.chuyen_trang_thai(self.da, cv_admin.ma_cong_viec, "Hoàn thành")
        self.assertEqual(cv_admin.trang_thai, "Hoàn thành")

        # Leader không tự chuyển việc của mình sang Hoàn thành, không duyệt việc của mình / ngoài nhóm
        self.ql.dang_nhap("lead", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.chuyen_trang_thai(self.da, cv_lead.ma_cong_viec, "Hoàn thành")
        self.ql.chuyen_trang_thai(self.da, cv_lead.ma_cong_viec, "Kiểm tra")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.duyet_hoan_thanh(self.da, cv_lead.ma_cong_viec)

        cv_ngoai.trang_thai = "Kiểm tra"
        with self.assertRaises(KhongCoQuyenError):
            self.ql.duyet_hoan_thanh(self.da, cv_ngoai.ma_cong_viec)

        # Admin duyệt được việc của Leader
        self.ql.dang_nhap("admin", "123456")
        self.ql.duyet_hoan_thanh(self.da, cv_lead.ma_cong_viec)
        self.assertEqual(cv_lead.trang_thai, "Hoàn thành")

    def test_chua_hoan_thanh_va_ban_giao_gia_han_va_du_lieu_cu(self):
        # Chặn khi chưa quá hạn
        cv_con_han = self.tao(ma="CV-020", nguoi="worker", han=(date.today() + timedelta(days=5)).isoformat())
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.danh_dau_chua_hoan_thanh(self.da, cv_con_han.ma_cong_viec, "Quá tải")

        # Quá hạn: chặn thành viên, chặn thiếu lý do
        cv = self.tao(ma="CV-021", nguoi="worker")
        cv.trang_thai = "Đang làm"
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.danh_dau_chua_hoan_thanh(self.da, cv.ma_cong_viec, "Không làm kịp")
        self.ql.dang_nhap("lead", "123456")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.danh_dau_chua_hoan_thanh(self.da, cv.ma_cong_viec, "  ")

        # Leader đánh dấu Chưa hoàn thành thành công; chặn kéo thả trực tiếp ra/vào
        self.ql.danh_dau_chua_hoan_thanh(self.da, cv.ma_cong_viec, "Nhân sự nghỉ phép")
        self.assertEqual(cv.trang_thai, "Chưa hoàn thành")
        self.assertEqual(cv.trang_thai_truoc, "Đang làm")
        self.assertEqual(cv.nguoi_danh_dau, "lead")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.chuyen_trang_thai(self.da, cv.ma_cong_viec, "Đang làm")

        # Bàn giao sang worker2 + gia hạn -> trả về trạng thái trước ("Đang làm")
        self.ql.dang_nhap("admin", "123456")
        self.ql.dang_ky("worker2", "123456", "Worker 2", "w2@test.vn")
        self.ql.them_thanh_vien_du_an(self.da, "worker2")
        self.ql.gan_thanh_vien_nhom(self.da, "lead", "worker2")
        self.ql.dang_nhap("lead", "123456")
        self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec, {"nguoi_phu_trach": "worker2"})
        self.ql.dang_nhap("worker2", "123456")
        han_moi = (date.today() + timedelta(days=4)).isoformat()
        self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec, han_moi, "Nhận bàn giao làm tiếp")
        self.ql.dang_nhap("lead", "123456")
        self.ql.duyet_gia_han(self.da, cv.ma_cong_viec)
        self.assertEqual(cv.trang_thai, "Đang làm")
        self.assertEqual(cv.ngay_ket_thuc, han_moi)

        # Dữ liệu cũ thiếu các trường mới vẫn đọc được
        from models.CongViec import CongViec
        cu = cv.to_dict()
        for k in ("LyDoChuaHoanThanh", "NguoiDanhDau", "ThoiGianDanhDau", "TrangThaiTruoc", "LyDoTuChoiHoanThanh"):
            cu.pop(k, None)
        doc_lai = CongViec.from_dict(cu)
        self.assertEqual(doc_lai.ly_do_chua_hoan_thanh, "")
        self.assertEqual(doc_lai.trang_thai_truoc, "")

    def test_thong_ke_dung_han_tre_han_chua_hoan_thanh_bo_da_huy(self):
        from services.thong_ke import thong_ke_du_an
        han_tuong_lai = (date.today() + timedelta(days=5)).isoformat()
        cv_dung = self.tao(ma="CV-030", nguoi="worker", han=han_tuong_lai)
        cv_tre = self.tao(ma="CV-031", nguoi="worker")
        cv_cht = self.tao(ma="CV-032", nguoi="worker")
        cv_huy = self.tao(ma="CV-033", nguoi="worker")

        self.ql.chuyen_trang_thai(self.da, cv_dung.ma_cong_viec, "Hoàn thành")
        self.ql.chuyen_trang_thai(self.da, cv_tre.ma_cong_viec, "Hoàn thành")
        self.ql.danh_dau_chua_hoan_thanh(self.da, cv_cht.ma_cong_viec, "Thiếu tài nguyên")
        self.ql.huy_cong_viec(self.da, cv_huy.ma_cong_viec, "Hủy bỏ")

        tk = thong_ke_du_an(self.da)
        self.assertEqual(tk["tong"], 3)
        self.assertEqual(tk["hoan_thanh_dung_han"], 1)
        self.assertEqual(tk["hoan_thanh_tre_han"], 1)
        self.assertEqual(tk["trang_thai_chua_hoan_thanh"], 1)
        self.assertNotIn("Đã hủy", tk["theo_trang_thai"])

    def test_sua_thong_tin_nguoi_dung_co_duyet(self):
        from exceptions import XungDotDuLieuError
        # Admin sửa trực tiếp + validate email sai/trùng
        self.ql.sua_thong_tin_nguoi_dung("worker", "Worker Updated", "worker_new@test.vn")
        ds = {u.ten_dang_nhap: u for u in self.ql.lay_danh_sach_nguoi_dung()}
        self.assertEqual((ds["worker"].ho_ten, ds["worker"].email), ("Worker Updated", "worker_new@test.vn"))
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.sua_thong_tin_nguoi_dung("worker", "W", "khong-phai-email")
        with self.assertRaises(XungDotDuLieuError):
            self.ql.sua_thong_tin_nguoi_dung("worker", "W", "lead@test.vn")

        # Thành viên gửi yêu cầu -> chưa đổi ngay, không gửi được 2 yêu cầu cùng lúc
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_sua_thong_tin("Worker Doi Ten", "worker_yc@test.vn")
        ds = {u.ten_dang_nhap: u for u in self.ql.lay_danh_sach_nguoi_dung()}
        self.assertEqual(ds["worker"].ho_ten, "Worker Updated")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.yeu_cau_sua_thong_tin("Lan 2", "worker_yc2@test.vn")

        # Admin từ chối -> giữ nguyên thông tin cũ
        self.ql.dang_nhap("admin", "123456")
        self.assertEqual(len(self.ql.lay_danh_sach_yeu_cau_sua_thong_tin()), 1)
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.duyet_sua_thong_tin("worker", chap_nhan=False, ly_do=" ")
        self.ql.duyet_sua_thong_tin("worker", chap_nhan=False, ly_do="Sai quy ước email")
        ds = {u.ten_dang_nhap: u for u in self.ql.lay_danh_sach_nguoi_dung()}
        self.assertEqual(ds["worker"].ho_ten, "Worker Updated")
        self.assertIsNone(ds["worker"].yeu_cau_sua_thong_tin)

        # Gửi lại rồi Admin duyệt -> áp dụng
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_sua_thong_tin("Worker Chinh Thuc", "worker_ok@test.vn")
        self.ql.dang_nhap("admin", "123456")
        self.ql.duyet_sua_thong_tin("worker", chap_nhan=True)
        ds = {u.ten_dang_nhap: u for u in self.ql.lay_danh_sach_nguoi_dung()}
        self.assertEqual((ds["worker"].ho_ten, ds["worker"].email), ("Worker Chinh Thuc", "worker_ok@test.vn"))

    def test_file_viec_chua_hoan_thanh_jsonl_chi_noi_them(self):
        import json
        cv1 = self.tao(ma="CV-040", nguoi="worker")
        cv2 = self.tao(ma="CV-041", nguoi="worker")
        duong_dan = self.ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh

        self.ql.huy_cong_viec(self.da, cv1.ma_cong_viec, "Không cần làm nữa")
        with open(duong_dan, encoding="utf-8") as f:
            dong_truoc = f.readlines()
        self.assertEqual(len(dong_truoc), 1)

        self.ql.danh_dau_chua_hoan_thanh(self.da, cv2.ma_cong_viec, "Quá hạn lâu")
        with open(duong_dan, encoding="utf-8") as f:
            dong_sau = f.readlines()
        self.assertEqual(len(dong_sau), 2)
        self.assertEqual(dong_sau[0], dong_truoc[0])
        m1, m2 = json.loads(dong_sau[0]), json.loads(dong_sau[1])
        self.assertEqual((m1["hanh_dong"], m1["MaCongViec"], m1["ma_du_an"]), ("huy", "CV-040", "DA-999"))
        self.assertEqual((m2["hanh_dong"], m2["MaCongViec"], m2["ma_du_an"]), ("chua_hoan_thanh", "CV-041", "DA-999"))

    def test_tim_kiem_toan_bo_theo_quyen_du_an(self):
        da2 = self.ql.tao_du_an("DA-888", "Dự án mật")
        self.tao(ma="CV-050", nguoi="worker")
        self.ql.tao_cong_viec(da2, {
            "ma_cong_viec": "CV-051", "tieu_de": "Việc thử bí mật", "nguoi_phu_trach": "admin",
            "ngay_bat_dau": date.today().isoformat(),
            "ngay_ket_thuc": (date.today() + timedelta(days=5)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Cao", "nhan": "Backend",
        })

        # Admin thấy ở cả 2 dự án
        kq_admin = self.ql.tim_kiem_toan_bo("Việc thử")
        self.assertEqual({(d.ma_du_an, c.ma_cong_viec) for d, c in kq_admin},
                         {("DA-999", "CV-050"), ("DA-888", "CV-051")})

        # Thành viên chỉ thấy ở dự án mình tham gia (không thấy DA-888)
        self.ql.dang_nhap("worker", "123456")
        kq_worker = self.ql.tim_kiem_toan_bo("Việc thử")
        self.assertEqual([(d.ma_du_an, c.ma_cong_viec) for d, c in kq_worker], [("DA-999", "CV-050")])

    def test_khong_gia_han_viec_da_huy(self):
        cv = self.tao()  # hạn chót hôm qua -> quá hạn
        self.ql.huy_cong_viec(self.da, cv.ma_cong_viec, "Không còn cần")
        self.ql.dang_nhap("worker", "123456")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec,
                                    (date.today() + timedelta(days=5)).isoformat(), "Xin thêm thời gian")
        self.assertIsNone(cv.yeu_cau_gia_han)

    def test_khong_giao_viec_cho_nguoi_ngoai_du_an(self):
        self.ql.dang_ky("outsider", "123456", "Outsider", "outsider@test.vn")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.tao(ma="CV-002", nguoi="outsider")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.tao(ma="CV-003", nguoi="khong_ton_tai")
        cv = self.tao(ma="CV-004", nguoi="worker")
        with self.assertRaises(DuLieuKhongHopLeError):
            self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec, {"nguoi_phu_trach": "outsider"})
        self.assertEqual(cv.nguoi_phu_trach, "worker")
        # Quản trị viên vẫn được nhận việc dù không nằm trong danh sách thành viên
        self.tao(ma="CV-005", nguoi="admin")

    def test_huy_viec_xoa_yeu_cau_dang_cho(self):
        cv = self.tao()
        self.ql.dang_nhap("worker", "123456")
        self.ql.yeu_cau_gia_han(self.da, cv.ma_cong_viec,
                                (date.today() + timedelta(days=5)).isoformat(), "Cần thêm thời gian")
        self.ql.dang_nhap("admin", "123456")
        self.ql.huy_cong_viec(self.da, cv.ma_cong_viec, "Không còn cần")
        self.ql.khoi_phuc_cong_viec(self.da, cv.ma_cong_viec)
        self.assertIsNone(cv.yeu_cau_gia_han)
        self.assertIsNone(cv.yeu_cau_mo_lai)
        with self.assertRaises(KhongCoQuyenError):
            self.ql.duyet_gia_han(self.da, cv.ma_cong_viec)

    # ---- Chặn đổi trạng thái / tạo sai trạng thái ở tầng nghiệp vụ ----
    def test_sua_cong_viec_khong_doi_duoc_trang_thai(self):
        cv = self.tao(han=(date.today() + timedelta(days=5)).isoformat())  # admin tạo nên đã duyệt
        for nguoi in ("admin", "worker"):
            self.ql.dang_nhap(nguoi, "123456")
            for ten_truong in ("trang_thai", "TrangThai"):
                for tt in ("Hoàn thành", "Chưa hoàn thành", "Đã hủy", "Đang làm"):
                    with self.assertRaises(KhongCoQuyenError, msg=f"{nguoi}/{ten_truong}/{tt}"):
                        self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec, {ten_truong: tt})
        self.assertEqual(cv.trang_thai, "Cần làm")
        self.assertEqual(cv.ly_do_chua_hoan_thanh, "")

    def test_sua_cong_viec_giu_nguyen_trang_thai_van_duoc(self):
        cv = self.tao(han=(date.today() + timedelta(days=5)).isoformat())  # admin tạo nên đã duyệt
        self.ql.cap_nhat_cong_viec(self.da, cv.ma_cong_viec,
                                   {"tieu_de": "Tiêu đề mới", "trang_thai": "Cần làm"})
        self.assertEqual((cv.tieu_de, cv.trang_thai), ("Tiêu đề mới", "Cần làm"))

    def test_tao_cong_viec_khong_nhan_chua_hoan_thanh_hoac_da_huy(self):
        for tt in ("Chưa hoàn thành", "Đã hủy"):
            with self.assertRaises(DuLieuKhongHopLeError):
                self.ql.tao_cong_viec(self.da, {
                    "ma_cong_viec": "CV-077", "tieu_de": "Việc sai trạng thái",
                    "nguoi_phu_trach": "worker",
                    "ngay_bat_dau": date.today().isoformat(),
                    "ngay_ket_thuc": (date.today() + timedelta(days=3)).isoformat(),
                    "trang_thai": tt, "muc_uu_tien": "Thấp", "nhan": "Backend"})
            self.assertIsNone(self.da.tim_cong_viec_theo_ma("CV-077"))
    def test_tao_cong_viec_chi_o_can_lam_ke_ca_quan_tri(self):
        # Quản trị viên cũng không được tạo việc mới ở cột khác "Cần làm"
        for tt in ("Đang làm", "Kiểm tra", "Hoàn thành"):
            with self.assertRaises(DuLieuKhongHopLeError):
                self.ql.tao_cong_viec(self.da, {
                    "ma_cong_viec": "CV-078", "tieu_de": "Việc sai cột",
                    "nguoi_phu_trach": "worker",
                    "ngay_bat_dau": date.today().isoformat(),
                    "ngay_ket_thuc": (date.today() + timedelta(days=3)).isoformat(),
                    "trang_thai": tt, "muc_uu_tien": "Thấp", "nhan": "Backend"})
            self.assertIsNone(self.da.tim_cong_viec_theo_ma("CV-078"))
    def test_khong_xoa_trang_ho_ten_email(self):
        # Admin sửa trực tiếp
        for ho_ten, email in (("", "worker@test.vn"), ("   ", "worker@test.vn"),
                              ("Worker", ""), ("Worker", "   ")):
            with self.assertRaises(DuLieuKhongHopLeError):
                self.ql.sua_thong_tin_nguoi_dung("worker", ho_ten, email)
        ds = {u.ten_dang_nhap: u for u in self.ql.lay_danh_sach_nguoi_dung()}
        self.assertEqual((ds["worker"].ho_ten, ds["worker"].email), ("Worker", "worker@test.vn"))
        # Thành viên gửi yêu cầu rỗng -> bị chặn, không tạo yêu cầu chờ duyệt
        self.ql.dang_nhap("worker", "123456")
        for ho_ten, email in (("", "worker@test.vn"), ("Worker", "")):
            with self.assertRaises(DuLieuKhongHopLeError):
                self.ql.yeu_cau_sua_thong_tin(ho_ten, email)
        self.ql.dang_nhap("admin", "123456")
        self.assertEqual(self.ql.lay_danh_sach_yeu_cau_sua_thong_tin(), [])

    def test_cap_leader_go_khoi_nhom_cu(self):
        self.assertIn("worker", self.da.nhom["lead"])
        self.ql.cap_quyen_truong_nhom(self.da, "worker")
        self.assertNotIn("worker", self.da.nhom["lead"])
        self.assertEqual(self.da.nhom["worker"], [])
        ql2 = QuanLyKanban(os.path.join(self.tmp.name, "du_an.json"),
                           os.path.join(self.tmp.name, "users.json"))
        da2 = ql2.tim_du_an_theo_ma("DA-999")
        self.assertNotIn("worker", da2.nhom["lead"])
        self.assertIn("worker", da2.nhom)
        self.ql.dang_nhap("worker", "123456")
        cv = self.tao("CV-050", nguoi="worker")
        self.ql.dang_nhap("lead", "123456")
        with self.assertRaises(KhongCoQuyenError):
            self.ql.duyet_cong_viec(self.da, cv.ma_cong_viec)

    def test_cap_leader_loi_luu_thi_rollback_nhom(self):
        with mock.patch.object(self.ql.du_an_service, "luu_du_lieu", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.ql.cap_quyen_truong_nhom(self.da, "worker")
        self.assertIn("worker", self.da.nhom["lead"])
        self.assertNotIn("worker", self.da.nhom)


    def test_leader_tao_viec_cho_nhom_minh_duoc_duyet_luon(self):
        self.ql.dang_nhap("lead", "123456")
        cv = self.tao("CV-060", nguoi="worker")
        self.assertEqual(cv.trang_thai_duyet, "da_duyet")
        self.ql.dang_nhap("worker", "123456")
        self.ql.chuyen_trang_thai(self.da, cv.ma_cong_viec, "Đang làm")   # việc đã duyệt thì làm được ngay
        self.assertEqual(cv.trang_thai, "Đang làm")

    def test_leader_tu_giao_cho_minh_va_thanh_vien_tao_van_cho_duyet(self):
        self.ql.dang_nhap("lead", "123456")
        cv_lead = self.tao("CV-061", nguoi="lead")
        self.assertEqual(cv_lead.trang_thai_duyet, "cho_duyet")
        self.ql.dang_nhap("worker", "123456")
        cv_worker = self.tao("CV-062", nguoi="worker")
        self.assertEqual(cv_worker.trang_thai_duyet, "cho_duyet")


if __name__ == "__main__":
    unittest.main()
