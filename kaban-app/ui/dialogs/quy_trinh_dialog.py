"""Danh sách việc chờ duyệt, đã hủy và yêu cầu nghiệp vụ (mở lại, gia hạn)."""
import re
from tkinter import messagebox, simpledialog, filedialog

from config import SO_VIEC_API_TOI_DA
from exceptions import KanbanException
from services.nhap_api import lay_todos_tu_api, nhap_todos_da_chon
from services.thong_ke import xuat_bao_cao_file, xuat_nhat_ky_file, xuat_tat_ca_du_an_file
from ui.dialogs.api_preview_dialog import ApiPreviewDialog


def nhap_tu_api_popup(parent, ql, du_an, lbl_trang_thai, ve_lai_cb):
    """Hộp thoại xem trước, chọn todo từ API công khai rồi nhập vào dự án đang mở."""
    if not du_an:
        messagebox.showinfo("Chưa có dự án", "Hãy chọn hoặc tạo dự án trước khi nhập từ API.", parent=parent)
        return
    so = simpledialog.askinteger("Nhập từ API", f"Số công việc muốn nhập (1–{SO_VIEC_API_TOI_DA}):",
                                 parent=parent, minvalue=1, maxvalue=SO_VIEC_API_TOI_DA, initialvalue=5)
    if so is None:
        return
    skip_cu = getattr(parent, "_api_skip", 0)
    skip = simpledialog.askinteger(
        "Trang dữ liệu API", "Bỏ qua bao nhiêu todo đầu tiên?",
        parent=parent, minvalue=0, maxvalue=10000, initialvalue=skip_cu
    )
    if skip is None:
        return
    lbl_trang_thai.configure(text="Đang tải dữ liệu từ API...")
    parent.configure(cursor="watch")
    parent.update_idletasks()
    try:
        todos, loi = lay_todos_tu_api(so, ql.bo_luu_tru, skip=skip)
        if loi:
            messagebox.showwarning("Không nhập được từ API", loi, parent=parent)
            return
        ids_da_ton_tai = [
            int(ma) for cv in du_an.cong_viec
            for ma in re.findall(r"\[API#(\d+)\]", cv.mo_ta or "")
        ]
        nd = ql.nguoi_dung_hien_tai
        nguoi_mac_dinh = nd.ten_dang_nhap
        if nd.vai_tro == "thanh_vien":
            thanh_vien = [nguoi_mac_dinh]
        elif nd.vai_tro == "truong_nhom":
            thanh_vien = [u for u in du_an.thanh_vien_tham_gia
                          if u == nguoi_mac_dinh or u in du_an.nhom.get(nguoi_mac_dinh, [])] or [nguoi_mac_dinh]
        else:
            thanh_vien = list(du_an.thanh_vien_tham_gia) or [nguoi_mac_dinh]
        parent.configure(cursor="")
        hop_thoai = ApiPreviewDialog(
            parent, todos, ids_da_ton_tai, thanh_vien=thanh_vien,
            nguoi_mac_dinh=nguoi_mac_dinh
        )
        parent.wait_window(hop_thoai)
        if hop_thoai.result is None:
            lbl_trang_thai.configure(text="Đã hủy xem trước dữ liệu API.")
            return
        tuy_chon = hop_thoai.result
        parent._api_skip = skip + len(todos)
        kq = nhap_todos_da_chon(
            ql, du_an, todos, tuy_chon["ids"],
            nguoi_phu_trach=tuy_chon["nguoi_phu_trach"],
            muc_uu_tien=tuy_chon["muc_uu_tien"]
        )
    except Exception as loi:
        messagebox.showerror("Lỗi hệ thống", f"Không thể nhập từ API: {loi}", parent=parent)
        return
    finally:
        parent.configure(cursor="")
    if kq.get("thong_bao"):
        messagebox.showwarning("Không nhập được từ API", kq["thong_bao"], parent=parent)
    else:
        msg = f"Đã thêm {kq['them']} việc. Bỏ qua {kq['trung']} việc trùng. Lỗi: {kq['loi']}."
        messagebox.showinfo("Nhập từ API", msg, parent=parent)
    ve_lai_cb()


def xuat_bao_cao_popup(parent, ql, du_an):
    """Hộp thoại chọn nơi lưu và xuất báo cáo tiến độ dự án (.txt/.csv)."""
    if not du_an:
        messagebox.showinfo("Chưa có dự án", "Vui lòng chọn hoặc tạo dự án trước khi xuất báo cáo.", parent=parent)
        return
    duong_dan = filedialog.asksaveasfilename(
        parent=parent, title="Lưu báo cáo tiến độ", initialfile=f"BaoCao_{du_an.ma_du_an}.txt",
        defaultextension=".txt", filetypes=[("Text File (*.txt)", "*.txt"), ("CSV File (*.csv)", "*.csv"), ("All Files (*.*)", "*.*")]
    )
    if not duong_dan:
        return
    try:
        xuat_bao_cao_file(du_an, duong_dan, ql)
        messagebox.showinfo("Thành công", f"Đã xuất báo cáo ra file:\n{duong_dan}", parent=parent)
    except Exception as e:
        messagebox.showerror("Lỗi", f"Không thể xuất báo cáo: {e}", parent=parent)


def xuat_nhat_ky_popup(parent, ql):
    """Hộp thoại chọn nơi lưu và xuất nhật ký hoạt động ra .csv hoặc .txt."""
    ds_nk = ql.lay_nhat_ky()
    duong_dan = filedialog.asksaveasfilename(
        parent=parent, title="Xuất nhật ký hoạt động", initialfile="NhatKy_Kanban.csv",
        defaultextension=".csv", filetypes=[("CSV File (*.csv)", "*.csv"), ("Text File (*.txt)", "*.txt"), ("All Files (*.*)", "*.*")]
    )
    if not duong_dan:
        return
    try:
        xuat_nhat_ky_file(ds_nk, duong_dan)
        messagebox.showinfo("Thành công", f"Đã xuất {len(ds_nk)} bản ghi nhật ký ra:\n{duong_dan}", parent=parent)
    except Exception as e:
        messagebox.showerror("Lỗi", f"Không thể xuất nhật ký: {e}", parent=parent)


def xuat_tat_ca_du_an_popup(parent, ql):
    """Hộp thoại xuất tất cả dự án người dùng có quyền xem ra .csv hoặc .txt."""
    ds_da = [da for da in ql.lay_danh_sach_du_an() if ql.kiem_tra_quyen_du_an(da)]
    if not ds_da:
        messagebox.showinfo("Chưa có dự án", "Không có dự án nào để xuất.", parent=parent)
        return
    duong_dan = filedialog.asksaveasfilename(
        parent=parent, title="Xuất tổng hợp tất cả dự án", initialfile="TatCaDuAn_Kanban.csv",
        defaultextension=".csv", filetypes=[("CSV File (*.csv)", "*.csv"), ("Text File (*.txt)", "*.txt"), ("All Files (*.*)", "*.*")]
    )
    if not duong_dan:
        return
    try:
        xuat_tat_ca_du_an_file(ds_da, duong_dan)
        messagebox.showinfo("Thành công", f"Đã xuất {len(ds_da)} dự án ra:\n{duong_dan}", parent=parent)
    except Exception as e:
        messagebox.showerror("Lỗi", f"Không thể xuất tổng hợp dự án: {e}", parent=parent)


def yeu_cau_mo_lai_popup(parent, ql, du_an, cv):
    """Mở hộp thoại gửi yêu cầu mở lại công việc đã hoàn thành."""
    if not du_an or not cv:
        messagebox.showinfo("Chưa chọn", "Hãy chọn một công việc trước (bấm vào thẻ rồi chuột phải).", parent=parent)
        return
    ly_do = simpledialog.askstring("Mở lại", "Lý do mở lại công việc:", parent=parent)
    if ly_do is None:
        return
    try:
        ql.yeu_cau_mo_lai(du_an, cv.ma_cong_viec, ly_do)
    except KanbanException as err:
        messagebox.showerror("Không thực hiện được", err.thong_diep, parent=parent)
    else:
        messagebox.showinfo("Đã gửi", "Yêu cầu mở lại đang chờ duyệt", parent=parent)


def yeu_cau_gia_han_popup(parent, ql, du_an, cv):
    """Mở hộp thoại gửi yêu cầu gia hạn công việc quá hạn."""
    if not du_an or not cv:
        messagebox.showinfo("Chưa chọn", "Hãy chọn một công việc trước (bấm vào thẻ rồi chuột phải).", parent=parent)
        return
    han = simpledialog.askstring("Gia hạn", "Hạn mới (YYYY-MM-DD):", parent=parent)
    if han is None:
        return
    ly_do = simpledialog.askstring("Gia hạn", "Lý do gia hạn:", parent=parent)
    if ly_do is None:
        return
    try:
        ql.yeu_cau_gia_han(du_an, cv.ma_cong_viec, han, ly_do)
    except KanbanException as err:
        messagebox.showerror("Không thực hiện được", err.thong_diep, parent=parent)
    else:
        messagebox.showinfo("Đã gửi", "Yêu cầu gia hạn đang chờ duyệt", parent=parent)


def danh_dau_chua_hoan_thanh_popup(parent, ql, du_an, cv, ve_lai_cb=None):
    """Mở hộp thoại đánh dấu công việc quá hạn là Chưa hoàn thành."""
    if not du_an or not cv:
        return
    ly_do = simpledialog.askstring("Chưa hoàn thành", "Lý do đánh dấu Chưa hoàn thành:", parent=parent)
    if ly_do is None:
        return
    try:
        ql.danh_dau_chua_hoan_thanh(du_an, cv.ma_cong_viec, ly_do)
    except KanbanException as err:
        messagebox.showerror("Không thực hiện được", err.thong_diep, parent=parent)
    else:
        if ve_lai_cb:
            ve_lai_cb()
