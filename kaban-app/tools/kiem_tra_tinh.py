"""Kiểm tra tĩnh cho CI: chạy pyflakes và import thử mọi module của ứng dụng.

Cách chạy (từ thư mục kaban-app):  python tools/kiem_tra_tinh.py
Thoát với mã 1 nếu có lỗi.

1. pyflakes: báo tên chưa định nghĩa, biến/hàm định nghĩa trùng, lỗi cú pháp...
   Bỏ qua "imported but unused" vì nhiều module chủ ý re-export (ui/styles, utils/constants, theme)
   và bỏ qua dòng có chú thích "# noqa".
2. Import thử mọi module (trừ tests, main.py, chat_server.py): bắt lỗi kiểu import một tên
   không còn tồn tại trong module khác — loại lỗi pyflakes không phát hiện được.
"""
import importlib
import os
import sys

THU_MUC_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THU_MUC_BO_QUA = {"__pycache__", "backup", "build", "dist", "build_data", "data", "assets", ".claude", "BAOCAO"}
FILE_KHONG_IMPORT = {"main.py", "chat_server.py"}
LOAI_CANH_BAO_BO_QUA = {"UnusedImport", "ImportStarUsed"}


def LietKeFilePython():
    for thuMuc, cacThuMucCon, cacFile in os.walk(THU_MUC_GOC):
        cacThuMucCon[:] = sorted(t for t in cacThuMucCon if t not in THU_MUC_BO_QUA and not t.startswith("."))
        for tenFile in sorted(cacFile):
            if tenFile.endswith(".py"):
                yield os.path.join(thuMuc, tenFile)


def ChayPyflakes(danhSachFile):
    from pyflakes import checker
    import ast

    soLoi = 0
    for duongDan in danhSachFile:
        with open(duongDan, encoding="utf-8") as f:
            maNguon = f.read()
        tenTuongDoi = os.path.relpath(duongDan, THU_MUC_GOC)
        try:
            cay = ast.parse(maNguon, filename=tenTuongDoi)
        except SyntaxError as loi:
            print(f"{tenTuongDoi}:{loi.lineno}: lỗi cú pháp: {loi.msg}")
            soLoi += 1
            continue
        cacDong = maNguon.splitlines()
        for thongDiep in checker.Checker(cay, filename=tenTuongDoi).messages:
            if type(thongDiep).__name__ in LOAI_CANH_BAO_BO_QUA:
                continue
            dong = cacDong[thongDiep.lineno - 1] if 0 < thongDiep.lineno <= len(cacDong) else ""
            if "# noqa" in dong:
                continue
            print(thongDiep)
            soLoi += 1
    return soLoi


def ImportMoiModule(danhSachFile):
    sys.path.insert(0, THU_MUC_GOC)
    soLoi = 0
    for duongDan in danhSachFile:
        tenTuongDoi = os.path.relpath(duongDan, THU_MUC_GOC)
        phan = tenTuongDoi[:-3].split(os.sep)
        if phan[0] in ("tests", "tools") or os.path.basename(duongDan) in FILE_KHONG_IMPORT:
            continue
        tenModule = ".".join(phan[:-1] if phan[-1] == "__init__" else phan)
        try:
            importlib.import_module(tenModule)
        except Exception as loi:
            print(f"{tenTuongDoi}: không import được '{tenModule}': {type(loi).__name__}: {loi}")
            soLoi += 1
    return soLoi


def main():
    danhSachFile = list(LietKeFilePython())
    loiPyflakes = ChayPyflakes(danhSachFile)
    loiImport = ImportMoiModule(danhSachFile)
    print(f"Đã kiểm tra {len(danhSachFile)} file: {loiPyflakes} lỗi pyflakes, {loiImport} lỗi import.")
    return 1 if (loiPyflakes or loiImport) else 0


if __name__ == "__main__":
    sys.exit(main())
