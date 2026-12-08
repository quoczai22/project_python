"""ThongBaoDialog: xem thông báo của người đang đăng nhập và các việc sắp tới hạn / quá hạn."""
import tkinter as tk
from tkinter import ttk, messagebox

from exceptions import KanbanException
from ui.styles import theme

TEN_LOAI = {
    "giao_viec": "Giao việc", "nhac_ten": "Nhắc tên", "binh_luan": "Bình luận",
    "cho_duyet": "Chờ duyệt", "ket_qua_duyet": "Kết quả duyệt", "trang_thai": "Trạng thái", "sua_thong_tin": "Sửa thông tin",
}


class ThongBaoDialog(tk.Toplevel):
    def __init__(self, parent, ql, khiMoCongViec=None, khiDong=None):
        super().__init__(parent)
        self.ql = ql
        self.khiMoCongViec = khiMoCongViec
        self.khiDong = khiDong
        self.title("Thông báo")
        self.configure(bg=theme.MAU_THE, padx=16, pady=12)
        self.transient(parent)
        self.minsize(720, 480)
        self.protocol("WM_DELETE_WINDOW", self.Dong)
        self.bind("<Escape>", lambda _e: self.Dong())
        self._DungGiaoDien()
        self.VeLai()

    def _TaoBang(self, tieuDe, cot, chieuCao):
        tk.Label(self, text=tieuDe, bg=theme.MAU_THE, fg=theme.MAU_CHU_NHAN,
                 font=theme.FONT_DAM, anchor="w").pack(fill="x", pady=(6, 2))
        khung = tk.Frame(self, bg=theme.MAU_THE)
        khung.pack(fill="both", expand=True)
        bang = ttk.Treeview(khung, columns=[c[0] for c in cot], show="headings", height=chieuCao)
        for ma, nhan, rong in cot:
            bang.heading(ma, text=nhan)
            bang.column(ma, width=rong, stretch=(ma == "noi_dung"))
        thanhCuon = ttk.Scrollbar(khung, orient="vertical", command=bang.yview)
        bang.configure(yscrollcommand=thanhCuon.set)
        bang.pack(side="left", fill="both", expand=True)
        thanhCuon.pack(side="right", fill="y")
        return bang

    def _DungGiaoDien(self):
        self.lblTomTat = tk.Label(self, bg=theme.MAU_THE, fg=theme.MAU_CHU_PHU, font=theme.FONT_NHO, anchor="w")
        self.lblTomTat.pack(fill="x")
        self.bangThongBao = self._TaoBang("Thông báo", [
            ("thoi_gian", "Thời gian", 130), ("loai", "Loại", 100),
            ("nguoi_gui", "Từ", 90), ("noi_dung", "Nội dung", 380)], 10)
        self.bangThongBao.tag_configure("chua_doc", font=theme.FONT_DAM, foreground=theme.MAU_CHU)
        self.bangThongBao.tag_configure("da_doc", foreground=theme.MAU_CHU_PHU)
        self.bangThongBao.bind("<Double-Button-1>", lambda _e: self.MoThongBaoDangChon())

        self.bangHan = self._TaoBang("Việc của bạn sắp tới hạn / quá hạn", [
            ("han", "Hạn", 130), ("du_an", "Dự án", 100), ("ma", "Mã", 90), ("noi_dung", "Công việc", 380)], 4)
        self.bangHan.tag_configure("qua_han", foreground=theme.MAU_LOI)
        self.bangHan.tag_configure("sap_han", foreground=theme.MAU_CANH_BAO)
        self.bangHan.bind("<Double-Button-1>", lambda _e: self.MoViecSapHanDangChon())

        hangNut = tk.Frame(self, bg=theme.MAU_THE)
        hangNut.pack(fill="x", pady=(10, 0))
        theme.tao_nut_phu(hangNut, text="Đóng", command=self.Dong, width=80, height=32).pack(side="right")
        theme.tao_nut_phu(hangNut, text="Đánh dấu tất cả đã đọc", command=self.DanhDauTatCa,
                          width=170, height=32).pack(side="right", padx=(0, 8))
        theme.tao_nut_chinh(hangNut, text="Mở công việc", command=self.MoThongBaoDangChon,
                            width=120, height=32).pack(side="right", padx=(0, 8))

    def VeLai(self):
        self.bangThongBao.delete(*self.bangThongBao.get_children())
        self._thongBaoTheoMa = {}
        danhSach = self.ql.LayThongBaoCuaToi()
        for tb in danhSach:
            self._thongBaoTheoMa[tb["MaThongBao"]] = tb
            self.bangThongBao.insert("", "end", iid=tb["MaThongBao"], tags=("da_doc" if tb.get("DaDoc") else "chua_doc",),
                                     values=(tb.get("ThoiGian", "").replace("T", " "),
                                             TEN_LOAI.get(tb.get("Loai"), tb.get("Loai", "")),
                                             tb.get("NguoiGui", ""), tb.get("NoiDung", "")))
        self.bangHan.delete(*self.bangHan.get_children())
        self._viecSapHan = {}
        viecSapHan = self.ql.LayViecSapToiHan()
        for duAn, congViec, soNgay in viecSapHan:
            iid = f"{duAn.ma_du_an}/{congViec.ma_cong_viec}"
            self._viecSapHan[iid] = (duAn.ma_du_an, congViec.ma_cong_viec)
            moTaHan = f"quá {-soNgay} ngày" if soNgay < 0 else ("hôm nay" if soNgay == 0 else f"còn {soNgay} ngày")
            self.bangHan.insert("", "end", iid=iid, tags=("qua_han" if soNgay < 0 else "sap_han",),
                                values=(f"{congViec.ngay_ket_thuc} ({moTaHan})", duAn.ma_du_an,
                                        congViec.ma_cong_viec, congViec.tieu_de))
        soChuaDoc = sum(1 for tb in danhSach if not tb.get("DaDoc"))
        self.lblTomTat.configure(text=f"{soChuaDoc} thông báo chưa đọc • {len(viecSapHan)} việc sắp tới hạn hoặc quá hạn"
                                      " • Nhấp đúp để mở công việc")

    def _MoCongViec(self, maDuAn, maCongViec):
        if not maDuAn or not maCongViec:
            return
        self.Dong()
        if self.khiMoCongViec:
            self.khiMoCongViec(maDuAn, maCongViec)

    def MoThongBaoDangChon(self):
        chon = self.bangThongBao.selection()
        if not chon:
            return
        thongBao = self._thongBaoTheoMa[chon[0]]
        try:
            self.ql.DanhDauThongBaoDaDoc(thongBao["MaThongBao"])
        except KanbanException as loi:
            messagebox.showerror("Lỗi", loi.thong_diep, parent=self)
            return
        if thongBao.get("MaCongViec"):
            self._MoCongViec(thongBao.get("MaDuAn"), thongBao.get("MaCongViec"))
        else:
            self.VeLai()

    def MoViecSapHanDangChon(self):
        chon = self.bangHan.selection()
        if chon:
            self._MoCongViec(*self._viecSapHan[chon[0]])

    def DanhDauTatCa(self):
        try:
            self.ql.DanhDauTatCaThongBaoDaDoc()
        except KanbanException as loi:
            messagebox.showerror("Lỗi", loi.thong_diep, parent=self)
            return
        self.VeLai()

    def Dong(self):
        self.destroy()
        if self.khiDong:
            self.khiDong()
