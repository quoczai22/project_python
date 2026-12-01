"""Test chép dữ liệu mẫu khi chạy từ file .exe: chỉ chép file còn thiếu, không ghi đè dữ liệu người dùng."""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import main


class TestChuanBiDuLieuDongGoi(unittest.TestCase):
    def setUp(self):
        thuMuc = tempfile.TemporaryDirectory()
        self.addCleanup(thuMuc.cleanup)
        self.goi = os.path.join(thuMuc.name, "meipass", "data")
        self.thuMucExe = os.path.join(thuMuc.name, "exe")
        os.makedirs(self.goi)
        os.makedirs(self.thuMucExe)
        for ten, noiDung in (("chat_cau_hinh.json", '{"url": "mau"}'), ("api_todos.json", "{}")):
            with open(os.path.join(self.goi, ten), "w", encoding="utf-8") as f:
                f.write(noiDung)

    def ChayNhuExe(self):
        with patch.object(sys, "frozen", True, create=True), \
                patch.object(sys, "_MEIPASS", os.path.dirname(self.goi), create=True), \
                patch.object(sys, "executable", os.path.join(self.thuMucExe, "KanbanApp.exe")):
            main.chuan_bi_du_lieu_khi_dong_goi()

    def test_lan_dau_chep_file_mau(self):
        self.ChayNhuExe()
        self.assertEqual(sorted(os.listdir(os.path.join(self.thuMucExe, "data"))),
                         ["api_todos.json", "chat_cau_hinh.json"])

    def test_khong_ghi_de_file_nguoi_dung_da_sua(self):
        dataExe = os.path.join(self.thuMucExe, "data")
        os.makedirs(dataExe)
        with open(os.path.join(dataExe, "chat_cau_hinh.json"), "w", encoding="utf-8") as f:
            f.write('{"url": "cua_toi"}')
        self.ChayNhuExe()
        with open(os.path.join(dataExe, "chat_cau_hinh.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"url": "cua_toi"}')
        self.assertTrue(os.path.exists(os.path.join(dataExe, "api_todos.json")), "File còn thiếu vẫn được chép")

    def test_chay_tu_ma_nguon_thi_bo_qua(self):
        with patch.object(sys, "executable", os.path.join(self.thuMucExe, "python.exe")):
            main.chuan_bi_du_lieu_khi_dong_goi()
        self.assertFalse(os.path.exists(os.path.join(self.thuMucExe, "data")))


if __name__ == "__main__":
    unittest.main()
