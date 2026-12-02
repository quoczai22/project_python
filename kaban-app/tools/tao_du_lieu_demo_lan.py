"""Tạo dữ liệu LAN demo sạch trong thư mục đích; không chép dữ liệu người dùng hiện có."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.BoLuuTru.BoLuuTruMock import BoLuuTruMock


def main():
    parser = argparse.ArgumentParser(description="Tạo bộ dữ liệu demo cho KanbanServer")
    parser.add_argument("thu_muc")
    args = parser.parse_args()
    dich = Path(args.thu_muc).resolve()
    dich.mkdir(parents=True, exist_ok=True)
    du_an = dich / "du_an.json"
    tai_khoan = dich / "du_lieu_moc.json"
    if du_an.exists() or tai_khoan.exists():
        parser.error("Thư mục đã có dữ liệu; không ghi đè")
    du_an.write_text(json.dumps([], ensure_ascii=False, indent=2), encoding="utf-8")
    BoLuuTruMock(str(du_an), str(tai_khoan)).khoi_tao_du_lieu_mau()
    (dich / "DOC_TRUOC_KHI_CHAY.txt").write_text(
        "DU LIEU DEMO: admin / 123456 va khoa / 123456. "
        "Doi mat khau truoc khi dung voi du lieu that.\n", encoding="utf-8")
    print(dich)


if __name__ == "__main__":
    main()
