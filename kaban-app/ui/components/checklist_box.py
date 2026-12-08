"""ChecklistBoxComponent: danh sách việc con trong thẻ (thêm, sửa, đánh dấu xong, xóa).

Mọi thay đổi đi qua QuanLyKanban (ThemMucChecklist / DanhDauMucChecklist / SuaMucChecklist / XoaMucChecklist)
nên quyền, trạng thái khóa và Rollback do tầng service xử lý.
"""
import tkinter as tk
from tkinter import simpledialog
import customtkinter as ctk

from ui.styles import theme
from exceptions import KanbanException


class ChecklistBoxComponent(ctk.CTkFrame):
    def __init__(self, master, ql, du_an, cong_viec, co_quyen_sua=True, khi_thay_doi=None, bao_loi_cb=None, **kwargs):
        super().__init__(master, fg_color=theme.MAU_O_NHAP, corner_radius=0,
                         border_width=1, border_color=theme.MAU_VIEN, **kwargs)
        self.ql = ql
        self.duAn = du_an
        self.congViec = cong_viec
        self.coQuyenSua = co_quyen_sua
        self.khiThayDoi = khi_thay_doi
        self.baoLoiCb = bao_loi_cb
        self._DungGiaoDien()
        self.VeLai()
        self._lan_revision = getattr(getattr(ql, "lan_client", None), "snapshot_revision", None)
        self._lan_after = self.after(500, self._DocThayDoiLan) if self._lan_revision is not None else None

    def _DocThayDoiLan(self):
        moi = self.ql.lan_client.snapshot_revision
        if moi != self._lan_revision:
            self._lan_revision = moi
            self.VeLai()
        self._lan_after = self.after(500, self._DocThayDoiLan)

    def destroy(self):
        if self._lan_after is not None:
            try:
                self.after_cancel(self._lan_after)
            except tk.TclError:
                pass
            self._lan_after = None
        super().destroy()

    def _DungGiaoDien(self):
        dauMuc = tk.Frame(self, bg=theme.MAU_O_NHAP)
        dauMuc.pack(fill="x", padx=8, pady=(6, 2))
        self.lblTieuDe = tk.Label(dauMuc, text="Checklist", bg=theme.MAU_O_NHAP, fg=theme.MAU_CHU_NHAN,
                                  font=theme.FONT_DAM, anchor="w")
        self.lblTieuDe.pack(side="left")

        self.lstMuc = tk.Listbox(self, height=4, activestyle="none", font=theme.FONT_CHUAN,
                                 relief="flat", highlightthickness=0, exportselection=False)
        self.lstMuc.pack(fill="x", padx=8)
        self.lstMuc.bind("<Double-Button-1>", lambda _e: self.DaoTrangThaiMucDangChon())

        hangNhap = tk.Frame(self, bg=theme.MAU_O_NHAP)
        hangNhap.pack(fill="x", padx=8, pady=(4, 6))
        self.entMucMoi = ctk.CTkEntry(hangNhap, placeholder_text="Thêm mục mới rồi nhấn Enter...",
                                      height=28, corner_radius=0, font=theme.FONT_CHUAN)
        self.entMucMoi.pack(side="left", fill="x", expand=True)
        self.entMucMoi.bind("<Return>", lambda _e: self.ThemMuc())
        self.btnXoa = theme.tao_nut_phu(hangNhap, text="Xóa mục", command=self.XoaMucDangChon, width=80, height=28)
        self.btnXoa.pack(side="right", padx=(6, 0))
        self.btnSua = theme.tao_nut_phu(hangNhap, text="Sửa nội dung", command=self.SuaMucDangChon,
                                        width=108, height=28)
        self.btnSua.pack(side="right", padx=(6, 0))
        self.btnDanhDau = theme.tao_nut_phu(hangNhap, text="Xong / Chưa", command=self.DaoTrangThaiMucDangChon,
                                            width=96, height=28)
        self.btnDanhDau.pack(side="right", padx=(6, 0))
        self.btnThem = theme.tao_nut_chinh(hangNhap, text="Thêm", command=self.ThemMuc, width=64, height=28)
        self.btnThem.pack(side="right", padx=(6, 0))
        if not self.coQuyenSua:
            for widget in (self.entMucMoi, self.btnThem, self.btnDanhDau, self.btnSua, self.btnXoa):
                widget.configure(state="disabled")

    def VeLai(self):
        self.lstMuc.delete(0, "end")
        for muc in self.congViec.checklist:
            self.lstMuc.insert("end", f"{'☑' if muc['DaXong'] else '☐'}  {muc['NoiDung']}")
        soXong, tongSo = self.congViec.TinhTienDoChecklist()
        self.lblTieuDe.configure(text=f"Checklist ({soXong}/{tongSo})" if tongSo else "Checklist")

    def _MucDangChon(self):
        chon = self.lstMuc.curselection()
        return self.congViec.checklist[chon[0]] if chon else None

    def _ThucHien(self, hanhDong):
        try:
            hanhDong()
        except KanbanException as loi:
            if self.baoLoiCb:
                self.baoLoiCb(loi.thong_diep)
            return False
        self.VeLai()
        if self.khiThayDoi:
            self.khiThayDoi()
        return True

    def ThemMuc(self):
        noiDung = self.entMucMoi.get()
        if self._ThucHien(lambda: self.ql.ThemMucChecklist(self.duAn, self.congViec.ma_cong_viec, noiDung)):
            self.entMucMoi.delete(0, "end")

    def DaoTrangThaiMucDangChon(self):
        muc = self._MucDangChon()
        if muc is None or not self.coQuyenSua:
            return
        viTri = self.lstMuc.curselection()[0]
        if self._ThucHien(lambda: self.ql.DanhDauMucChecklist(
                self.duAn, self.congViec.ma_cong_viec, muc["MaMuc"], not muc["DaXong"])):
            self.lstMuc.selection_set(viTri)

    def SuaMucDangChon(self):
        muc = self._MucDangChon()
        if muc is None or not self.coQuyenSua:
            return
        viTri = self.lstMuc.curselection()[0]
        maMuc = muc["MaMuc"]
        noiDungCu = muc["NoiDung"]
        noiDungMoi = simpledialog.askstring(
            "Sửa nội dung",
            "Nội dung mới của mục checklist:",
            initialvalue=noiDungCu,
            parent=self.winfo_toplevel(),
        )
        if noiDungMoi is None:
            return
        noiDungSach = noiDungMoi.strip()
        if not noiDungSach or noiDungSach == noiDungCu:
            return
        if self._ThucHien(lambda: self.ql.SuaMucChecklist(
                self.duAn, self.congViec.ma_cong_viec, maMuc, noiDungMoi)):
            if viTri < self.lstMuc.size():
                self.lstMuc.selection_set(viTri)

    def XoaMucDangChon(self):
        muc = self._MucDangChon()
        if muc is not None:
            self._ThucHien(lambda: self.ql.XoaMucChecklist(self.duAn, self.congViec.ma_cong_viec, muc["MaMuc"]))
