#!/bin/bash
# 단국대 첨부파일 다운로더 – macOS .app 빌드 스크립트 (uv 기반)

set -e

echo "=== 의존성 설치 (uv) ==="
uv sync

echo "=== PyInstaller로 .app 빌드 ==="
uv run pyinstaller \
  --name "단국대첨부파일다운로더" \
  --windowed \
  --onedir \
  --clean \
  --noconfirm \
  main.py

echo ""
echo "빌드 완료!"
echo "실행 파일 위치: dist/단국대첨부파일다운로더.app"
echo ""
echo "⚠️  처음 실행 시 보안 경고가 뜨면:"
echo "   Finder에서 .app 파일을 우클릭 → '열기' 클릭"
