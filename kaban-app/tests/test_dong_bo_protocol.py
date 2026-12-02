import unittest

from services.dong_bo_protocol import SuKienDongBo


class TestDongBoProtocol(unittest.TestCase):
    def test_vong_doi_su_kien(self):
        su_kien = SuKienDongBo("evt-1", "DA-001", "cong_viec", "cap_nhat", "CV-002", 1, 42)
        self.assertEqual(SuKienDongBo.giai_ma(su_kien.dong_goi()), su_kien)

    def test_tu_choi_du_lieu_sai_va_mat_khau(self):
        hop_le = SuKienDongBo("evt-1", "DA-001", "cong_viec", "cap_nhat", "CV-002", 1, 42)
        for tin in (
            hop_le.dong_goi()[:-1],
            hop_le.dong_goi().replace('"phien_ban":1', '"phien_ban":2'),
            hop_le.dong_goi().replace('"so_thu_tu":42', '"so_thu_tu":true'),
            hop_le.dong_goi()[:-1] + ',"mat_khau":"secret"}',
            hop_le.dong_goi().replace('"tai_nguyen":"cong_viec"', '"tai_nguyen":{}'),
        ):
            with self.subTest(tin=tin):
                with self.assertRaises(ValueError):
                    SuKienDongBo.giai_ma(tin)

    def test_khong_cho_ma_co_duong_dan(self):
        with self.assertRaises(ValueError):
            SuKienDongBo("evt-1", "../data", "du_an", "tao", "DA-001", 1, 1)
