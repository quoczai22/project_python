"""Popup cho tính năng mở rộng đợt 1: sao chép / chuyển thẻ sang dự án khác, lưu trữ và khôi phục dự án."""
import tkinter as tk
from tkinter import ttk, messagebox

from exceptions import KanbanException
from ui.styles import theme
from ui.dialogs.confirm_dialog import xac_nhan


def _ChonDuAnPopup(parent, tieuDe, danhSachDuAn, maMacDinh=None):
    """Hộp thoại chọn một dự án; trả về đối tượng dự án hoặc None nếu hủy."""
    if not danhSachDuAn:
        messagebox.showinfo(tieuDe, "Không có dự án nào phù hợp để chọn.", parent=parent)
        return None
    hop = tk.Toplevel(parent)
    hop.title(tieuDe)
    hop.configure(bg=theme.MAU_THE, padx=16, pady=12)
    hop.transient(parent)
    hop.resizable(False, False)
    nhanHienThi = [f"{da.ma_du_an} - {da.ten_du_an}" for da in danhSachDuAn]
    viTriMacDinh = next((i for i, da in enumerate(danhSachDuAn) if da.ma_du_an == maMacDinh), 0)
    tk.Label(hop, text="Dự án đích:", bg=theme.MAU_THE, font=theme.FONT_DAM, anchor="w").pack(fill="x")
    bienChon = tk.StringVar(value=nhanHienThi[viTriMacDinh])
    ttk.Combobox(hop, textvariable=bienChon, values=nhanHienThi, state="readonly", width=44).pack(fill="x", pady=(2, 10))
    ketQua = {"duAn": None}

    def DongY():
        ketQua["duAn"] = danhSachDuAn[nhanHienThi.index(bienChon.get())]
        hop.destroy()

    hangNut = tk.Frame(hop, bg=theme.MAU_THE)
    hangNut.pack(fill="x")
    theme.tao_nut_chinh(hangNut, text="Đồng ý", command=DongY, width=90, height=32).pack(side="right")
    theme.tao_nut_phu(hangNut, text="Hủy", command=hop.destroy, width=80, height=32).pack(side="right", padx=(0, 8))
    hop.bind("<Return>", lambda _e: DongY())
    hop.bind("<Escape>", lambda _e: hop.destroy())
    hop.wait_visibility()
    hop.grab_set()
    parent.wait_window(hop)
    return ketQua["duAn"]


def _DuAnCoTheMo(ql):
    return [da for da in ql.LayDanhSachDuAnDangHoatDong() if ql.kiem_tra_quyen_du_an(da)]


def SaoChepThePopup(parent, ql, duAn, congViec, veLaiCb=None):
    if duAn is None or congViec is None:
        return
    duAnDich = _ChonDuAnPopup(parent, f"Sao chép {congViec.ma_cong_viec}", _DuAnCoTheMo(ql), duAn.ma_du_an)
    if duAnDich is None:
        return
    try:
        banSao = ql.SaoChepCongViec(duAn, congViec.ma_cong_viec, duAnDich)
    except KanbanException as loi:
        messagebox.showerror("Không sao chép được", loi.thong_diep, parent=parent)
        return
    ghiChu = " (đang chờ duyệt)" if banSao.trang_thai_duyet != "da_duyet" else ""
    messagebox.showinfo("Đã sao chép", f"Đã tạo {banSao.ma_cong_viec} trong {duAnDich.ma_du_an}{ghiChu}.", parent=parent)
    if veLaiCb:
        veLaiCb()


def ChuyenTheSangDuAnPopup(parent, ql, duAn, congViec, veLaiCb=None):
    if duAn is None or congViec is None:
        return
    danhSach = [da for da in _DuAnCoTheMo(ql) if da.ma_du_an != duAn.ma_du_an]
    duAnDich = _ChonDuAnPopup(parent, f"Chuyển {congViec.ma_cong_viec} sang dự án khác", danhSach)
    if duAnDich is None:
        return
    maCu = congViec.ma_cong_viec
    try:
        daChuyen = ql.ChuyenCongViecSangDuAn(duAn, maCu, duAnDich)
    except KanbanException as loi:
        messagebox.showerror("Không chuyển được", loi.thong_diep, parent=parent)
        return
    doiMa = f" với mã mới {daChuyen.ma_cong_viec}" if daChuyen.ma_cong_viec != maCu else ""
    canhBao = duAnDich.khoang_ngay_viec_sai(daChuyen.ngay_bat_dau, daChuyen.ngay_ket_thuc)
    canhBao = f"\n\nLưu ý: {canhBao}. Hãy chỉnh lại ngày của việc." if canhBao else ""
    messagebox.showinfo("Đã chuyển", f"Đã chuyển {maCu} sang {duAnDich.ma_du_an}{doiMa}.{canhBao}", parent=parent)
    if veLaiCb:
        veLaiCb()


def LuuTruDuAnPopup(parent, ql, duAn, napLaiCb=None):
    if duAn is None:
        return
    if not xac_nhan(parent, f"Lưu trữ dự án '{duAn.ma_du_an} — {duAn.ten_du_an}'?\n"
                            "Dự án sẽ ẩn khỏi bảng và chỉ đọc cho tới khi được khôi phục.", nguy_hiem=False):
        return
    try:
        ql.LuuTruDuAn(duAn.ma_du_an)
    except KanbanException as loi:
        messagebox.showerror("Không lưu trữ được", loi.thong_diep, parent=parent)
        return
    if napLaiCb:
        napLaiCb()


class DuAnLuuTruDialog(tk.Toplevel):
    """Danh sách dự án đã lưu trữ; admin có thể khôi phục."""

    def __init__(self, parent, ql, khiKhoiPhuc=None):
        super().__init__(parent)
        self.ql = ql
        self.khiKhoiPhuc = khiKhoiPhuc
        self.title("Dự án đã lưu trữ")
        self.configure(bg=theme.MAU_THE, padx=16, pady=12)
        self.transient(parent)
        self.cay = ttk.Treeview(self, columns=("ten", "nguoi", "luc"), show="tree headings", height=10)
        self.cay.heading("#0", text="Mã")
        self.cay.column("#0", width=90)
        for cot, tieuDe, rong in (("ten", "Tên dự án", 220), ("nguoi", "Người lưu trữ", 110), ("luc", "Thời gian", 150)):
            self.cay.heading(cot, text=tieuDe)
            self.cay.column(cot, width=rong)
        self.cay.pack(fill="both", expand=True)
        hangNut = tk.Frame(self, bg=theme.MAU_THE)
        hangNut.pack(fill="x", pady=(10, 0))
        theme.tao_nut_phu(hangNut, text="Đóng", command=self.destroy, width=80, height=32).pack(side="right")
        laAdmin = bool(ql.nguoi_dung_hien_tai and ql.nguoi_dung_hien_tai.vai_tro == "quan_tri")
        self.btnKhoiPhuc = theme.tao_nut_chinh(hangNut, text="Khôi phục", command=self.KhoiPhuc, width=100, height=32,
                                               state="normal" if laAdmin else "disabled")
        self.btnKhoiPhuc.pack(side="right", padx=(0, 8))
        self.VeLai()

    def VeLai(self):
        self.cay.delete(*self.cay.get_children())
        for da in self.ql.LayDanhSachDuAnDaLuuTru():
            self.cay.insert("", "end", iid=da.ma_du_an, text=da.ma_du_an,
                            values=(da.ten_du_an, da.nguoi_luu_tru, da.thoi_gian_luu_tru.replace("T", " ")))

    def KhoiPhuc(self):
        chon = self.cay.selection()
        if not chon:
            return
        try:
            self.ql.KhoiPhucDuAn(chon[0])
        except KanbanException as loi:
            messagebox.showerror("Không khôi phục được", loi.thong_diep, parent=self)
            return
        self.VeLai()
        if self.khiKhoiPhuc:
            self.khiKhoiPhuc(chon[0])
