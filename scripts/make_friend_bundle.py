"""Đóng gói phần thí nghiệm còn lại để chạy trên máy Windows khác (amendment 2026-12-04).

  .venv/bin/python scripts/make_friend_bundle.py  -> friend_run.zip (không có .env, khóa, .git)
"""
import os
import pathlib
import zipfile

STAGES = ["test", "uc7", "uc6", "ablation", "rieger"]

BAT = r"""@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
ollama pull qwen3:8b || goto err
ollama list | findstr 500a1f067a9f || (echo SAI PHIEN BAN MODEL qwen3:8b, dung lai va bao lai & goto err)
uv sync || goto err
{steps}
powershell -NoProfile -Command "Compress-Archive -Force -Path results\llm,results\cache -DestinationPath ket_qua.zip" || goto err
echo XONG. Gui file ket_qua.zip lai.
pause
exit /b 0
:err
echo CO LOI. Chup man hinh gui lai. Chay lai run.bat thi no chay tiep cho con do.
pause
exit /b 1
"""

GUIDE = """HƯỚNG DẪN (Windows 11, RTX 4050)

1. Cắm sạc. Settings > System > Power: đặt Sleep = Never trong lúc chạy.
2. Cài Ollama bản 0.40.17 (file OllamaSetup.exe ở https://github.com/ollama/ollama/releases/tag/v0.40.17).
   Đã cài bản khác thì báo lại số phiên bản (ollama --version).
3. Cài uv: mở PowerShell, gõ  winget install astral-sh.uv  rồi đóng, mở lại.
4. Giải nén ra ổ đĩa còn trống khoảng 10 GB, bấm đúp run.bat.
5. Sau khoảng 15 phút, mở PowerShell khác gõ  ollama ps  rồi chụp lại, kèm ảnh cửa sổ run.bat. Gửi 2 ảnh đó.
6. Bị ngắt giữa chừng: bấm đúp run.bat lần nữa, nó chạy tiếp.
7. Xong: gửi lại file ket_qua.zip.

Tổng: 7.057 lượt gọi model (test 895, UC7 3.760, UC6 872, ablation 1.190, Rieger 340).
"""


def main():
    files = ["pyproject.toml", "uv.lock", ".python-version", "results/llm/selection.json"]
    for top in ["src", "configs", "data/processed"]:
        files += [str(p) for p in pathlib.Path(top).rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts and "docs" not in p.parts]
    bat = BAT.replace("{steps}", "\n".join(f"uv run python -m src.llm.run_all --stage {s} || goto err" for s in STAGES))
    with zipfile.ZipFile("friend_run.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):
            z.write(f, "pphm/" + f)
        z.writestr("pphm/run.bat", bat.replace("\n", "\r\n"))
        z.writestr("pphm/HUONG_DAN.txt", ("﻿" + GUIDE).replace("\n", "\r\n").encode("utf-8"))
    names = zipfile.ZipFile("friend_run.zip").namelist()
    bad = [n for n in names if any(x in n for x in (".env", ".ssh", ".key", ".pem", ".git/", "NHAT_KY"))]
    assert not bad, bad
    print(len(names), "file,", os.path.getsize("friend_run.zip") // 1024, "KB")


if __name__ == "__main__":
    main()
