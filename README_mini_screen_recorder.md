# Mini Screen Recorder

A lightweight Windows screen recorder built with `Tkinter` and `Pillow`.

## Features

- Full-screen or custom-area recording
- Countdown before capture starts
- A `Settings` panel that includes output format and language switching
- Adjustable output resolution presets, FPS, quality, output scale, and optional audio capture
- FPS uses a `Spinbox`, still supports manual typing, and can go up to `144`
- The default FPS is auto-recommended from the current display refresh rate and machine profile
- Final output format can be switched between `MP4` and `AVI`
- Higher-quality default output: `12 FPS`, `Quality 88`, `100% scale`
- Output resolution presets: `1600 x 900`, `1080P / FHD (1920 x 1080)`, `2K / QHD (2560 x 1440)`, `4K / UHD (3840 x 2160)`
- A `Custom / 自定义` preset lets you enter your own width and height cap
- Optional `System audio` and `Microphone` switches, off by default
- Chinese and English UI switching
- Portable build bundles the local MP4 encoder

## Run From Source

Double-click:

`C:\Users\HWX\.codex\run_mini_screen_recorder.bat`

Or run:

```powershell
& 'C:\Users\HWX\AppData\Local\Programs\Python\Launcher\py.exe' -3 'C:\Users\HWX\.codex\mini_screen_recorder.py'
```

## Package As Portable App

Build the portable app folder and zip package:

```powershell
& 'C:\Users\HWX\.codex\build_mini_screen_recorder.ps1'
```

Output paths after packaging:

- `C:\Users\HWX\.codex\dist\MiniScreenRecorder`
- `C:\Users\HWX\.codex\dist\MiniScreenRecorder_Portable.zip`

The packaged folder includes:

- `MiniScreenRecorder.exe`
- `MiniScreenRecorder_使用功能说明书.md`

## Notes

- If audio devices are available, you can optionally enable `System audio` and/or `Microphone` before recording.
- `MP4` is the default output format. `AVI` remains available in the `Settings` panel.
- The UI supports switching between `中文` and `English` from the `Settings` panel.
- The output cap can be changed in the `Settings` panel to `1600 x 900`, `1080P / FHD`, `2K / QHD`, `4K / UHD`, or `Custom / 自定义`.
- When `Custom / 自定义` is selected, the app uses the width and height you enter and automatically normalizes them to even values for stable encoding.
- During recording, the app minimizes itself to avoid appearing in the capture.
- Use `Select area` before starting if you do not want full-screen capture.

## Headless Smoke Test

```powershell
& 'C:\Users\HWX\AppData\Local\Programs\Python\Launcher\py.exe' -3 'C:\Users\HWX\.codex\mini_screen_recorder.py' --record-seconds 2 --format mp4 --output 'C:\Users\HWX\.codex\mini_test.mp4'
```
