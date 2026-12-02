import asyncio
import json
import os
import tempfile
import threading
import time
import unittest
import tkinter as tk
from datetime import date, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from lan_server import MayChuKanban
from services.BoLuuTru.BoLuuTruMock import BoLuuTruMock
from services.lan_client import LanClient, LoiLan
from services.lan_remote import QuanLyKanbanLan
from services.lan_remote import BoLuuTruLan
from exceptions import LoiLuuTruError, XacThucThatBaiError, XungDotDuLieuError


class TestLanServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        data = self.tmp.name
        with open(os.path.join(data, "du_an.json"), "w", encoding="utf-8") as f:
            json.dump([], f)
        BoLuuTruMock(os.path.join(data, "du_an.json"),
                      os.path.join(data, "du_lieu_moc.json")).doc_danh_sach_thanh_vien()
        self.server = MayChuKanban(("127.0.0.1", 0), data)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def call(self, path, body=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(self.url + path,
                          data=json.dumps(body).encode() if body is not None else None,
                          headers=headers)
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def test_hai_client_dung_chung_du_lieu(self):
        self.assertEqual(self.call("/health")[0], 200)
        self.assertEqual(self.call("/api/v1/projects")[0], 401)
        _, a = self.call("/api/v1/login", {"ten_dang_nhap": "admin", "mat_khau": "123456"})
        _, b = self.call("/api/v1/login", {"ten_dang_nhap": "admin", "mat_khau": "123456"})
        self.assertNotEqual(a["token"], b["token"])
        status, _ = self.call("/api/v1/projects", {"ma_du_an": "DA-901", "ten_du_an": "LAN"}, a["token"])
        self.assertEqual(status, 201)
        status, result = self.call("/api/v1/projects", token=b["token"])
        self.assertEqual(status, 200)
        self.assertEqual(result["du_an"][0]["MaDuAn"], "DA-901")
        status, result = self.call("/api/v1/events?since=0", token=b["token"])
        self.assertEqual(status, 200)
        self.assertEqual(result["su_kien"][0]["tai_nguyen"], "du_an")
        hom_nay = date.today()
        cong_viec = {
            "ma_cong_viec": "CV-001", "tieu_de": "Việc LAN", "nguoi_phu_trach": "admin",
            "ngay_bat_dau": hom_nay.isoformat(),
            "ngay_ket_thuc": (hom_nay + timedelta(days=2)).isoformat(),
            "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend",
        }
        status, _ = self.call("/api/v1/projects/DA-901/tasks",
                              {"du_lieu": cong_viec, "la_cong_viec_khan": False}, a["token"])
        self.assertEqual(status, 201)
        status, result = self.call("/api/v1/projects/DA-901/tasks", token=b["token"])
        self.assertEqual(status, 200)
        self.assertEqual(result["cong_viec"][0]["MaCongViec"], "CV-001")
        self.assertEqual(self.call("/api/v1/events?since=0", token=b["token"])[1]["so_thu_tu"], 2)
        with open(os.path.join(self.tmp.name, "du_an.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)[0]["MaDuAn"], "DA-901")

    def test_tu_choi_mat_khau_sai_va_du_lieu_sai(self):
        self.assertEqual(self.call("/api/v1/login", {"ten_dang_nhap": "admin", "mat_khau": "sai"})[0], 401)
        _, login = self.call("/api/v1/login", {"ten_dang_nhap": "admin", "mat_khau": "123456"})
        self.assertEqual(self.call("/api/v1/projects", {"ma_du_an": "../x", "ten_du_an": "Sai"},
                                   login["token"])[0], 400)
        _, thanh_vien = self.call("/api/v1/login", {"ten_dang_nhap": "khoa", "mat_khau": "123456"})
        self.assertEqual(self.call("/api/v1/projects", {"ma_du_an": "DA-902", "ten_du_an": "Cam"},
                                   thanh_vien["token"])[0], 403)
        self.assertEqual(self.call("/api/v1/projects", token=thanh_vien["token"])[1]["du_an"], [])
        self.assertEqual(self.call("/api/v1/users", {"ten_dang_nhap": "x"},
                                   thanh_vien["token"])[0], 403)

    def test_client_sdk_theo_doi_thay_doi(self):
        a, b = LanClient(self.url), LanClient(self.url)
        a.dang_nhap("admin", "123456")
        b.dang_nhap("admin", "123456")
        self.assertEqual(b.lay_du_an(), [])
        self.assertEqual(b.lay_su_kien()["su_kien"], [])
        a.tao_du_an("DA-903", "Chung")
        self.assertEqual(b.lay_su_kien()["su_kien"][0]["ma_du_an"], "DA-903")
        self.assertEqual(b.lay_du_an()[0]["TenDuAn"], "Chung")
        b.dang_xuat()
        with self.assertRaises(LoiLan):
            b.lay_du_an()

    def test_admin_them_thanh_vien_nhan_viec_chung(self):
        admin, member = LanClient(self.url), LanClient(self.url)
        admin.dang_nhap("admin", "123456")
        member.dang_nhap("khoa", "123456")
        admin.tao_du_an("DA-906", "Nhóm")
        self.assertEqual(member.lay_du_an(), [])
        admin.them_thanh_vien("DA-906", "khoa")
        self.assertEqual(member.lay_du_an()[0]["MaDuAn"], "DA-906")
        self.assertTrue(any(e["tai_nguyen"] == "thanh_vien"
                            for e in member.lay_su_kien()["su_kien"]))

    def test_websocket_phat_sau_khi_luu(self):
        from websockets.asyncio.client import connect

        port = self.server.bat_dau_websocket("127.0.0.1", 0)
        self.addCleanup(self.server.dung_websocket)
        a = LanClient(self.url)
        a.dang_nhap("admin", "123456")

        async def kiem_tra():
            async with connect(f"ws://127.0.0.1:{port}") as ws:
                await ws.send(json.dumps({"token": a.token}))
                self.assertEqual(json.loads(await ws.recv())["loai"], "san_sang")
                await asyncio.to_thread(a.tao_du_an, "DA-904", "Qua WebSocket")
                tin = json.loads(await asyncio.wait_for(ws.recv(), 3))
                self.assertEqual(tin["ma_du_an"], "DA-904")
                self.assertEqual(tin["loai"], "du_lieu_thay_doi")

        asyncio.run(kiem_tra())

    def test_websocket_khong_lo_du_an_khong_co_quyen(self):
        from websockets.asyncio.client import connect

        port = self.server.bat_dau_websocket("127.0.0.1", 0)
        self.addCleanup(self.server.dung_websocket)
        admin, member = LanClient(self.url), LanClient(self.url)
        admin.dang_nhap("admin", "123456")
        member.dang_nhap("khoa", "123456")

        async def kiem_tra():
            async with connect(f"ws://127.0.0.1:{port}") as ws:
                await ws.send(json.dumps({"token": member.token}))
                await ws.recv()
                await asyncio.to_thread(admin.tao_du_an, "DA-905", "Riêng")
                with self.assertRaises(asyncio.TimeoutError):
                    await asyncio.wait_for(ws.recv(), 0.2)

        asyncio.run(kiem_tra())

    def test_websocket_tu_choi_token_sai(self):
        from websockets.asyncio.client import connect
        from websockets.exceptions import ConnectionClosedError

        port = self.server.bat_dau_websocket("127.0.0.1", 0)
        self.addCleanup(self.server.dung_websocket)

        async def kiem_tra():
            async with connect(f"ws://127.0.0.1:{port}") as ws:
                await ws.send(json.dumps({"token": "sai"}))
                with self.assertRaises(ConnectionClosedError):
                    await ws.recv()

        asyncio.run(kiem_tra())

    def test_rpc_kiem_quyen_va_snapshot_khong_lo_mat_khau(self):
        admin, member = LanClient(self.url), LanClient(self.url)
        admin.dang_nhap("admin", "123456")
        member.dang_nhap("khoa", "123456")
        self.assertEqual(member._goi("/api/v1/snapshot")["du_an"], [])
        admin.tao_du_an("DA-907", "RPC")
        admin.them_thanh_vien("DA-907", "khoa")
        snap = member._goi("/api/v1/snapshot")
        self.assertEqual(snap["du_an"][0]["MaDuAn"], "DA-907")
        self.assertNotIn("mat_khau", json.dumps(snap))
        with self.assertRaises(LoiLan) as cm:
            member._goi("/api/v1/rpc", {"lenh": "xoa_du_an", "args": ["DA-907"], "kwargs": {},
                                             "base_revision": snap["so_thu_tu"]})
        self.assertEqual(cm.exception.ma_http, 403)
        with self.assertRaises(LoiLan):
            member._goi("/api/v1/rpc", {"lenh": "ap_dung_binh_luan_tu_xa", "args": [], "kwargs": {},
                                             "base_revision": snap["so_thu_tu"]})
        hom_nay = date.today()
        data = {"ma_cong_viec": "CV-001", "tieu_de": "Việc của Khoa", "nguoi_phu_trach": "khoa",
                "ngay_bat_dau": hom_nay.isoformat(), "ngay_ket_thuc": (hom_nay + timedelta(days=1)).isoformat(),
                "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"}
        result = member._goi("/api/v1/rpc", {"lenh": "tao_cong_viec",
                                                "args": [{"$du_an": "DA-907"}, data], "kwargs": {},
                                                "base_revision": snap["so_thu_tu"]})
        self.assertEqual(result["ket_qua"]["du_lieu"]["MaCongViec"], "CV-001")

    def test_facade_desktop_hai_may_dung_chung(self):
        admin, member = QuanLyKanbanLan(self.url), QuanLyKanbanLan(self.url)
        self.assertEqual(admin.dang_nhap("admin", "123456").vai_tro, "quan_tri")
        self.assertEqual(member.dang_nhap("khoa", "123456").vai_tro, "thanh_vien")
        du_an = admin.tao_du_an("DA-908", "Desktop LAN")
        admin.them_thanh_vien_du_an(du_an, "khoa")
        member.tai_lai_tu_server()
        self.assertEqual(member.LayDanhSachDuAnDangHoatDong()[0].ma_du_an, "DA-908")
        hom_nay = date.today()
        data = {"ma_cong_viec": "CV-001", "tieu_de": "Việc của Khoa", "nguoi_phu_trach": "khoa",
                "ngay_bat_dau": hom_nay.isoformat(), "ngay_ket_thuc": (hom_nay + timedelta(days=1)).isoformat(),
                "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"}
        member.tao_cong_viec(member.tim_du_an_theo_ma("DA-908"), data)
        admin.tai_lai_tu_server()
        self.assertEqual(admin.tim_du_an_theo_ma("DA-908").danh_sach_cong_viec[0].ma_cong_viec, "CV-001")

    def test_facade_binh_luan_checklist_va_thu_tu(self):
        admin, member = QuanLyKanbanLan(self.url), QuanLyKanbanLan(self.url)
        admin.dang_nhap("admin", "123456")
        member.dang_nhap("khoa", "123456")
        da = admin.tao_du_an("DA-909", "Nghiệp vụ LAN")
        admin.them_thanh_vien_du_an(da, "khoa")
        member.tai_lai_tu_server()
        hom_nay = date.today()
        for i in (1, 2):
            member.tao_cong_viec(member.tim_du_an_theo_ma("DA-909"), {
                "ma_cong_viec": f"CV-00{i}", "tieu_de": f"Việc {i}", "nguoi_phu_trach": "khoa",
                "ngay_bat_dau": hom_nay.isoformat(), "ngay_ket_thuc": (hom_nay + timedelta(days=2)).isoformat(),
                "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"})
        da_member = member.tim_du_an_theo_ma("DA-909")
        member.them_binh_luan_cong_viec(da_member, "CV-001", "Đang xử lý")
        member.ThemMucChecklist(da_member, "CV-001", "Đọc yêu cầu")
        admin.tai_lai_tu_server()
        da_admin = admin.tim_du_an_theo_ma("DA-909")
        cv = da_admin.tim_cong_viec_theo_ma("CV-001")
        self.assertEqual(cv.danh_sach_binh_luan[0].noi_dung, "Đang xử lý")
        self.assertEqual(cv.checklist[0]["NoiDung"], "Đọc yêu cầu")
        da_admin.danh_sach_cong_viec.reverse()
        admin.luu_thu_tu_cong_viec(da_admin)
        member.tai_lai_tu_server()
        self.assertEqual([cv.ma_cong_viec for cv in member.tim_du_an_theo_ma("DA-909").danh_sach_cong_viec],
                         ["CV-002", "CV-001"])

    def test_facade_tu_choi_ghi_de_khi_snapshot_cu(self):
        a, b = QuanLyKanbanLan(self.url), QuanLyKanbanLan(self.url)
        a.dang_nhap("admin", "123456")
        b.dang_nhap("admin", "123456")
        a.tao_du_an("DA-910", "Máy A")
        with self.assertRaises(XungDotDuLieuError):
            b.tao_du_an("DA-911", "Máy B")
        self.assertIsNone(b.tim_du_an_theo_ma("DA-911"))
        self.assertIsNotNone(b.tim_du_an_theo_ma("DA-910"))
        b.tao_du_an("DA-911", "Máy B")
        a.tai_lai_tu_server()
        self.assertEqual(len(a.lay_danh_sach_du_an()), 2)

    def test_giao_dien_chinh_mo_duoc_voi_facade_lan(self):
        try:
            root = tk.Tk()
        except tk.TclError as loi:
            self.skipTest(f"Không có màn hình Tk: {loi}")
        self.addCleanup(root.destroy)
        root.withdraw()
        from ui.main_window import MainWindow

        ql = QuanLyKanbanLan(self.url)
        ql.dang_nhap("admin", "123456")
        da = ql.tao_du_an("DA-913", "Giao diện")
        hom_nay = date.today()
        ql.tao_cong_viec(da, {"ma_cong_viec": "CV-001", "tieu_de": "Thẻ thử nghiệm",
                              "nguoi_phu_trach": "admin", "ngay_bat_dau": hom_nay.isoformat(),
                              "ngay_ket_thuc": (hom_nay + timedelta(days=1)).isoformat(),
                              "trang_thai": "Cần làm", "muc_uu_tien": "Thấp", "nhan": "Backend"})
        cua_so = MainWindow(root, ql)
        cua_so.update_idletasks()
        from ui.dialogs.task_dialog import TaskDialog
        the = cua_so.du_an.danh_sach_cong_viec[0]
        dialog = TaskDialog(cua_so, ql, cua_so.du_an, the, khi_xong=cua_so.ve_lai)
        dialog.update_idletasks()
        dialog.destroy()
        cua_so.destroy()

    def test_giao_dien_tu_cap_nhat_khi_may_khac_tao_du_an(self):
        try:
            root = tk.Tk()
        except tk.TclError as loi:
            self.skipTest(f"Không có màn hình Tk: {loi}")
        self.addCleanup(root.destroy)
        root.withdraw()
        from ui.main_window import MainWindow

        port = self.server.bat_dau_websocket("127.0.0.1", 0)
        self.addCleanup(self.server.dung_websocket)
        may_a = QuanLyKanbanLan(self.url, f"ws://127.0.0.1:{port}")
        may_b = QuanLyKanbanLan(self.url)
        may_a.dang_nhap("admin", "123456")
        may_b.dang_nhap("admin", "123456")
        cua_so = MainWindow(root, may_a)
        self.addCleanup(cua_so.destroy)
        time.sleep(0.3)
        may_b.tao_du_an("DA-914", "Realtime GUI")
        ket_thuc = time.monotonic() + 3
        while time.monotonic() < ket_thuc and may_a.tim_du_an_theo_ma("DA-914") is None:
            root.update()
            time.sleep(0.05)
        self.assertIsNotNone(may_a.tim_du_an_theo_ma("DA-914"))

    def test_facade_luu_tru_du_an_va_tai_khoan(self):
        admin, member = QuanLyKanbanLan(self.url), QuanLyKanbanLan(self.url)
        admin.dang_nhap("admin", "123456")
        member.dang_nhap("khoa", "123456")
        da = admin.tao_du_an("DA-912", "Lưu trữ LAN")
        admin.them_thanh_vien_du_an(da, "khoa")
        admin.LuuTruDuAn("DA-912")
        self.assertEqual(admin.LayDanhSachDuAnDangHoatDong(), [])
        self.assertEqual(admin.LayDanhSachDuAnDaLuuTru()[0].ma_du_an, "DA-912")
        admin.KhoiPhucDuAn("DA-912")
        self.assertEqual(admin.LayDanhSachDuAnDangHoatDong()[0].ma_du_an, "DA-912")
        member.tai_lai_tu_server()
        self.assertEqual(member.LayDanhSachDuAnDangHoatDong()[0].ma_du_an, "DA-912")
        admin.dat_khoa_tai_khoan("khoa", True)
        with self.assertRaises(XacThucThatBaiError):
            member.dang_nhap("khoa", "123456")

    def test_cache_client_khong_ghi_json_nghiep_vu(self):
        bo = BoLuuTruLan()
        for ten in ("du_an.json", "du_lieu_moc.json", "thong_bao.json", "nhat_ky.json"):
            with self.subTest(ten=ten), self.assertRaises(LoiLuuTruError):
                bo.ghi_json(ten, [])


class TestCauHinhLan(unittest.TestCase):
    def test_doc_dia_chi_lan_tu_tham_so(self):
        from main import lay_dia_chi_lan, lay_dia_chi_lan_ws

        argv = ["main.py", "--lan", "http://10.0.0.5:8766"]
        self.assertEqual(lay_dia_chi_lan(argv), "http://10.0.0.5:8766")
        self.assertEqual(lay_dia_chi_lan_ws("http://10.0.0.5:8766", argv), "ws://10.0.0.5:8767")
