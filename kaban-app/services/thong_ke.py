"""Thống kê thuần dữ liệu cho dự án Kanban; không phụ thuộc giao diện."""

from datetime import date, datetime


def thong_ke_du_an(du_an, hom_nay=None):
    """Tổng hợp tiến độ, thành viên và hạn xử lý của một dự án.

    Ngày kết thúc thiếu/sai định dạng được tính vào ``ngay_khong_hop_le``
    thay vì làm dừng toàn bộ màn hình thống kê.
    """
    hom_nay = hom_nay or date.today()
    theo_trang_thai = {cot: 0 for cot in du_an.danh_sach_cot}
    theo_thanh_vien = {}
    qua_han = ngay_khong_hop_le = 0

    cong_viec_hien_thi = [cv for cv in du_an.cong_viec if cv.trang_thai != "Đã hủy" and
                         getattr(cv, "trang_thai_duyet", "da_duyet") == "da_duyet"]
    for cong_viec in cong_viec_hien_thi:
        trang_thai = cong_viec.trang_thai
        theo_trang_thai[trang_thai] = theo_trang_thai.get(trang_thai, 0) + 1
        nguoi = cong_viec.nguoi_phu_trach or "Chưa phân công"
        theo_thanh_vien[nguoi] = theo_thanh_vien.get(nguoi, 0) + 1
        if trang_thai != "Hoàn thành":
            try:
                han = datetime.strptime(cong_viec.ngay_ket_thuc, "%Y-%m-%d").date()
            except (TypeError, ValueError):
                ngay_khong_hop_le += 1
            else:
                qua_han += han < hom_nay

    tong = len(cong_viec_hien_thi)
    hoan_thanh = theo_trang_thai.get("Hoàn thành", 0)
    hoan_thanh_tre_han = sum(
        1 for cv in cong_viec_hien_thi
        if cv.trang_thai == "Hoàn thành" and getattr(cv, "hoan_thanh_tre", False)
    )
    hoan_thanh_dung_han = hoan_thanh - hoan_thanh_tre_han
    so_chua_hoan_thanh = theo_trang_thai.get("Chưa hoàn thành", 0)
    chua_hoan_thanh = tong - hoan_thanh
    return {
        "tong": tong,
        "hoan_thanh": hoan_thanh,
        "hoan_thanh_dung_han": hoan_thanh_dung_han,
        "hoan_thanh_tre_han": hoan_thanh_tre_han,
        "chua_hoan_thanh": chua_hoan_thanh,
        "trang_thai_chua_hoan_thanh": so_chua_hoan_thanh,
        "qua_han": qua_han,
        "ngay_khong_hop_le": ngay_khong_hop_le,
        "ty_le_hoan_thanh": round(hoan_thanh / tong * 100, 1) if tong else 0.0,
        "ty_le_chua_hoan_thanh": round(chua_hoan_thanh / tong * 100, 1) if tong else 0.0,
        "theo_trang_thai": theo_trang_thai,
        "theo_thanh_vien": theo_thanh_vien,
    }


def xuat_bao_cao_file(du_an, duong_dan_file: str, ql=None) -> str:
    """
    Xuất báo cáo tiến độ dự án Kanban ra file văn bản (.txt) hoặc bảng tính (.csv).
    Trả về đường dẫn file đã ghi.
    """
    tk = thong_ke_du_an(du_an)
    duoi_file = duong_dan_file.lower()

    if duoi_file.endswith(".csv"):
        import csv
        with open(duong_dan_file, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["BÁO CÁO TIẾN ĐỘ DỰ ÁN KANBAN"])
            writer.writerow(["Mã dự án", du_an.ma_du_an])
            writer.writerow(["Tên dự án", du_an.ten_du_an])
            writer.writerow(["Thời gian xuất", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
            writer.writerow([])
            writer.writerow(["TỔNG QUAN"])
            writer.writerow(["Tổng số công việc", tk["tong"]])
            writer.writerow(["Đã hoàn thành", tk["hoan_thanh"]])
            writer.writerow(["Chưa hoàn thành", tk["chua_hoan_thanh"]])
            writer.writerow(["Quá hạn", tk["qua_han"]])
            writer.writerow(["Ngày hạn không hợp lệ", tk["ngay_khong_hop_le"]])
            writer.writerow(["Tỷ lệ hoàn thành (%)", tk["ty_le_hoan_thanh"]])
            writer.writerow([])
            writer.writerow(["PHÂN BỔ THEO CỘT"])
            for cot, sl in tk["theo_trang_thai"].items():
                writer.writerow([cot, sl])
            writer.writerow([])
            writer.writerow(["DANH SÁCH CHI TIẾT CÔNG VIỆC"])
            writer.writerow(["Mã", "Tiêu đề", "Trạng thái", "Ưu tiên", "Phụ trách", "Bắt đầu", "Kết thúc", "Cảnh báo"])
            for cv in du_an.cong_viec:
                writer.writerow([
                    cv.ma_cong_viec, cv.tieu_de, cv.trang_thai,
                    cv.muc_uu_tien, cv.nguoi_phu_trach,
                    cv.ngay_bat_dau, cv.ngay_ket_thuc, cv.canh_bao()
                ])
    else:
        # Mặc định định dạng text (.txt) đẹp, rõ ràng
        ngay_xuat = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            "=" * 60,
            "          BÁO CÁO TIẾN ĐỘ DỰ ÁN KANBAN",
            "=" * 60,
            f"Dự án       : {du_an.ma_du_an} - {du_an.ten_du_an}",
            f"Thời gian   : {ngay_xuat}",
            "-" * 60,
            "1. TỔNG QUAN TIẾN ĐỘ:",
            f"  • Tổng số công việc : {tk['tong']}",
            f"  • Đã hoàn thành    : {tk['hoan_thanh']}",
            f"  • Chưa hoàn thành  : {tk['chua_hoan_thanh']}",
            f"  • Quá hạn          : {tk['qua_han']}",
            f"  • Hạn không hợp lệ : {tk['ngay_khong_hop_le']}",
            f"  • Tỷ lệ hoàn thành : {tk['ty_le_hoan_thanh']}%",
            "",
            "2. PHÂN BỔ CÔNG VIỆC THEO CỘT:",
        ]
        for cot, sl in tk["theo_trang_thai"].items():
            lines.append(f"  • {cot:<15}: {sl} việc")

        lines.extend([
            "",
            "3. PHÂN BỔ THEO THÀNH VIÊN:",
        ])
        for tv, sl in tk["theo_thanh_vien"].items():
            lines.append(f"  • {tv:<15}: {sl} việc")

        lines.extend([
            "",
            "-" * 60,
            "4. DANH SÁCH CHI TIẾT CÔNG VIỆC:",
            f"{'MÃ':<10} {'TRẠNG THÁI':<14} {'ƯU TIÊN':<12} {'PHỤ TRÁCH':<12} {'HẠN CHÓT':<12} {'TIÊU ĐỀ'}",
            "-" * 60,
        ])
        for cv in du_an.cong_viec:
            if cv.trang_thai == "Đã hủy" or getattr(cv, "trang_thai_duyet", "da_duyet") != "da_duyet":
                continue
            lines.append(
                f"{cv.ma_cong_viec:<10} {cv.trang_thai:<14} {cv.muc_uu_tien:<12} {cv.nguoi_phu_trach:<12} {cv.ngay_ket_thuc:<12} {cv.tieu_de}"
            )
            if cv.can_chu_y():
                lines.append(f"   ↳ [Cảnh báo]: {cv.canh_bao()}")

        lines.append("=" * 60)
        with open(duong_dan_file, mode="w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    return duong_dan_file


def xuat_nhat_ky_file(ds_nhat_ky, duong_dan_file: str) -> str:
    """Xuất danh sách nhật ký hoạt động ra file CSV (.csv) hoặc văn bản (.txt)."""
    duoi = duong_dan_file.lower()
    if duoi.endswith(".csv"):
        import csv
        with open(duong_dan_file, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Thời gian", "Người thực hiện", "Hành động", "Mã dự án",
                             "Mã công việc", "Trạng thái cũ", "Trạng thái mới", "Chi tiết"])
            for nk in ds_nhat_ky:
                chi_tiet = nk.get("chi_tiet") or nk.get("thanh_vien") or ""
                hanh_dong = nk.get("hanh_dong") or ("chuyen_trang_thai" if nk.get("trang_thai_moi") else "")
                writer.writerow([
                    str(nk.get("thoi_gian", ""))[:19].replace("T", " "),
                    nk.get("ten_dang_nhap", ""),
                    hanh_dong,
                    nk.get("ma_du_an", ""),
                    nk.get("ma_cong_viec", ""),
                    nk.get("trang_thai_cu", ""),
                    nk.get("trang_thai_moi", ""),
                    chi_tiet,
                ])
    else:
        lines = [
            "=" * 72,
            "                 NHẬT KÝ HOẠT ĐỘNG HỆ THỐNG KANBAN",
            "=" * 72,
            f"Thời gian xuất : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Tổng số bản ghi: {len(ds_nhat_ky)}",
            "-" * 72,
        ]
        for nk in ds_nhat_ky:
            tg = str(nk.get("thoi_gian", ""))[:19].replace("T", " ")
            user = nk.get("ten_dang_nhap", "")
            hd = nk.get("hanh_dong") or ("chuyen_trang_thai" if nk.get("trang_thai_moi") else "hoat_dong")
            ma_da = nk.get("ma_du_an", "")
            ma_cv = nk.get("ma_cong_viec", "")
            tt = f"{nk.get('trang_thai_cu', '')} -> {nk.get('trang_thai_moi', '')}" if nk.get("trang_thai_moi") else ""
            ct = nk.get("chi_tiet") or nk.get("thanh_vien") or ""
            mo_ta = " | ".join(p for p in (ma_da, ma_cv, tt, ct) if p)
            lines.append(f"[{tg}] {user:<12} | {hd:<22} | {mo_ta}")
        lines.append("=" * 72)
        with open(duong_dan_file, mode="w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    return duong_dan_file


def xuat_tat_ca_du_an_file(ds_du_an, duong_dan_file: str) -> str:
    """Xuất tổng hợp tất cả các dự án và công việc ra file CSV (.csv) hoặc văn bản (.txt)."""
    duoi = duong_dan_file.lower()
    if duoi.endswith(".csv"):
        import csv
        with open(duong_dan_file, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Mã dự án", "Tên dự án", "Mã CV", "Tiêu đề", "Trạng thái",
                             "Ưu tiên", "Phụ trách", "Bắt đầu", "Kết thúc", "Cảnh báo"])
            for da in ds_du_an:
                for cv in da.cong_viec:
                    writer.writerow([
                        da.ma_du_an, da.ten_du_an, cv.ma_cong_viec, cv.tieu_de,
                        cv.trang_thai, cv.muc_uu_tien, cv.nguoi_phu_trach,
                        cv.ngay_bat_dau, cv.ngay_ket_thuc, cv.canh_bao()
                    ])
    else:
        lines = [
            "=" * 72,
            "             BÁO CÁO TỔNG HỢP TẤT CẢ DỰ ÁN KANBAN",
            "=" * 72,
            f"Thời gian xuất : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Tổng số dự án  : {len(ds_du_an)}",
        ]
        for da in ds_du_an:
            tk = thong_ke_du_an(da)
            lines.extend([
                "-" * 72,
                f"[DỰ ÁN] {da.ma_du_an} — {da.ten_du_an} | Tổng: {tk['tong']} | HT: {tk['hoan_thanh']} ({tk['ty_le_hoan_thanh']}%) | Quá hạn: {tk['qua_han']}",
            ])
            for cv in da.cong_viec:
                lines.append(
                    f"  • {cv.ma_cong_viec:<8} | {cv.trang_thai:<15} | {cv.muc_uu_tien:<10} | {cv.nguoi_phu_trach:<12} | {cv.ngay_ket_thuc} | {cv.tieu_de}"
                )
        lines.append("=" * 72)
        with open(duong_dan_file, mode="w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    return duong_dan_file
