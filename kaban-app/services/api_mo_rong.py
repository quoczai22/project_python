"""Nguồn API mẫu và tính hạn làm việc; lỗi mạng trả về để UI hiển thị."""
import secrets
from datetime import date, timedelta

from exceptions import KanbanException
from services.quote_api import lay_du_lieu_api


def lay_ngay_le_viet_nam(nam):
    if not isinstance(nam, int) or not 2026 <= nam <= 2030:
        return None, "Tallyfy chỉ cung cấp dữ liệu từ 2026 đến 2030"
    data, loi = lay_du_lieu_api(f"https://tallyfy.com/national-holidays/api/VN/{nam}.json")
    if loi:
        return None, loi
    if not isinstance(data, dict) or not isinstance(data.get("holidays"), list):
        return None, "Dữ liệu ngày lễ không hợp lệ"
    try:
        return {date.fromisoformat(muc["date"]) for muc in data["holidays"]}, None
    except (KeyError, TypeError, ValueError):
        return None, "Dữ liệu ngày lễ không hợp lệ"


def cong_ngay_lam_viec(ngay_bat_dau, so_ngay, ngay_le=()):
    """Tính hạn sau N ngày làm việc, bỏ qua thứ Bảy, Chủ nhật và ngày lễ."""
    if not isinstance(ngay_bat_dau, date) or not isinstance(so_ngay, int) or so_ngay < 0:
        raise ValueError("Ngày bắt đầu hoặc số ngày làm việc không hợp lệ")
    ngay = ngay_bat_dau
    ngay_le = set(ngay_le)
    for _ in range(so_ngay):
        ngay += timedelta(days=1)
        while ngay.weekday() >= 5 or ngay in ngay_le:
            ngay += timedelta(days=1)
    return ngay


def lay_cau_dong_vien():
    data, loi = lay_du_lieu_api("https://dummyjson.com/quotes/random")
    if loi:
        return None, loi
    if not isinstance(data, dict) or not isinstance(data.get("quote"), str):
        return None, "Dữ liệu câu trích dẫn không hợp lệ"
    return {"noi_dung": data["quote"], "tac_gia": str(data.get("author", ""))}, None


def lay_nguoi_dung_mau():
    data, loi = lay_du_lieu_api("https://jsonplaceholder.typicode.com/users")
    if loi:
        return None, loi
    if not isinstance(data, list):
        return None, "Dữ liệu người dùng không hợp lệ"
    ket_qua = []
    for muc in data[:10]:
        if isinstance(muc, dict) and isinstance(muc.get("name"), str) and isinstance(muc.get("email"), str):
            ket_qua.append({"ten_dang_nhap": f"demo_{muc.get('id')}",
                            "ho_ten": muc["name"], "email": muc["email"]})
    return ket_qua, None


def ap_dung_tai_khoan_mau(ql, du_an, danh_sach, sinh_mat_khau=None):
    """Tạo tài khoản demo còn thiếu và thêm tất cả vào dự án, kể cả tài khoản demo đã có sẵn.

    Tài khoản trùng tên nhưng khác email (thuộc người khác) hoặc đang bị khóa thì bỏ qua.
    Trả về dict: tao_moi [(ten, mat_khau)], them_vao_du_an [ten], da_trong_du_an [ten], bo_qua [(ten, ly_do)].
    """
    sinh_mat_khau = sinh_mat_khau or (lambda: secrets.token_urlsafe(9))
    hien_co = {nd.ten_dang_nhap: nd for nd in ql.lay_danh_sach_nguoi_dung()}
    kq = {"tao_moi": [], "them_vao_du_an": [], "da_trong_du_an": [], "bo_qua": []}
    for muc in danh_sach:
        ten = muc["ten_dang_nhap"]
        nd = hien_co.get(ten)
        if nd is None:
            mat_khau = sinh_mat_khau()
            try:
                ql.dang_ky(ten, mat_khau, muc["ho_ten"], muc["email"])
            except KanbanException as loi:
                kq["bo_qua"].append((ten, loi.thong_diep))
                continue
            kq["tao_moi"].append((ten, mat_khau))
        elif (nd.email or "").strip().lower() != str(muc["email"]).strip().lower():
            kq["bo_qua"].append((ten, "tên đăng nhập đã thuộc một tài khoản khác"))
            continue
        elif nd.bi_khoa:
            kq["bo_qua"].append((ten, "tài khoản đang bị khóa"))
            continue
        if ten in du_an.thanh_vien_tham_gia:
            kq["da_trong_du_an"].append(ten)
            continue
        try:
            ql.them_thanh_vien_du_an(du_an, ten)
        except KanbanException as loi:
            kq["bo_qua"].append((ten, f"không thêm được vào dự án: {loi.thong_diep}"))
            continue
        kq["them_vao_du_an"].append(ten)
    return kq


def tom_tat_tai_khoan_mau(kq):
    """Nội dung thông báo cho người dùng sau khi áp dụng tài khoản demo."""
    dong = []
    if kq["tao_moi"]:
        dong.append("Tài khoản mới (ghi lại mật khẩu):")
        dong += [f"  {ten}: {mat_khau}" for ten, mat_khau in kq["tao_moi"]]
    if kq["them_vao_du_an"]:
        dong.append(f"Đã thêm vào dự án: {', '.join(kq['them_vao_du_an'])}")
    if kq["da_trong_du_an"]:
        dong.append(f"Đã có trong dự án: {', '.join(kq['da_trong_du_an'])}")
    if kq["bo_qua"]:
        dong.append("Bỏ qua:")
        dong += [f"  {ten}: {ly_do}" for ten, ly_do in kq["bo_qua"]]
    return "\n".join(dong) if dong else "Không có tài khoản demo nào."
