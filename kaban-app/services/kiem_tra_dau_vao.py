"""Kiểm tra đầu vào dùng chung cho các service (độ dài chuỗi do người dùng nhập)."""
from exceptions import DuLieuKhongHopLeError


def kiem_tra_do_dai(gia_tri, toi_da, ten_truong, truong_loi):
    """Ném DuLieuKhongHopLeError nếu chuỗi dài hơn `toi_da` ký tự; None/rỗng được bỏ qua (model tự báo)."""
    if gia_tri is None:
        return
    do_dai = len(str(gia_tri))
    if do_dai > toi_da:
        raise DuLieuKhongHopLeError(
            f"{ten_truong} tối đa {toi_da} ký tự (hiện có {do_dai})",
            truong_loi=truong_loi, gia_tri=str(gia_tri)[:40] + "...")
