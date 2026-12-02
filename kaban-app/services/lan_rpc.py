"""Danh sách lệnh UI được phép gọi trên server LAN và chuyển tham chiếu model."""

from models.BinhLuan import BinhLuan
from models.CongViec import CongViec
from models.DuAn import DuAn
from models.NguoiDung import NguoiDung


# Không mở các hàm nhận bình luận từ xa: chúng chỉ dùng cho server chat cũ và có thể giả người gửi.
LENH_HOP_LE = frozenset({
    "doi_mat_khau", "yeu_cau_sua_thong_tin", "duyet_sua_thong_tin",
    "sua_thong_tin_nguoi_dung", "tao_du_an", "cap_nhat_thoi_gian_du_an",
    "xoa_du_an", "them_thanh_vien_du_an", "xoa_thanh_vien_du_an",
    "cap_quyen_truong_nhom", "tao_tai_khoan_truong_nhom", "thu_hoi_quyen_truong_nhom",
    "dat_khoa_tai_khoan", "gan_thanh_vien_nhom", "chuyen_thanh_vien_nhom",
    "tao_cong_viec", "cap_nhat_cong_viec", "xoa_cong_viec", "huy_cong_viec",
    "danh_dau_chua_hoan_thanh", "khoi_phuc_cong_viec", "nhap_cong_viec_tu_backup",
    "duyet_cong_viec", "gui_lai_cong_viec", "duyet_hoan_thanh", "yeu_cau_mo_lai",
    "duyet_mo_lai", "yeu_cau_gia_han", "duyet_gia_han", "chuyen_trang_thai",
    "them_binh_luan_cong_viec", "xoa_binh_luan_cong_viec",
    "ThemMucChecklist", "DanhDauMucChecklist", "SuaMucChecklist", "XoaMucChecklist",
    "SaoChepCongViec", "ChuyenCongViecSangDuAn", "LuuTruDuAn", "KhoiPhucDuAn",
    "DanhDauThongBaoDaDoc", "DanhDauTatCaThongBaoDaDoc",
    "LuuThuTuCongViec",
})

LENH_CHI_ADMIN = frozenset({
    "duyet_sua_thong_tin", "sua_thong_tin_nguoi_dung", "tao_du_an",
    "cap_nhat_thoi_gian_du_an", "xoa_du_an", "cap_quyen_truong_nhom",
    "tao_tai_khoan_truong_nhom", "thu_hoi_quyen_truong_nhom", "dat_khoa_tai_khoan",
    "gan_thanh_vien_nhom", "chuyen_thanh_vien_nhom", "LuuTruDuAn", "KhoiPhucDuAn",
})


def ma_hoa(tham_so):
    """Chỉ mã hóa tham chiếu model, không gửi mật khẩu hash từ object người dùng."""
    if isinstance(tham_so, DuAn):
        return {"$du_an": tham_so.ma_du_an}
    if isinstance(tham_so, CongViec):
        return {"$cong_viec": tham_so.ma_cong_viec}
    if isinstance(tham_so, (list, tuple)):
        return [ma_hoa(muc) for muc in tham_so]
    if isinstance(tham_so, dict):
        return {k: ma_hoa(v) for k, v in tham_so.items()}
    if tham_so is None or isinstance(tham_so, (str, int, float, bool)):
        return tham_so
    raise ValueError(f"Không thể gửi kiểu dữ liệu {type(tham_so).__name__}")


def giai_ma(tham_so, ql):
    """Phân giải mã dự án từ bộ nhớ server sau khi đã xác thực và kiểm quyền."""
    if isinstance(tham_so, list):
        return [giai_ma(muc, ql) for muc in tham_so]
    if isinstance(tham_so, dict):
        if set(tham_so) == {"$du_an"}:
            ma = tham_so["$du_an"]
            da = ql.tim_du_an_theo_ma(ma) if isinstance(ma, str) else None
            if da is None or not ql.kiem_tra_quyen_du_an(da):
                raise ValueError("Dự án không tồn tại hoặc không có quyền")
            return da
        if "$du_an" in tham_so or "$cong_viec" in tham_so:
            raise ValueError("Tham chiếu model không hợp lệ")
        return {k: giai_ma(v, ql) for k, v in tham_so.items()}
    return tham_so


def ma_hoa_ket_qua(ket_qua):
    if isinstance(ket_qua, DuAn):
        return {"$loai": "du_an", "du_lieu": ket_qua.to_dict()}
    if isinstance(ket_qua, CongViec):
        return {"$loai": "cong_viec", "du_lieu": ket_qua.to_dict()}
    if isinstance(ket_qua, BinhLuan):
        return {"$loai": "binh_luan", "du_lieu": ket_qua.to_dict()}
    if isinstance(ket_qua, NguoiDung):
        return {"$loai": "nguoi_dung", "du_lieu": {
            "ten_dang_nhap": ket_qua.ten_dang_nhap, "ho_ten": ket_qua.ho_ten,
            "email": ket_qua.email, "vai_tro": ket_qua.vai_tro, "bi_khoa": ket_qua.bi_khoa,
        }}
    if isinstance(ket_qua, (list, tuple)):
        return [ma_hoa_ket_qua(muc) for muc in ket_qua]
    if isinstance(ket_qua, dict):
        return {k: ma_hoa_ket_qua(v) for k, v in ket_qua.items()}
    if ket_qua is None or isinstance(ket_qua, (str, int, float, bool)):
        return ket_qua
    raise ValueError(f"Không thể trả kiểu dữ liệu {type(ket_qua).__name__}")
