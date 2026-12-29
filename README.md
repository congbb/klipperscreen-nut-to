# Nút To: KlipperScreen cho màn cảm ứng nhỏ

Addon giúp [KlipperScreen](https://github.com/KlipperScreen/KlipperScreen) dễ bấm hơn trên màn cảm ứng điện trở 480x320. Không sửa file gốc nào của KlipperScreen.

*English below.*

| | |
|---|---|
| ![Menu](anh/menu.png) | ![Đang in](anh/in.png) |
| ![Chọn file](anh/file.png) | ![Preset](anh/preset.png) |
| ![Nhiệt độ](anh/nhiet.png) | ![Macro](anh/macro.png) |
| ![Wi-Fi](anh/mang.png) | ![Bàn phím](anh/phim.png) |

## Có gì
- Chừa lề quanh màn hình, không nút nào nằm sát viền.
- Nút ▲ ▼ to thay cho kéo thanh cuộn.
- Chọn file: tab "Mới nhất" gộp file của mọi thư mục, mỗi trang 3 dòng lớn.
- Preset nung cả đầu in và bàn bằng một lần bấm, lấy từ các mục `[preheat ...]` trong `KlipperScreen.conf`.
- Macro dạng ô lớn, hỏi lại trước khi chạy.
- `LOAD_FILAMENT` / `UNLOAD_FILAMENT`: đầu in dưới 180° thì hỏi nung trước, đang in thì không cho chạy.
- Màn Wi-Fi và bàn phím chữ phím to. Mật khẩu Wi-Fi hiện rõ khi gõ.

## Cần có
- KlipperScreen bản có hỗ trợ addon (`enable_addons`). Đã thử với v0.4.8-57.
- Màn nằm ngang, rộng tối đa 600px. Màn lớn hơn hoặc đặt dọc thì addon tự bỏ qua.

## Cài và gỡ
Chạy trên máy in, lúc máy không in:
```
git clone https://github.com/congbb/klipperscreen-nut-to
cd klipperscreen-nut-to
./install.sh --vi
sudo systemctl restart KlipperScreen
```
Bỏ `--vi` nếu muốn giữ nguyên ngôn ngữ đang dùng. Gỡ bằng `./install.sh --remove`: `KlipperScreen.conf` trở về bản lưu trước khi cài, nên các thay đổi cấu hình sau đó sẽ mất.

## English
An add-on that makes KlipperScreen usable on small 480x320 resistive touchscreens: safe margins around the edges, big page up/down buttons instead of scrolling, a "newest files" list across all folders, one-tap presets for nozzle and bed, large macro tiles with confirmation, a cold-nozzle check before loading or unloading filament, and a larger on-screen keyboard. No KlipperScreen file is modified.

The add-on's own labels are currently **Vietnamese only**; everything else follows your KlipperScreen language. Install with `./install.sh`, remove with `./install.sh --remove` (this restores the `KlipperScreen.conf` saved before installation), then restart KlipperScreen. Landscape screens up to 600px wide only.

## Lưu ý / Disclaimer
Dự án cá nhân, không thuộc KlipperScreen. Bạn tự chịu trách nhiệm khi dùng trên máy của mình.
Personal project, not affiliated with KlipperScreen. Use at your own risk.

## Giấy phép / License
AGPL-3.0, giống KlipperScreen / same as KlipperScreen.
