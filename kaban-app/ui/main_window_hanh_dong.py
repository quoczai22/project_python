"""HanhDongMainWindowMixin: các hàm mở hộp thoại và thao tác dự án của MainWindow.

Tách khỏi ui/main_window.py để file chính dưới 500 dòng; tên hàm giữ nguyên nên các callback
(menu, topbar, sidebar) không đổi. Mixin dùng thuộc tính của MainWindow: ql, du_an, cv_dang_chon,
topbar, ve_lai(), _nap_du_an(), mo_the().
"""
from tkinter import messagebox

from exceptions import KanbanException, KhongCoQuyenError, LoiLuuTruError
from ui.views.stats_view import StatsView
from ui.dialogs.chat_dialog import ChatDialog
from ui.dialogs.column_dialog import TaoDuAnDialog, ThanhVienDuAnDialog
from ui.features.du_an.project_dialog import SuaThoiGianDuAnDialog
from ui.dialogs.confirm_dialog import xac_nhan
from ui.dialogs.doi_mat_khau_dialog import DoiMatKhauDialog
from ui.dialogs.thong_tin_ca_nhan_dialog import TimKiemToanBoDialog
from ui.dialogs.quy_trinh_dialog import (
    yeu_cau_mo_lai_popup, yeu_cau_gia_han_popup, xuat_bao_cao_popup
)
from ui.dialogs.thong_bao_dialog import ThongBaoDialog
from ui.dialogs.mo_rong_dialog import (
    SaoChepThePopup, ChuyenTheSangDuAnPopup, LuuTruDuAnPopup, DuAnLuuTruDialog
)


class HanhDongMainWindowMixin:
    # ==================== HỘP THOẠI CHUNG & QUY TRÌNH ====================
    def mo_chat(self):
        if hasattr(self.ql, "lan_client"):
            messagebox.showinfo("Bình luận LAN", "Bình luận nằm trong từng thẻ công việc và đồng bộ qua máy chủ LAN.", parent=self)
            return
        ChatDialog(self, self.ql, khi_xong=self._cap_nhat_nut_chat)

    def MoThongBao(self):
        ThongBaoDialog(self, self.ql, khiMoCongViec=self.MoCongViecTheoMa, khiDong=self.CapNhatNutThongBao)

    def MoCongViecTheoMa(self, maDuAn, maCongViec):
        self._nap_du_an(chon_ma=maDuAn)
        congViec = self.du_an.tim_cong_viec_theo_ma(maCongViec) if self.du_an and self.du_an.ma_du_an == maDuAn else None
        if congViec is None:
            messagebox.showinfo("Thông báo", f"Không mở được {maCongViec}: công việc đã chuyển, dự án đã lưu trữ hoặc bạn không còn quyền xem.", parent=self)
            return
        self.mo_the(congViec)

    def CapNhatNutThongBao(self):
        self.topbar.DatSoThongBao(self.ql.DemThongBaoChuaDoc(), len(self.ql.LayViecSapToiHan()))

    def _cap_nhat_nut_chat(self):
        self.topbar.dat_trang_thai_chat(getattr(self.ql, "chat", None) is not None or hasattr(self.ql, "lan_client"))

    def mo_tim_kiem_toan_bo(self):
        def mo_kq(da, cv):
            self._nap_du_an(chon_ma=da.ma_du_an)
            self.mo_the(cv)
        TimKiemToanBoDialog(self, self.ql, khi_mo_ket_qua=mo_kq, tu_khoa_dau=self.topbar.var_tim_kiem.get())

    def yeu_cau_mo_lai_dang_chon(self):
        yeu_cau_mo_lai_popup(self, self.ql, self.du_an, self.cv_dang_chon)

    def yeu_cau_gia_han_dang_chon(self):
        yeu_cau_gia_han_popup(self, self.ql, self.du_an, self.cv_dang_chon)

    def SaoChepTheDangChon(self):
        SaoChepThePopup(self, self.ql, self.du_an, self.cv_dang_chon, self.ve_lai)

    def ChuyenTheDangChon(self):
        ChuyenTheSangDuAnPopup(self, self.ql, self.du_an, self.cv_dang_chon, self.ve_lai)

    def LuuTruDuAnHienTai(self):
        LuuTruDuAnPopup(self, self.ql, self.du_an, self._nap_du_an)

    def MoDuAnLuuTru(self):
        DuAnLuuTruDialog(self, self.ql, khiKhoiPhuc=lambda ma: self._nap_du_an(chon_ma=ma))

    # ==================== THAO TÁC DỰ ÁN & TÀI KHOẢN ====================
    def tao_du_an(self):
        TaoDuAnDialog(self, self.ql, khi_xong=lambda d: self._nap_du_an(chon_ma=d.ma_du_an))

    def sua_thoi_gian_du_an(self):
        if not self.du_an:
            return
        nd = self.ql.nguoi_dung_hien_tai
        if nd is None or nd.vai_tro != "quan_tri":
            messagebox.showwarning("Không có quyền", "Chỉ Quản trị viên mới được sửa thời gian dự án.", parent=self)
            return
        if self.du_an.da_luu_tru:
            messagebox.showwarning("Dự án lưu trữ", "Dự án đang lưu trữ (chỉ đọc). Hãy khôi phục trước khi sửa.", parent=self)
            return
        ma = self.du_an.ma_du_an
        SuaThoiGianDuAnDialog(self, self.ql, self.du_an, khi_xong=lambda: self._nap_du_an(chon_ma=ma))

    def quan_ly_thanh_vien(self):
        if self.du_an:
            ThanhVienDuAnDialog(self, self.ql, self.du_an, khi_xong=lambda: self._nap_du_an(chon_ma=self.du_an.ma_du_an))

    def xoa_du_an_hien_tai(self):
        if not self.du_an:
            return
        if not self.ql.nguoi_dung_hien_tai.co_quyen_xoa_du_an():
            messagebox.showwarning("Không có quyền", "Chỉ Quản trị viên mới được xóa dự án.", parent=self)
            return
        if not xac_nhan(self, f"Xóa toàn bộ dự án '{self.du_an.ma_du_an} — {self.du_an.ten_du_an}'?"):
            return
        try:
            self.ql.xoa_du_an(self.du_an.ma_du_an)
        except (KhongCoQuyenError, LoiLuuTruError, KanbanException) as loi:
            messagebox.showerror("Lỗi", loi.thong_diep, parent=self)
            return
        except Exception as e:
            messagebox.showerror("Lỗi hệ thống", f"Không thể xóa dự án: {e}", parent=self)
            return
        self._nap_du_an()

    def mo_thong_ke(self):
        if self.du_an:
            StatsView(self, self.du_an, self.ql)

    def xuat_bao_cao(self):
        """Xuất báo cáo tiến độ dự án ra file văn bản (.txt) hoặc bảng tính (.csv)."""
        xuat_bao_cao_popup(self, self.ql, self.du_an)

    def doi_mat_khau(self):
        """Mở hộp thoại đổi mật khẩu."""
        DoiMatKhauDialog(self, self.ql)
