"""NhapBackupDialog: Hộp thoại đọc file backup (.json/.jsonl) và import chọn lọc công việc không ghi đè."""
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from config import THU_MUC_DATA, TEN_THU_MUC_SAO_LUU, TEN_FILE_VIEC_CHUA_HOAN_THANH
from exceptions import KanbanException
from services.nhap_backup import doc_cong_viec_tu_file_backup
from ui.styles import theme
from utils.helpers import can_giua


class NhapBackupDialog(tk.Toplevel):
    """Chọn file backup JSON/JSONL, tick chọn các công việc cần khôi phục thêm vào dự án hiện tại."""

    def __init__(self, master, ql, du_an, khi_xong=None):
        super().__init__(master)
        self.ql, self.du_an, self.khi_xong = ql, du_an, khi_xong
        self._muc_list = []
        self._vars = []
        self.var_cap_ma_moi = tk.BooleanVar(value=True)

        self.title(f"Nhập / Khôi phục công việc từ Backup — {du_an.ma_du_an}")
        self.configure(bg=theme.MAU_THE)
        self.transient(master)
        self._dung_giao_dien()
        can_giua(self, 820, 540)
        self.wait_visibility()
        self.grab_set()

    def _dung_giao_dien(self):
        dau = tk.Frame(self, bg=theme.MAU_THE, padx=16, pady=12)
        dau.pack(fill="x")
        theme.tao_nut_chinh(dau, text="Chọn file Backup (.json/.jsonl)", command=self._chon_file, width=215, height=34).pack(side="left")
        theme.tao_nut_phu(dau, text="Mở viec_chua_hoan_thanh.jsonl", command=self._mo_file_jsonl, width=215, height=34).pack(side="left", padx=8)
        theme.tao_nut_phu(dau, text="Tạo bản sao lưu ngay", command=self._tao_ban_sao_luu, width=160, height=34).pack(side="left")
        self.lbl_nguon = tk.Label(dau, text="Chưa chọn file nguồn", bg=theme.MAU_THE, fg=theme.MAU_CHU_PHU, font=theme.FONT_NHO, anchor="w")
        self.lbl_nguon.pack(side="left", fill="x", expand=True, padx=(8, 0))

        khung_ds = tk.Frame(self, bg="white", highlightthickness=1, highlightbackground="#e2e8f0")
        khung_ds.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        self.canvas = tk.Canvas(khung_ds, bg="white", highlightthickness=0)
        cuon = ttk.Scrollbar(khung_ds, orient="vertical", command=self.canvas.yview)
        self.ds_frame = tk.Frame(self.canvas, bg="white")
        self.ds_frame.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.ds_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=cuon.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        cuon.pack(side="right", fill="y")

        tuy_chon = tk.Frame(self, bg=theme.MAU_THE, padx=16, pady=4)
        tuy_chon.pack(fill="x")
        tk.Checkbutton(
            tuy_chon, text="Tự cấp mã mới nếu trùng mã hiện có (bỏ tick = bỏ qua việc trùng, không bao giờ ghi đè)",
            variable=self.var_cap_ma_moi, bg=theme.MAU_THE, fg=theme.MAU_CHU, font=theme.FONT_NHO
        ).pack(side="left")

        chan = tk.Frame(self, bg=theme.MAU_THE, padx=16, pady=12)
        chan.pack(fill="x")
        theme.tao_nut_phu(chan, text="Chọn tất cả", command=lambda: self._chon_het(True), width=105, height=34).pack(side="left")
        theme.tao_nut_phu(chan, text="Bỏ chọn", command=lambda: self._chon_het(False), width=90, height=34).pack(side="left", padx=6)
        theme.tao_nut_phu(chan, text="Đóng", command=self.destroy, width=85, height=34).pack(side="right")
        theme.tao_nut_chinh(chan, text="Import đã chọn", command=self._import, width=135, height=34).pack(side="right", padx=(0, 8))

    def _tao_ban_sao_luu(self, im_lang=False):
        """Tạo bản sao lưu từ dữ liệu hiện tại (backup chỉ tự sinh khi có lần ghi thứ hai trở đi)."""
        if hasattr(self.ql, "lan_client"):
            messagebox.showinfo("Chế độ LAN", "Sao lưu nằm trên máy chủ (thư mục backup cạnh dữ liệu server).", parent=self)
            return []
        try:
            ds = self.ql.tao_ban_sao_luu()
        except KanbanException as err:
            messagebox.showerror("Không sao lưu được", err.thong_diep, parent=self)
            return []
        if not im_lang:
            messagebox.showinfo("Đã sao lưu", f"Đã có {len(ds)} bản sao lưu mới nhất trong data/backup.", parent=self)
        return ds

    def _chon_file(self):
        thu_muc_bk = os.path.join(THU_MUC_DATA, TEN_THU_MUC_SAO_LUU)
        if not (os.path.isdir(thu_muc_bk) and any(t.endswith(".json") for t in os.listdir(thu_muc_bk))):
            if self._tao_ban_sao_luu(im_lang=True):
                messagebox.showinfo("Đã tạo sao lưu", "Chưa có bản sao lưu nào nên đã tạo từ dữ liệu hiện tại "
                                    "trong data/backup. Hãy chọn file vừa tạo.", parent=self)
        init_dir = thu_muc_bk if os.path.isdir(thu_muc_bk) else THU_MUC_DATA
        duong_dan = filedialog.askopenfilename(
            parent=self, title="Chọn file backup dự án hoặc file JSONL",
            initialdir=init_dir,
            filetypes=[("JSON / JSONL", "*.json *.jsonl"), ("JSON (*.json)", "*.json"), ("JSONL (*.jsonl)", "*.jsonl")]
        )
        if duong_dan:
            self._nap_file(duong_dan)

    def _mo_file_jsonl(self):
        if not os.path.isfile(TEN_FILE_VIEC_CHUA_HOAN_THANH):
            messagebox.showinfo("Chưa có dữ liệu", "Chưa có file data/viec_chua_hoan_thanh.jsonl nào được tạo.", parent=self)
            return
        self._nap_file(TEN_FILE_VIEC_CHUA_HOAN_THANH)

    def _nap_file(self, duong_dan):
        try:
            ds = doc_cong_viec_tu_file_backup(duong_dan)
        except KanbanException as err:
            messagebox.showerror("Không đọc được file", err.thong_diep, parent=self)
            return
        self.lbl_nguon.configure(text=f"{os.path.basename(duong_dan)} ({len(ds)} công việc)")
        for w in self.ds_frame.winfo_children():
            w.destroy()
        self._muc_list = ds
        self._vars = []
        ma_co_san = {cv.ma_cong_viec for cv in self.du_an.cong_viec}
        for muc in ds:
            cv = muc["cong_viec"]
            ma = cv.get("MaCongViec", "")
            trung = ma in ma_co_san
            var = tk.BooleanVar(value=not trung)
            self._vars.append((var, cv))
            da_goc = f"[{muc['ma_du_an_nguon']}] " if muc["ma_du_an_nguon"] else ""
            nhan = f"{da_goc}{ma} — {cv.get('TieuDe', '')}  |  {cv.get('TrangThai', '')}  |  {cv.get('NguoiPhuTrach', '')}"
            if muc["ghi_chu"]:
                nhan += f"  ({muc['ghi_chu']})"
            if trung:
                nhan += "  [trùng mã hiện có]"
            tk.Checkbutton(self.ds_frame, text=nhan, variable=var, bg="white", anchor="w", font=theme.FONT_NHO).pack(fill="x", padx=10, pady=3)

    def _chon_het(self, gia_tri):
        for var, _ in self._vars:
            var.set(gia_tri)

    def _import(self):
        chon = [cv for var, cv in self._vars if var.get()]
        if not chon:
            messagebox.showinfo("Chưa chọn", "Hãy tick chọn ít nhất một công việc để import.", parent=self)
            return
        try:
            kq = self.ql.nhap_cong_viec_tu_backup(self.du_an, chon, cap_ma_moi_neu_trung=self.var_cap_ma_moi.get())
        except KanbanException as err:
            messagebox.showerror("Không import được", err.thong_diep, parent=self)
            return
        messagebox.showinfo(
            "Import hoàn tất",
            f"Đã thêm lại {kq['them']} công việc (bỏ qua trùng: {kq['bo_qua_trung']}, lỗi: {kq['loi']})."
            + (f"\n\nLưu ý: {kq['ngoai_khoang']} việc có ngày nằm ngoài thời gian dự án, nên chỉnh lại ngày."
               if kq.get("ngoai_khoang") else ""),
            parent=self
        )
        if self.khi_xong:
            self.khi_xong()
        self.destroy()
