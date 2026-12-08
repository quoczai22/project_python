"""WorkflowTabs: Hai tab trực tiếp 'Chờ duyệt' và 'Đã hủy' ngay trên không gian làm việc."""
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from ui.styles import theme


class _BangQuyTrinhBase(tk.Frame):
    """Khung cơ sở gồm thanh nút thao tác phía trên và bảng Treeview có thanh cuộn."""

    def __init__(self, master, cac_cot, cac_nut):
        super().__init__(master, bg="white", highlightthickness=1, highlightbackground="#e2e8f0")
        self.ql = self.du_an = self.khi_xong = None

        thanh = tk.Frame(self, bg="#f8fafc", padx=12, pady=8)
        thanh.pack(fill="x")
        for loai, nhan, fn, rong in cac_nut:
            if loai == "chinh":
                btn = theme.tao_nut_chinh(thanh, text=nhan, command=fn, width=rong, height=30)
            elif loai == "nguy_hiem":
                btn = theme.tao_nut_nguy_hiem(thanh, text=nhan, command=fn, width=rong, height=30)
            else:
                btn = theme.tao_nut_phu(thanh, text=nhan, command=fn, width=rong, height=30)
            btn.pack(side="left", padx=(0, 6))

        self.lbl_dem = tk.Label(thanh, text="0 mục", bg="#f8fafc", fg="#64748b", font=theme.FONT_NHO_DAM)
        self.lbl_dem.pack(side="right")

        tk.Frame(self, bg="#e2e8f0", height=1).pack(fill="x")

        bang = tk.Frame(self, bg="white")
        bang.pack(fill="both", expand=True)
        bang.columnconfigure(0, weight=1)
        bang.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(bang, columns=[c[0] for c in cac_cot], show="headings", selectmode="browse")
        for k, t, w, a in cac_cot:
            self.tree.heading(k, text=t)
            self.tree.column(k, width=w, anchor=a, stretch=(k in ("tieu_de", "chi_tiet", "ly_do")))

        cuon_doc = ttk.Scrollbar(bang, orient="vertical", command=self.tree.yview)
        cuon_ngang = ttk.Scrollbar(bang, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=cuon_doc.set, xscrollcommand=cuon_ngang.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        cuon_doc.grid(row=0, column=1, sticky="ns")
        cuon_ngang.grid(row=1, column=0, sticky="ew")

    def _thuc_thi(self, fn):
        chon = self.tree.selection()
        if not chon:
            messagebox.showinfo("Chưa chọn", "Hãy chọn một công việc trong danh sách.", parent=self.winfo_toplevel())
            return
        if not self.ql or not self.du_an:
            return
        try:
            fn(self.du_an, chon[0])
        except Exception as err:
            messagebox.showerror("Không thực hiện được", getattr(err, "thong_diep", str(err)), parent=self.winfo_toplevel())
            return
        if self.khi_xong:
            self.khi_xong()


# Mỗi việc trong tab Chờ duyệt chỉ thuộc MỘT loại yêu cầu, theo thứ tự ưu tiên dưới đây.
# Việc ở cột Kiểm tra mà đang xin gia hạn / mở lại thì đang chờ duyệt yêu cầu đó, không phải chờ duyệt hoàn thành.
NHAN_LOAI_YEU_CAU = {
    "tao": "Chờ duyệt tạo",
    "tu_choi": "Bị từ chối",
    "gia_han": "Chờ duyệt gia hạn",
    "mo_lai": "Chờ duyệt mở lại",
    "hoan_thanh": "Chờ duyệt hoàn thành",
}


def xac_dinh_loai_yeu_cau(cv):
    """Trả về khóa loại yêu cầu đang chờ của công việc (xem NHAN_LOAI_YEU_CAU), hoặc None nếu không có."""
    if cv.trang_thai == "Đã hủy":
        return None
    duyet = getattr(cv, "trang_thai_duyet", "da_duyet")
    if duyet == "cho_duyet":
        return "tao"
    if duyet == "tu_choi":
        return "tu_choi"
    if cv.yeu_cau_gia_han:
        return "gia_han"
    if cv.yeu_cau_mo_lai:
        return "mo_lai"
    if cv.trang_thai == "Kiểm tra":
        return "hoan_thanh"
    if getattr(cv, "yeu_cau_bi_tu_choi", None):
        return "tu_choi"
    return None


def mo_ta_yeu_cau(cv, loai, ten_nguoi_map):
    """Chuỗi chi tiết hiển thị cột 'Chi tiết / Lý do' cho loại yêu cầu đã xác định."""
    ten = lambda u: ten_nguoi_map.get(u, u)
    if loai == "tao":
        return f"Tạo bởi {ten(cv.nguoi_tao)}"
    if loai == "tu_choi":
        bi = getattr(cv, "yeu_cau_bi_tu_choi", None)
        if bi and getattr(cv, "trang_thai_duyet", "da_duyet") == "da_duyet":
            if bi.get("loai") == "gia_han":
                return f"Gia hạn tới {bi.get('han_moi', '')} bị từ chối ({ten(bi.get('nguoi', ''))}): bấm 'Gửi lại' để gửi lại"
            return f"Mở lại bị từ chối ({ten(bi.get('nguoi', ''))}): bấm 'Gửi lại' để gửi lại"
        return "Cần người tạo gửi lại"
    if loai == "gia_han":
        yc = cv.yeu_cau_gia_han
        return f"Hạn hiện tại {cv.ngay_ket_thuc} -> {yc.get('han_moi', '')} ({ten(yc.get('nguoi', ''))}): {yc.get('ly_do', '')}"
    if loai == "mo_lai":
        yc = cv.yeu_cau_mo_lai
        return f"Mở lại ({ten(yc.get('nguoi', ''))}): {yc.get('ly_do', '')}"
    return "Đang ở cột Kiểm tra, chờ duyệt hoàn thành"


class TabChoDuyetComponent(_BangQuyTrinhBase):
    """Tab Chờ duyệt: một nút Duyệt và một nút Từ chối, tự xử lý theo loại yêu cầu của dòng đang chọn."""

    def __init__(self, master):
        cac_cot = (
            ("ma", "Mã", 75, "center"),
            ("tieu_de", "Tiêu đề", 220, "w"),
            ("nguoi", "Phụ trách", 135, "w"),
            ("trang_thai", "Cột hiện tại", 100, "center"),
            ("loai", "Đang chờ", 150, "center"),
            ("chi_tiet", "Chi tiết / Lý do", 280, "w"),
        )
        cac_nut = (
            ("chinh", "Duyệt", self._duyet, 88),
            ("nguy_hiem", "Từ chối", self._tu_choi, 88),
            ("phu", "Gửi lại", self._gui_lai, 80),
        )
        self._loai_theo_ma = {}
        super().__init__(master, cac_cot, cac_nut)

    def _loai_dang_chon(self):
        chon = self.tree.selection()
        return self._loai_theo_ma.get(chon[0]) if chon else None

    def _duyet(self):
        loai = self._loai_dang_chon()
        if loai == "tu_choi":
            messagebox.showinfo("Bị từ chối", "Yêu cầu này đã bị từ chối. Người gửi yêu cầu có thể bấm 'Gửi lại'.",
                                parent=self.winfo_toplevel())
            return
        ham = {
            "tao": self.ql.duyet_cong_viec if self.ql else None,
            "gia_han": self.ql.duyet_gia_han if self.ql else None,
            "mo_lai": self.ql.duyet_mo_lai if self.ql else None,
            "hoan_thanh": self.ql.duyet_hoan_thanh if self.ql else None,
        }.get(loai)
        self._thuc_thi(ham or (lambda _d, _m: None))

    def _tu_choi(self):
        loai = self._loai_dang_chon()
        if loai == "tu_choi":
            messagebox.showinfo("Bị từ chối", "Việc này đã ở trạng thái bị từ chối.", parent=self.winfo_toplevel())
            return
        if loai == "hoan_thanh":
            ly_do = simpledialog.askstring("Từ chối hoàn thành", "Nhập lý do từ chối:", parent=self.winfo_toplevel())
            if ly_do is None:
                return
            self._thuc_thi(lambda d, m: self.ql.duyet_hoan_thanh(d, m, False, ly_do))
            return
        ham = {
            "tao": lambda d, m: self.ql.duyet_cong_viec(d, m, False),
            "gia_han": lambda d, m: self.ql.duyet_gia_han(d, m, False),
            "mo_lai": lambda d, m: self.ql.duyet_mo_lai(d, m, False),
        }.get(loai)
        self._thuc_thi(ham or (lambda _d, _m: None))

    def _gui_lai(self):
        if self._loai_dang_chon() not in (None, "tu_choi"):
            messagebox.showinfo("Gửi lại", "Chỉ gửi lại được việc đang bị từ chối.", parent=self.winfo_toplevel())
            return
        self._thuc_thi(self.ql.gui_lai_cong_viec if self.ql else (lambda _d, _m: None))

    def cap_nhat(self, ql, du_an, ten_nguoi_map, khi_xong):
        self.ql, self.du_an, self.khi_xong = ql, du_an, khi_xong
        self.tree.delete(*self.tree.get_children())
        self._loai_theo_ma = {}
        if not du_an:
            self.lbl_dem.configure(text="0 yêu cầu")
            return
        for cv in du_an.cong_viec:
            loai = xac_dinh_loai_yeu_cau(cv)
            if loai is None:
                continue
            self._loai_theo_ma[cv.ma_cong_viec] = loai
            ten_tv = ten_nguoi_map.get(cv.nguoi_phu_trach, cv.nguoi_phu_trach)
            self.tree.insert("", "end", iid=cv.ma_cong_viec,
                             values=(cv.ma_cong_viec, cv.tieu_de, ten_tv, cv.trang_thai,
                                     NHAN_LOAI_YEU_CAU[loai], mo_ta_yeu_cau(cv, loai, ten_nguoi_map)))
        self.lbl_dem.configure(text=f"{len(self._loai_theo_ma)} yêu cầu")


class TabDaHuyComponent(_BangQuyTrinhBase):
    """Tab Đã hủy: danh sách công việc xóa mềm để Admin/Leader khôi phục."""

    def __init__(self, master):
        cac_cot = (
            ("ma", "Mã", 75, "center"),
            ("tieu_de", "Tiêu đề", 230, "w"),
            ("nguoi", "Phụ trách", 135, "w"),
            ("trang_thai_cu", "Cột trước hủy", 110, "center"),
            ("nguoi_huy", "Người hủy", 115, "w"),
            ("ly_do", "Lý do & Thời gian hủy", 280, "w"),
        )
        cac_nut = (
            ("chinh", "Khôi phục công việc", lambda: self._thuc_thi(self.ql.khoi_phuc_cong_viec), 165),
        )
        super().__init__(master, cac_cot, cac_nut)

    def cap_nhat(self, ql, du_an, ten_nguoi_map, khi_xong):
        self.ql, self.du_an, self.khi_xong = ql, du_an, khi_xong
        self.tree.delete(*self.tree.get_children())
        if not du_an:
            self.lbl_dem.configure(text="0 việc đã hủy")
            return
        dem = 0
        for cv in du_an.cong_viec:
            if cv.trang_thai != "Đã hủy":
                continue
            ten_tv = ten_nguoi_map.get(cv.nguoi_phu_trach, cv.nguoi_phu_trach)
            nguoi_huy = ten_nguoi_map.get(cv.nguoi_huy, cv.nguoi_huy)
            thoi_gian = (cv.thoi_gian_huy or "")[:19].replace("T", " ")
            mo_ta = f"{cv.ly_do_huy} ({thoi_gian})" if thoi_gian else cv.ly_do_huy
            self.tree.insert("", "end", iid=cv.ma_cong_viec,
                             values=(cv.ma_cong_viec, cv.tieu_de, ten_tv,
                                     cv.trang_thai_truoc_huy or "Cần làm", nguoi_huy, mo_ta))
            dem += 1
        self.lbl_dem.configure(text=f"{dem} việc đã hủy")


class TabChuaHoanThanhComponent(_BangQuyTrinhBase):
    """Tab Chưa hoàn thành: việc quá hạn không ai làm tiếp; hỗ trợ bàn giao, gia hạn hoặc hủy mềm."""

    def __init__(self, master, khi_mo_task=None):
        self.khi_mo_task = khi_mo_task
        cac_cot = (
            ("ma", "Mã", 75, "center"),
            ("tieu_de", "Tiêu đề", 220, "w"),
            ("nguoi", "Phụ trách", 130, "w"),
            ("trang_thai_cu", "Cột trước", 100, "center"),
            ("nguoi_danh_dau", "Người đánh dấu", 115, "w"),
            ("ly_do", "Lý do & Thời gian", 280, "w"),
        )
        cac_nut = (
            ("chinh", "Bàn giao / Sửa", self._ban_giao, 120),
            ("phu", "Xin gia hạn", self._xin_gia_han, 105),
            ("phu", "Đánh dấu Chưa hoàn thành", self._danh_dau, 190),
            ("nguy_hiem", "Hủy công việc", self._huy_viec, 118),
        )
        super().__init__(master, cac_cot, cac_nut)

    def _chon_cv(self):
        chon = self.tree.selection()
        if not chon or not self.du_an:
            messagebox.showinfo("Chưa chọn", "Hãy chọn một công việc trong danh sách.", parent=self.winfo_toplevel())
            return None
        return self.du_an.tim_cong_viec_theo_ma(chon[0])

    def _ban_giao(self):
        cv = self._chon_cv()
        if cv and self.khi_mo_task:
            self.khi_mo_task(cv)

    def _xin_gia_han(self):
        cv = self._chon_cv()
        if not cv or not self.ql:
            return
        from ui.dialogs.quy_trinh_dialog import yeu_cau_gia_han_popup
        yeu_cau_gia_han_popup(self.winfo_toplevel(), self.ql, self.du_an, cv)
        if self.khi_xong:
            self.khi_xong()

    def _danh_dau(self):
        cv = self._chon_cv()
        if not cv or not self.ql:
            return
        from ui.dialogs.quy_trinh_dialog import danh_dau_chua_hoan_thanh_popup
        danh_dau_chua_hoan_thanh_popup(self.winfo_toplevel(), self.ql, self.du_an, cv, self.khi_xong)

    def _huy_viec(self):
        cv = self._chon_cv()
        if not cv:
            return
        ly_do = simpledialog.askstring("Hủy công việc", "Lý do hủy công việc:", parent=self.winfo_toplevel())
        if ly_do is None:
            return
        self._thuc_thi(lambda d, m: self.ql.huy_cong_viec(d, m, ly_do))

    def cap_nhat(self, ql, du_an, ten_nguoi_map, khi_xong):
        self.ql, self.du_an, self.khi_xong = ql, du_an, khi_xong
        self.tree.delete(*self.tree.get_children())
        if not du_an:
            self.lbl_dem.configure(text="0 việc")
            return
        dem = 0
        for cv in du_an.cong_viec:
            ten_tv = ten_nguoi_map.get(cv.nguoi_phu_trach, cv.nguoi_phu_trach)
            if cv.trang_thai == "Chưa hoàn thành":
                nguoi_dd = ten_nguoi_map.get(cv.nguoi_danh_dau, cv.nguoi_danh_dau)
                thoi_gian = (cv.thoi_gian_danh_dau or "")[:19].replace("T", " ")
                mo_ta = f"{cv.ly_do_chua_hoan_thanh} ({thoi_gian})" if thoi_gian else cv.ly_do_chua_hoan_thanh
                cot_truoc = cv.trang_thai_truoc or "Cần làm"
            elif (cv.trang_thai not in ("Hoàn thành", "Đã hủy") and cv.da_qua_han()
                    and getattr(cv, "trang_thai_duyet", "da_duyet") == "da_duyet"):
                # Việc quá hạn chưa xong: hiện ở đây để xin gia hạn, bàn giao, hủy hoặc đánh dấu Chưa hoàn thành
                nguoi_dd = "—"
                mo_ta = f"Quá hạn {abs(cv.tinh_ngay_con_lai())} ngày (hạn {cv.ngay_ket_thuc}), chưa đánh dấu"
                cot_truoc = cv.trang_thai
            else:
                continue
            self.tree.insert("", "end", iid=cv.ma_cong_viec,
                             values=(cv.ma_cong_viec, cv.tieu_de, ten_tv, cot_truoc, nguoi_dd, mo_ta))
            dem += 1
        self.lbl_dem.configure(text=f"{dem} việc chưa hoàn thành / quá hạn")
