#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
test "$(uname -m)" = arm64
version="$(python -c 'from version import VERSION; print(VERSION)')"
python -m PyInstaller --noconfirm --windowed --icon assets/PlacaMaster.icns --target-arch arm64 \
  --osx-bundle-identifier com.mateusfrmacedo.PlacaMaster \
  --add-data "assets:assets" --add-data "placa-antiga.png:." --add-data "placa-mercosul.png:." \
  --collect-all fast_plate_ocr --collect-all open_image_models \
  --collect-all fast_alpr --collect-all onnxruntime \
  --hidden-import keyring.backends.macOS --name PlacaMaster app.py
app=dist/PlacaMaster.app
plist="$app/Contents/Info.plist"
plutil -replace CFBundleShortVersionString -string "$version" "$plist"
plutil -replace CFBundleVersion -string "$version" "$plist"
plutil -replace NSLocalNetworkUsageDescription -string 'Conectar às câmeras e ao DVR da rede local por RTSP.' "$plist"
plutil -replace NSCameraUsageDescription -string "Usar a webcam ou o iPhone selecionado para reconhecer placas." "$plist"
plutil -replace NSCameraUseContinuityCameraDeviceType -bool YES "$plist"
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/PlacaMaster" --test "$@"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
ditto "$app" "$stage/PlacaMaster.app"
ln -s /Applications "$stage/Applications"
hdiutil create -ov -volname PlacaMaster -srcfolder "$stage" -format UDZO dist/PlacaMaster-Apple-Silicon.dmg
hdiutil verify dist/PlacaMaster-Apple-Silicon.dmg
