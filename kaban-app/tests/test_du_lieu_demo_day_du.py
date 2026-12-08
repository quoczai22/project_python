"""Kiểm thử tự động cho công cụ sinh dữ liệu demo đầy đủ (tools/tao_du_lieu_demo_day_du.py).

Chạy từ thư mục kaban-app:
    python -m unittest tests.test_du_lieu_demo_day_du -v

Mọi dữ liệu sinh ra đều nằm trong thư mục tạm, không chạm tới dữ liệu thật của ứng dụng.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from services.QuanLyKaban import QuanLyKanban

THU_MUC_APP = Path(__file__).resolve().parents[1]
CONG_CU_DEMO = "tools/tao_du_lieu_demo_day_du.py"
SEED_MAC_DINH = 20261208
MAT_KHAU_DEMO = "123456"
CAC_TRANG_THAI_BAT_BUOC = {
    "Cần làm",
    "Đang làm",
    "Kiểm tra",
    "Hoàn thành",
    "Chưa hoàn thành",
    "Đã hủy",
}


def chay_cong_cu_demo(thu_muc_dich, seed=SEED_MAC_DINH):
    """Chạy công cụ sinh dữ liệu demo bằng subprocess trong thư mục kaban-app."""
    moi_truong = os.environ.copy()
    moi_truong["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, CONG_CU_DEMO, str(thu_muc_dich), "--seed", str(seed)],
        cwd=str(THU_MUC_APP),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=moi_truong,
    )


def bam_sha256_file(duong_dan):
    """Tính mã băm SHA-256 của một file để phát hiện thay đổi nội dung."""
    with open(duong_dan, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def nap_quan_ly_tu_thu_muc(thu_muc_du_lieu, thu_muc_phu):
    """Nạp QuanLyKanban từ thư mục dữ liệu demo, trỏ file nhật ký và việc chưa hoàn thành vào thư mục tạm."""
    ql = QuanLyKanban(
        os.path.join(thu_muc_du_lieu, "du_an.json"),
        os.path.join(thu_muc_du_lieu, "du_lieu_moc.json"),
    )
    ql.bo_luu_tru.ten_file_nhat_ky = os.path.join(thu_muc_phu, "nhat_ky.json")
    ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = os.path.join(thu_muc_phu, "viec_chua_hoan_thanh.jsonl")
    return ql


def tom_tat_du_lieu(ql):
    """Trả về (số dự án, tổng số việc, phân bố trạng thái) sau khi đăng nhập admin."""
    ql.dang_nhap("admin", MAT_KHAU_DEMO)
    ds_du_an = ql.lay_danh_sach_du_an()
    tat_ca_viec = [cv for da in ds_du_an for cv in da.cong_viec]
    phan_bo_trang_thai = dict(Counter(cv.trang_thai for cv in tat_ca_viec))
    return len(ds_du_an), len(tat_ca_viec), phan_bo_trang_thai


class TestTaoDuLieuDemoDayDu(unittest.TestCase):
    """Kiểm tra công cụ tools/tao_du_lieu_demo_day_du.py sinh dữ liệu hợp lệ và lặp lại được."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.thu_muc_demo = os.path.join(cls.tmp.name, "demo_lan_1")
        cls.thu_muc_demo_lan_2 = os.path.join(cls.tmp.name, "demo_lan_2")
        cls.thu_muc_phu = os.path.join(cls.tmp.name, "phu_tro")
        os.makedirs(cls.thu_muc_phu, exist_ok=True)
        # Chạy song song lần chính và lần lặp lại cùng --seed vào hai thư mục tạm độc lập để tối ưu thời gian CI.
        with ThreadPoolExecutor(max_workers=2) as pool:
            luong_1 = pool.submit(chay_cong_cu_demo, cls.thu_muc_demo, SEED_MAC_DINH)
            luong_2 = pool.submit(chay_cong_cu_demo, cls.thu_muc_demo_lan_2, SEED_MAC_DINH)
            cls.ket_qua_chay = luong_1.result()
            cls.ket_qua_chay_lan_2 = luong_2.result()

    def _nap_quan_ly(self):
        return nap_quan_ly_tu_thu_muc(self.thu_muc_demo, self.thu_muc_phu)

    def test_chay_thanh_cong_va_tao_file_du_lieu(self):
        self.assertEqual(
            self.ket_qua_chay.returncode,
            0,
            f"Công cụ sinh dữ liệu thất bại:\nSTDOUT:\n{self.ket_qua_chay.stdout}\nSTDERR:\n{self.ket_qua_chay.stderr}",
        )
        file_du_an = os.path.join(self.thu_muc_demo, "du_an.json")
        file_tai_khoan = os.path.join(self.thu_muc_demo, "du_lieu_moc.json")
        self.assertTrue(os.path.isfile(file_du_an), "Thiếu file du_an.json")
        self.assertTrue(os.path.isfile(file_tai_khoan), "Thiếu file du_lieu_moc.json")
        self.assertGreater(os.path.getsize(file_du_an), 0)
        self.assertGreater(os.path.getsize(file_tai_khoan), 0)

    def test_nap_du_lieu_so_luong_va_du_trang_thai(self):
        ql = self._nap_quan_ly()
        ql.dang_nhap("admin", MAT_KHAU_DEMO)

        ds_du_an = ql.lay_danh_sach_du_an()
        tat_ca_viec = [cv for da in ds_du_an for cv in da.cong_viec]
        ds_tai_khoan = ql.lay_danh_sach_nguoi_dung()
        cac_trang_thai = {cv.trang_thai for cv in tat_ca_viec}

        self.assertEqual(len(ds_du_an), 6)
        self.assertGreaterEqual(len(tat_ca_viec), 60)
        self.assertGreaterEqual(len(ds_tai_khoan), 20)
        self.assertTrue(
            CAC_TRANG_THAI_BAT_BUOC.issubset(cac_trang_thai),
            f"Thiếu trạng thái: {CAC_TRANG_THAI_BAT_BUOC - cac_trang_thai}",
        )

    def test_du_tinh_huong_duyet_checklist_va_binh_luan(self):
        ql = self._nap_quan_ly()
        ql.dang_nhap("admin", MAT_KHAU_DEMO)
        tat_ca_viec = [cv for da in ql.lay_danh_sach_du_an() for cv in da.cong_viec]

        self.assertTrue(
            any(cv.trang_thai_duyet == "cho_duyet" for cv in tat_ca_viec),
            "Cần có ít nhất 1 việc chờ duyệt tạo (trang_thai_duyet == 'cho_duyet')",
        )
        self.assertTrue(
            any(bool(cv.yeu_cau_mo_lai) for cv in tat_ca_viec),
            "Cần có ít nhất 1 việc có yêu cầu mở lại",
        )
        self.assertTrue(
            any(bool(cv.yeu_cau_gia_han) for cv in tat_ca_viec),
            "Cần có ít nhất 1 việc có yêu cầu gia hạn",
        )
        self.assertTrue(
            any(bool(cv.yeu_cau_bi_tu_choi) for cv in tat_ca_viec),
            "Cần có ít nhất 1 việc có yeu_cau_bi_tu_choi",
        )
        self.assertTrue(
            any(len(cv.checklist) > 0 for cv in tat_ca_viec),
            "Cần có ít nhất 1 việc có checklist",
        )
        self.assertTrue(
            any(len(cv.danh_sach_binh_luan) > 0 for cv in tat_ca_viec),
            "Cần có ít nhất 1 việc có bình luận",
        )

    def test_ngay_moi_viec_nam_trong_khoang_du_an(self):
        ql = self._nap_quan_ly()
        ql.dang_nhap("admin", MAT_KHAU_DEMO)

        cac_loi = []
        for da in ql.lay_danh_sach_du_an():
            for cv in da.cong_viec:
                loi = da.khoang_ngay_viec_sai(cv.ngay_bat_dau, cv.ngay_ket_thuc)
                if loi:
                    cac_loi.append(f"{da.ma_du_an}/{cv.ma_cong_viec}: {loi}")

        self.assertEqual(cac_loi, [], f"Có việc nằm ngoài khoảng ngày dự án: {cac_loi}")

    def test_dang_nhap_va_vai_tro_tai_khoan_demo(self):
        ql = self._nap_quan_ly()

        leader_minh = ql.dang_nhap("leader_minh", MAT_KHAU_DEMO)
        self.assertEqual(leader_minh.vai_tro, "truong_nhom")

        khoa = ql.dang_nhap("khoa", MAT_KHAU_DEMO)
        self.assertEqual(khoa.vai_tro, "thanh_vien")

        anpv = ql.dang_nhap("anpv", MAT_KHAU_DEMO)
        self.assertEqual(anpv.ten_dang_nhap, "anpv")
        self.assertEqual(anpv.vai_tro, "thanh_vien")

    def test_chay_lai_vao_thu_muc_da_co_du_lieu_khong_ghi_de(self):
        file_du_an = os.path.join(self.thu_muc_demo, "du_an.json")
        bam_truoc = bam_sha256_file(file_du_an)

        ket_qua_lai = chay_cong_cu_demo(self.thu_muc_demo, seed=SEED_MAC_DINH)
        bam_sau = bam_sha256_file(file_du_an)

        self.assertNotEqual(
            ket_qua_lai.returncode,
            0,
            "Chạy lại vào thư mục đã có dữ liệu phải thất bại (exit code khác 0)",
        )
        self.assertEqual(bam_truoc, bam_sau, "File du_an.json không được thay đổi khi chạy đè bị từ chối")

    def test_cung_seed_cho_ket_qua_lap_lai(self):
        self.assertEqual(
            self.ket_qua_chay_lan_2.returncode,
            0,
            f"Lần chạy thứ 2 với cùng --seed thất bại:\n{self.ket_qua_chay_lan_2.stderr}",
        )

        ql_1 = self._nap_quan_ly()
        ql_2 = nap_quan_ly_tu_thu_muc(self.thu_muc_demo_lan_2, self.thu_muc_phu)
        self.assertEqual(tom_tat_du_lieu(ql_1), tom_tat_du_lieu(ql_2))


if __name__ == "__main__":
    unittest.main()
