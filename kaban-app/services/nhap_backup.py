"""Đọc và nhập (import) chọn lọc công việc từ file backup (.json) hoặc file lưu vết (.jsonl) mà không ghi đè."""
import json
import os
import re

from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError, LoiLuuTruError
from logger import logger
from models.CongViec import CongViec


def _sinh_ma_tiep_theo(du_an):
    so = [int(m.group(1)) for cv in du_an.cong_viec if (m := re.fullmatch(r"CV-(\d+)", str(cv.ma_cong_viec)))]
    return f"CV-{(max(so) + 1 if so else 1):03d}"


def doc_cong_viec_tu_file_backup(duong_dan_file: str, ma_du_an_loc: str = None) -> list:
    """Đọc danh sách công việc từ file backup JSON (`data/backup/*.json`) hoặc JSONL (`viec_chua_hoan_thanh.jsonl`).

    Trả về list dict chuẩn hóa:
        {"ma_du_an_nguon": str, "cong_viec": dict, "ghi_chu": str}
    """
    if not duong_dan_file or not os.path.isfile(duong_dan_file):
        raise DuLieuKhongHopLeError(f"Không tìm thấy file backup: {duong_dan_file}")

    ket_qua = []
    duoi = duong_dan_file.lower()
    if duoi.endswith(".jsonl"):
        with open(duong_dan_file, encoding="utf-8") as f:
            for dong in f:
                dong = dong.strip()
                if not dong:
                    continue
                try:
                    muc = json.loads(dong)
                except ValueError:
                    continue
                if not isinstance(muc, dict) or not muc.get("MaCongViec"):
                    continue
                ma_da = str(muc.get("ma_du_an", ""))
                if ma_du_an_loc and ma_da and ma_da != ma_du_an_loc:
                    continue
                hd = muc.get("hanh_dong", "")
                ly_do = muc.get("ly_do", "")
                ghi_chu = f"{hd}: {ly_do}".strip(": ")
                ket_qua.append({"ma_du_an_nguon": ma_da, "cong_viec": muc, "ghi_chu": ghi_chu})
        return ket_qua

    try:
        with open(duong_dan_file, encoding="utf-8-sig") as f:
            du_lieu = json.load(f)
    except (OSError, ValueError) as err:
        raise DuLieuKhongHopLeError(f"File backup không phải JSON hợp lệ: {err}")

    ds_du_an = du_lieu if isinstance(du_lieu, list) else (
        du_lieu.get("du_an", []) if isinstance(du_lieu, dict) else []
    )
    for da in ds_du_an:
        if not isinstance(da, dict):
            continue
        if "DanhSachCongViec" in da:
            ma_da = str(da.get("MaDuAn", ""))
            if ma_du_an_loc and ma_da != ma_du_an_loc:
                continue
            for cv in da.get("DanhSachCongViec") or []:
                if isinstance(cv, dict) and cv.get("MaCongViec"):
                    ket_qua.append({"ma_du_an_nguon": ma_da, "cong_viec": cv, "ghi_chu": "Từ bản sao lưu JSON"})
        elif da.get("MaCongViec"):
            ket_qua.append({"ma_du_an_nguon": "", "cong_viec": da, "ghi_chu": "Từ bản sao lưu JSON"})
    return ket_qua


def nhap_cong_viec_tu_backup(ql, du_an, danh_sach_cv_dict: list, cap_ma_moi_neu_trung: bool = True) -> dict:
    """Import chọn lọc các công việc từ backup vào dự án hiện tại mà KHÔNG ghi đè việc đang có.

    Trả về dict: ``{"them": int, "bo_qua_trung": int, "loi": int, "ma_da_them": list[str]}``.
    """
    if du_an is None:
        raise DuLieuKhongHopLeError("Chưa chọn dự án để nhập công việc")
    nd = ql.nguoi_dung_hien_tai
    if nd is None:
        raise KhongCoQuyenError("Bạn chưa đăng nhập vào hệ thống")
    la_leader = nd.vai_tro == "truong_nhom" and nd.ten_dang_nhap in du_an.nhom
    if nd.vai_tro != "quan_tri" and not la_leader:
        raise KhongCoQuyenError("Chỉ Quản trị viên hoặc Trưởng nhóm dự án mới được nhập công việc từ backup")

    du_an.KiemTraChoPhepSua()  # dự án đã lưu trữ là chỉ đọc

    ma_hien_co = {cv.ma_cong_viec for cv in du_an.cong_viec}
    da_them = []
    bo_qua_trung = loi = 0

    for muc in danh_sach_cv_dict or []:
        if not isinstance(muc, dict):
            loi += 1
            continue
        ban_sao = dict(muc)
        ma_goc = str(ban_sao.get("MaCongViec", "")).strip()
        if not ma_goc:
            loi += 1
            continue
        if ma_goc in ma_hien_co:
            if not cap_ma_moi_neu_trung:
                bo_qua_trung += 1
                continue
            ban_sao["MaCongViec"] = _sinh_ma_tiep_theo(du_an)

        # Khôi phục về trạng thái hoạt động bình thường nếu bản lưu đang ở Đã hủy / Chưa hoàn thành
        if ban_sao.get("TrangThai") in ("Đã hủy", "Chưa hoàn thành"):
            cot_cu = ban_sao.get("TrangThaiTruocHuy") or ban_sao.get("TrangThaiTruoc") or "Cần làm"
            ban_sao["TrangThai"] = cot_cu if cot_cu in du_an.danh_sach_cot else "Cần làm"
        ban_sao["TrangThaiDuyet"] = "da_duyet"
        ban_sao["LyDoHuy"] = ban_sao["NguoiHuy"] = ban_sao["ThoiGianHuy"] = ban_sao["TrangThaiTruocHuy"] = ""
        ban_sao["LyDoChuaHoanThanh"] = ban_sao["NguoiDanhDau"] = ban_sao["ThoiGianDanhDau"] = ban_sao["TrangThaiTruoc"] = ""

        nguoi = ban_sao.get("NguoiPhuTrach", "")
        if nguoi not in du_an.thanh_vien_tham_gia:
            ban_sao["NguoiPhuTrach"] = nd.ten_dang_nhap

        try:
            cv_moi = CongViec.from_dict(ban_sao)
            du_an.them_cong_viec(cv_moi)
            ma_hien_co.add(cv_moi.ma_cong_viec)
            da_them.append(cv_moi)
        except Exception as err:
            loi += 1
            logger.warning(f"Bỏ qua công việc backup '{ma_goc}' do lỗi dữ liệu: {err}")

    if da_them:
        try:
            ql.du_an_service.luu_du_lieu()
        except Exception as err:
            for cv in da_them:
                if cv in du_an.danh_sach_cong_viec:
                    du_an.danh_sach_cong_viec.remove(cv)
            raise LoiLuuTruError(f"Không lưu được dữ liệu sau khi nhập từ backup: {err}", loi_goc=err)
        ql.bo_luu_tru.ghi_nhat_ky({
            "hanh_dong": "nhap_tu_backup",
            "ma_du_an": du_an.ma_du_an,
            "ten_dang_nhap": nd.ten_dang_nhap,
            "chi_tiet": f"Đã nhập {len(da_them)} việc: {', '.join(c.ma_cong_viec for c in da_them)}",
        })

    return {
        "ngoai_khoang": sum(1 for c in da_them if du_an.khoang_ngay_viec_sai(c.ngay_bat_dau, c.ngay_ket_thuc)),
        "them": len(da_them),
        "bo_qua_trung": bo_qua_trung,
        "loi": loi,
        "ma_da_them": [c.ma_cong_viec for c in da_them],
    }
