"""Nút To: giao diện nút lớn cho màn cảm ứng điện trở 480x320.

Là addon của KlipperScreen (enable_addons: True), không sửa file gốc nào.
Thay 4 màn hình: menu chính, nhiệt độ, chọn file, đang in. Mọi màn hình đều được
chừa lề quanh viền và cuộn bằng nút lên/xuống thay cho kéo thanh cuộn.
"""

import logging
import os
from datetime import datetime

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango

import panels.extrude as extrude_mod
import panels.fan as fan_mod
import panels.gcode_macros as macros_mod
import panels.gcodes as gcodes_mod
import panels.job_status as job_status_mod
import panels.main_menu as main_menu_mod
import panels.menu as menu_mod
import panels.move as move_mod
import panels.network as network_mod
import panels.temperature as temperature_mod
from ks_includes.KlippyGtk import find_widget
from ks_includes.screen_panel import ScreenPanel
from panels.menu import Panel as MenuPanel

CSS = b"""
button { background-color: #1d3a47; border: 2px solid #35596a; border-radius: 9px;
         margin: 3px; padding: 2px; }
button:active, button.button_active, .button_active,
button.horizontal_togglebuttons_active { background-color: #0b7fab; border-color: #7fd6ff; }
.action_bar button { margin: 2px; padding: 0; }
.nt-to label { font-size: 19px; font-weight: bold; }
.nt-vua label, .dialog button label { font-size: 15px; font-weight: bold; }
.nt-so label { font-size: 30px; font-weight: bold; }
button.nt-do { background-color: #7d2323; border-color: #c25050; }
button.nt-xanh { background-color: #17643f; border-color: #35a56f; }
button.nt-cam { background-color: #80500f; border-color: #cf8a2c; }
.nt-pt { font-size: 38px; font-weight: bold; }
.nt-gio { font-size: 18px; font-weight: bold; }
.nt-nhap { font-size: 30px; font-weight: bold; }
progressbar.nt-thanh trough, progressbar.nt-thanh progress {
  min-height: 10px; border-radius: 5px; border: 0; margin: 0; }
progressbar.nt-thanh progress { background-color: #35a56f; }
.content scrollbar.vertical slider, .content .heater-list scrollbar slider { min-width: 5px; }
.nt-ten label { font-size: 15px; font-weight: bold; }
.nt-phu { font-size: 12px; color: #a9c3ce; }
switch { min-height: 40px; min-width: 80px; }
scale trough slider { min-width: 40px; min-height: 40px; }
button.keyboard_pad { margin: 1px; padding: 0; border-width: 1px; }
button.keyboard_pad label { font-size: 19px; }
.dialog { margin: 0; padding: 8px 12px 12px 12px; }
.dialog .dialog-action-area { margin: 0 6px 6px 6px; }
.dialog button { padding: 12px 4px; margin-top: 4px; }
"""


LE = {"start": 14, "end": 14, "top": 6, "bottom": 12}  # vùng khó bấm sát viền
RONG_THANH = 60


def lop(widget, *ten):
    for t in ten:
        widget.get_style_context().add_class(t)
    return widget


def gio_gon(giay):
    if giay is None or giay < 1:
        return "-"
    phut = int(giay // 60)
    return f"{phut // 60}h{phut % 60:02d}" if phut >= 60 else f"{phut} phút" if phut else "<1 phút"


def luoi():
    return Gtk.Grid(row_homogeneous=True, column_homogeneous=True, hexpand=True, vexpand=True)


def cac_bo_nhiet(printer):
    """Chỉ lấy đầu in, bàn nhiệt, buồng nhiệt; bỏ cảm biến và quạt."""
    return [
        d
        for d in printer.get_temp_devices()
        if d.startswith(("extruder", "heater_bed", "heater_generic")) and printer.device_has_target(d)
    ]


def ten_nhiet(device):
    if device == "heater_bed":
        return "Bàn"
    if device.startswith("extruder"):
        return "Đầu in" + (f" {device[8:]}" if device[8:] else "")
    return device.split(" ", 1)[-1]


def chu_nhiet(printer, device):
    t = printer.get_stat(device, "temperature") or 0
    dich = printer.get_stat(device, "target") or 0
    return f"{ten_nhiet(device)} {t:.0f}°" + (f" / {dich:.0f}°" if dich else "")


class MenuChinh(MenuPanel):
    def __init__(self, screen, title, items=None):
        super().__init__(screen, title, items)
        self.o_nhiet = {}
        khung = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        self.hang_nhiet = Gtk.Box(homogeneous=True)
        self.hang_nhiet.set_size_request(-1, 72)
        khung.pack_start(self.hang_nhiet, False, True, 0)
        nung = self._gtk.Button("heat-up", "Preset", None, self.bts, Gtk.PositionType.LEFT, 1)
        nung.connect("clicked", self.mo_preset)
        self.hang_nhiet.pack_end(lop(nung, "nt-to", "nt-cam"), True, True, 0)

        macro = self._gtk.Button("custom-script", "Macro")
        macro.connect("clicked", self.menu_item_clicked, {"panel": "gcode_macros"})
        tat = self._gtk.Button("cool-down", "Tắt nhiệt")
        tat.connect("clicked", self.tat_nhiet)
        nut = [
            self.labels.get(k)
            for k in ("print", "move", "extrude")
        ] + [macro, tat, self.labels.get("more")]
        g = luoi()
        for i, b in enumerate(n for n in nut if n is not None):
            g.attach(lop(b, "nt-vua"), i % 3, i // 3, 1, 1)
        if "print" in self.labels:
            lop(self.labels["print"], "nt-xanh")
        khung.pack_start(g, True, True, 0)
        self.chinh, self.preset = khung, None
        self.content.add(khung)
        self.lam_moi()

    def activate(self):
        self.lam_moi()

    def deactivate(self):
        self.dong_preset()

    def back(self):
        if self.preset:
            self.dong_preset()
            return True
        return False

    def dich_preset(self, o):
        """Nhiệt đích của từng bộ nhiệt theo preset, bỏ qua bộ nào không khai báo."""
        kq = {}
        for d in cac_bo_nhiet(self._printer):
            chung = "bed" if d == "heater_bed" else d.split(" ")[0]
            for khoa in (d, d.split(" ")[-1], chung):
                if o.get(khoa) is not None:
                    kq[d] = int(float(o[khoa]))
                    break
        return kq

    def mo_preset(self, widget):
        g = luoi()
        muc = [(ten, o) for ten, o in self._screen._config.get_preheat_options().items()
               if ten != "cooldown"]
        for i, (ten, o) in enumerate(muc):
            so = " / ".join(f"{v}°" for v in self.dich_preset(o).values())
            b = lop(self._gtk.Button(None, "-"), "nt-to", "nt-cam")
            b.set_label(f"{ten}\n{so}")
            find_widget(b, Gtk.Label).set_justify(Gtk.Justification.CENTER)
            b.set_size_request(-1, 82)
            b.connect("clicked", self.chay_preset, ten, o)
            g.attach(b, i % 2, i // 2, 1, 1)
        tat = lop(self._gtk.Button("cool-down", "Tắt nhiệt"), "nt-to")
        tat.set_size_request(-1, 82)
        tat.connect("clicked", self.tat_nhiet)
        tat.connect("clicked", lambda w: self.dong_preset())
        g.attach(tat, len(muc) % 2, len(muc) // 2, 1, 1)
        self.preset = self._gtk.ScrolledWindow()
        self.preset.add(g)
        self.content.remove(self.chinh)
        self.content.add(self.preset)
        self.content.show_all()
        self._screen.base_panel.set_title("Nung đầu in và bàn")
        self._screen.base_panel.set_control_sensitive(True, control="back")

    def dong_preset(self):
        if not self.preset:
            return
        self.content.remove(self.preset)
        self.preset = None
        self.content.add(self.chinh)
        self.content.show_all()
        self._screen.nut_cuon.cot.hide()
        self._screen.base_panel.set_title(self.title)
        self._screen.base_panel.set_control_sensitive(False, control="back")

    def chay_preset(self, widget, ten, o):
        dich, api = self.dich_preset(o), self._screen._ws.api
        for d, v in dich.items():
            toi_da = int(float(self._printer.get_config_section(d)["max_temp"]))
            if v > toi_da:
                self._screen.show_popup_message(f"{ten}: {ten_nhiet(d)} {v}° vượt mức tối đa {toi_da}°")
                return
        for d, v in dich.items():
            if d.startswith("extruder"):
                api.set_tool_temp(self._printer.get_heater_tool_number(d), v)
            elif d == "heater_bed":
                api.set_bed_temp(v)
            else:
                api.set_heater_temp(d.split(" ", 1)[1], v)
        if o.get("gcode"):
            api.gcode_script(o["gcode"])
        self.dong_preset()
        self._screen.show_popup_message(
            f"{ten}: " + ", ".join(f"{ten_nhiet(d)} {v}°" for d, v in dich.items()), 1)

    def add_content(self):
        pass

    def lam_moi(self):
        for d in cac_bo_nhiet(self._printer):
            if d not in self.o_nhiet:
                b = self._gtk.Button(None, "-")
                b.connect("clicked", self.menu_item_clicked, {"panel": "temperature", "extra": d})
                self.o_nhiet[d] = lop(b, "nt-vua")
                self.hang_nhiet.pack_start(b, True, True, 0)
                self.hang_nhiet.show_all()
            ten = ten_nhiet(d)
            nhan = find_widget(self.o_nhiet[d], Gtk.Label)
            nhan.set_justify(Gtk.Justification.CENTER)
            nhan.set_text(f"{ten}\n{chu_nhiet(self._printer, d)[len(ten) + 1:]}")

    def process_update(self, action, data):
        if action == "notify_status_update" and self._printer:
            self.lam_moi()

    def tat_nhiet(self, widget):
        for d in cac_bo_nhiet(self._printer):
            if d.startswith("extruder"):
                self._screen._ws.api.set_tool_temp(self._printer.get_heater_tool_number(d), 0)
            elif d == "heater_bed":
                self._screen._ws.api.set_bed_temp(0)
            else:
                self._screen._ws.api.set_heater_temp(d.split(" ", 1)[1], 0)
        self._screen.show_popup_message("Đã tắt nhiệt", 1)


class NhietDo(temperature_mod.Panel):
    """Bấm ô nhiệt để chọn, bấm 123 để nhập số trên bàn phím cỡ lớn."""

    def __init__(self, screen, title, **kwargs):
        ScreenPanel.__init__(self, screen, title or _("Temperature"))
        self.devices = {}
        self._filtered = {}
        self.popover_device = None
        self.active_heater = None
        self.numpad_visible = False
        self.tempdelta = "5"
        self.preheat_options = screen._config.get_preheat_options()
        self.extra_selection = kwargs.get("extra")
        self.dang_in = None
        self.khung = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        self.content.add(self.khung)

        self.hang_nhiet = Gtk.Box()
        self.hang_nhiet.set_size_request(-1, 84)
        self.hang_nhiet.set_vexpand(False)
        for d in cac_bo_nhiet(self._printer):
            b = self._gtk.Button(None, "-", None, None, Gtk.PositionType.TOP, 2)
            b.connect("clicked", self.select_heater, d)
            so = self._gtk.Button(None, "123")
            so.set_hexpand(False)
            so.set_size_request(66, -1)
            so.connect("clicked", self.show_numpad, d)
            self.hang_nhiet.pack_start(lop(b, "nt-vua"), True, True, 0)
            self.hang_nhiet.pack_start(lop(so, "nt-vua"), False, True, 0)
            self.devices[d] = {"name_button": b, "temp": b, "visible": False}
            find_widget(b, Gtk.Label).set_justify(Gtk.Justification.CENTER)
        self.ban_phim = self.tao_ban_phim()
        self.dung_man_chinh()

    def dung_man_chinh(self):
        self.dang_in = self._printer.state in ("printing", "paused")
        for c in self.khung.get_children():
            self.khung.remove(c)
        g = luoi()
        if self.dang_in:  # đang in thì không có nút nung sẵn, tránh chạm nhầm
            for i, n in enumerate((-1, 1, -5, 5)):
                g.attach(self.nut_cong(n), i % 2, i // 2, 1, 1)
        else:
            nung = [o for o in self.preheat_options if o != "cooldown"][:5]
            cot = 3 if len(nung) > 3 else max(len(nung), 1)
            for i, o in enumerate(nung):
                b = self._gtk.Button(None, o, lines=1)
                b.connect("clicked", self.set_temperature, o)
                g.attach(lop(b, "nt-to", "nt-cam"), (i % cot) * 6 // cot, i // cot, 6 // cot, 1)
            r = (len(nung) + cot - 1) // cot
            tat = self._gtk.Button(None, "Tắt nhiệt", lines=1)
            tat.connect("clicked", self.set_temperature, "cooldown")
            g.attach(self.nut_cong(-5), 0, r, 2, 1)
            g.attach(self.nut_cong(5), 2, r, 2, 1)
            g.attach(lop(tat, "nt-vua"), 4, r, 2, 1)
        self.khung.pack_start(self.hang_nhiet, False, True, 0)
        self.khung.pack_start(g, True, True, 0)
        self.khung.show_all()

    def nut_cong(self, n):
        b = self._gtk.Button(None, f"{n:+d}°".replace("-", "−"), lines=1)
        b.connect("clicked", self.cong, n)
        return lop(b, "nt-so")

    def cong(self, widget, n):
        self.tempdelta = str(abs(n))
        self.change_target_temp_incremental(widget, "+" if n > 0 else "-")

    def tao_ban_phim(self):
        khung = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        tren = Gtk.Box()
        tren.set_size_request(-1, 58)
        tren.set_vexpand(False)
        self.nhan = lop(Gtk.Label(hexpand=True), "nt-gio")
        self.o_so = lop(Gtk.Label(label="_", hexpand=True), "nt-nhap")
        dong = self._gtk.Button("cancel", scale=0.8)
        dong.set_hexpand(False)
        dong.set_size_request(100, -1)
        dong.connect("clicked", self.hide_numpad)
        tren.pack_start(self.nhan, True, True, 0)
        tren.pack_start(self.o_so, True, True, 0)
        tren.pack_start(dong, False, True, 0)
        g = luoi()
        for i, k in enumerate(("1", "2", "3", "xoa", "4", "5", "6", "0", "7", "8", "9", "ok")):
            if k == "xoa":
                b = self._gtk.Button("backspace", scale=0.9)
            elif k == "ok":
                b = lop(self._gtk.Button(None, "OK"), "nt-so", "nt-xanh")
            else:
                b = lop(self._gtk.Button(None, k), "nt-so")
            b.connect("clicked", self.bam_phim, k)
            g.attach(b, i % 4, i // 4, 1, 1)
        khung.pack_start(tren, False, True, 0)
        khung.pack_start(g, True, True, 0)
        return khung

    def bam_phim(self, widget, k):
        if k == "ok":
            if self.so:
                self.change_target_temp(int(self.so))
            return
        self.so = self.so[:-1] if k == "xoa" else (self.so + k)[:3]
        self.o_so.set_label(self.so + "°" if self.so else "_")

    def show_numpad(self, widget, device=None):
        self.active_heater = device
        self.so = ""
        self.o_so.set_label("_")
        self.nhan.set_label(chu_nhiet(self._printer, device))
        for c in self.khung.get_children():
            self.khung.remove(c)
        self.khung.pack_start(self.ban_phim, True, True, 0)
        self.khung.show_all()
        self.numpad_visible = True

    def hide_numpad(self, widget=None):
        self.active_heater = None
        self.numpad_visible = False
        self.dung_man_chinh()

    def back(self):
        if self.numpad_visible:
            self.hide_numpad()
            return True
        return False

    def activate(self):
        if self.dang_in != (self._printer.state in ("printing", "paused")):
            self.dung_man_chinh()
        self.set_selection()

    def deactivate(self):
        if self.numpad_visible:
            self.hide_numpad()

    def update_graph_visibility(self, force_hide=False):
        pass

    def process_update(self, action, data):
        if action != "notify_status_update":
            return
        for d in self.devices:
            if d in data:
                chu = chu_nhiet(self._printer, d).replace("° / ", "° /")
                ten = ten_nhiet(d)
                find_widget(self.devices[d]["temp"], Gtk.Label).set_text(
                    f"{ten}\n{chu[len(ten) + 1:]}"
                )


class DangIn(job_status_mod.Panel):
    """Giữ nguyên phần xử lý của bản gốc, chỉ xếp lại bố cục."""

    format_time = staticmethod(gio_gon)

    def __init__(self, screen, title):
        self.san_sang = False
        super().__init__(screen, title)
        for w in (self.labels["file"], self.labels["lcdmessage"], self.labels["thumbnail"],
                  self.labels["temp_grid"], self.buttons["fan"], self.buttons["button_grid"]):
            if w.get_parent():
                w.get_parent().remove(w)
        self.content.remove(self.grid)

        khung = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        khung.pack_start(self.labels["file"], False, True, 0)

        giua = Gtk.Box()
        self.labels["thumbnail"].set_size_request(84, 84)
        self.labels["thumbnail"].set_vexpand(False)
        giua.pack_start(self.labels["thumbnail"], False, True, 0)
        self.pt = lop(Gtk.Label(label="0%"), "nt-pt")
        self.pt.set_size_request(100, -1)
        self.gio = lop(Gtk.Label(label="-", xalign=0, ellipsize=Pango.EllipsizeMode.END), "nt-gio")
        self.lop_in = Gtk.Label(label="-", xalign=0, ellipsize=Pango.EllipsizeMode.END)
        chu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        chu.pack_start(self.gio, False, True, 2)
        chu.pack_start(self.lop_in, False, True, 2)
        trong = Gtk.Box()
        trong.pack_start(self.pt, False, True, 0)
        trong.pack_start(chu, True, True, 4)
        chi_tiet = self._gtk.Button()
        chi_tiet.set_vexpand(False)
        chi_tiet.add(trong)
        chi_tiet.connect("clicked", self.xem_chi_tiet)
        giua.pack_start(chi_tiet, True, True, 0)
        khung.pack_start(giua, False, True, 0)

        self.thanh = lop(Gtk.ProgressBar(), "nt-thanh")
        khung.pack_start(self.thanh, False, True, 2)

        nhiet = Gtk.Box()
        nhiet.set_size_request(-1, 60)
        nhiet.set_vexpand(False)
        for b in [*self.buttons["extruder"].values(), *self.buttons["heater"].values(),
                  self.buttons["fan"]]:
            b.set_halign(Gtk.Align.FILL)
            lop(b, "nt-vua")
        self.labels["temp_grid"].set_hexpand(True)
        nhiet.pack_start(self.labels["temp_grid"], True, True, 0)
        if self._printer.get_fans():
            self.buttons["fan"].set_hexpand(False)
            self.buttons["fan"].set_size_request(104, -1)
            nhiet.pack_start(self.buttons["fan"], False, True, 0)
        khung.pack_start(nhiet, False, True, 0)

        self.buttons["button_grid"].set_vexpand(True)
        khung.pack_start(self.buttons["button_grid"], True, True, 0)
        lop(self.buttons["cancel"], "nt-do")
        lop(self.buttons["pause"], "nt-cam")
        lop(self.buttons["resume"], "nt-xanh")
        self.content.add(khung)
        self.san_sang = True
        self.lam_moi()

    def _set_thumbnail(self, pixbuf):
        if pixbuf is not None:  # file không có ảnh thì giữ biểu tượng
            super()._set_thumbnail(pixbuf)

    def lam_moi(self):
        if not self.san_sang:
            return
        self.pt.set_label(f"{int(self.progress * 100)}%")
        self.thanh.set_fraction(min(max(self.progress, 0), 1))
        if self.state in ("printing", "paused"):
            con, _s, xong = self.labels["time_left"].get_text().partition(" | ")
            self.gio.set_label(f"Còn {con}")
            xong = f"Xong {xong.strip()}   " if xong else ""
        else:
            self.gio.set_label("Đã in " + self.labels["duration"].get_text())
            xong = ""
        self.lop_in.set_label(f"{xong}Lớp {self.labels['layer'].get_text().replace(' ', '')}")

    def update_progress(self, progress):
        super().update_progress(progress)
        self.lam_moi()

    def process_update(self, action, data):
        super().process_update(action, data)
        self.lam_moi()

    def show_buttons_for_state(self):
        super().show_buttons_for_state()
        if self.state in ("printing", "paused"):  # đưa Hủy ra xa Tạm dừng
            g = self.buttons["button_grid"]
            for ten in ("cancel", "fine_tune", "control"):
                g.remove(self.buttons[ten])
            for cot, ten in ((1, "fine_tune"), (2, "control"), (3, "cancel")):
                g.attach(self.buttons[ten], cot, 0, 1, 1)
            g.show_all()

    def xem_chi_tiet(self, widget):
        g = Gtk.Grid(column_spacing=14, row_spacing=4, halign=Gtk.Align.CENTER, vexpand=True,
                     valign=Gtk.Align.CENTER)
        dong = (("speed_lbl", "req_speed"), ("flowrate_lbl", "flowrate"), ("flow", "extrude_factor"),
                ("accel_lbl", "max_accel"), ("zoffset_lbl", "zoffset"), ("height_lbl", "height"),
                ("elapsed", "duration"), ("total", "est_time"), ("slicer", "slicer_time"),
                ("fila_used_lbl", "filament_used"), ("fila_total_lbl", "filament_total"))
        for i, (a, b) in enumerate(dong):
            g.attach(Gtk.Label(label=self.labels[a].get_text(), xalign=0), 0, i, 1, 1)
            g.attach(Gtk.Label(label=self.labels[b].get_text(), xalign=0), 1, i, 1, 1)
        nut = [{"name": _("Close"), "response": Gtk.ResponseType.CANCEL}]
        self._gtk.Dialog("Chi tiết", nut, g, lambda d, r: self._gtk.remove_dialog(d))


class ChonFile(gcodes_mod.Panel):
    """Mỗi trang 3 dòng lớn, bấm cả dòng để chọn. Không cần cuộn hay kéo."""

    MOI_TRANG = 3
    format_time = staticmethod(gio_gon)

    def __init__(self, screen, title):
        ScreenPanel.__init__(self, screen, title or _("Print"))
        self.showing_rename = False
        self.time_24 = self._config.get_main_config().getboolean("24htime", True)
        self.che_do, self.thu_muc, self.trang = "moi", "", 0
        self.cho_ve = None

        tren = Gtk.Box()
        tren.set_size_request(-1, 54)
        tren.set_vexpand(False)
        self.tab = {}
        for k, chu in (("moi", "Mới nhất"), ("thu_muc", "Thư mục")):
            self.tab[k] = lop(self._gtk.Button(None, chu, lines=1), "nt-vua")
            self.tab[k].connect("clicked", self.doi_che_do, k)
            tren.pack_start(self.tab[k], True, True, 0)

        self.ds = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, homogeneous=True)
        cot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cot.set_size_request(74, -1)
        cot.set_hexpand(False)
        self.len, self.xuong = self._gtk.Button("arrow-up"), self._gtk.Button("arrow-down")
        self.len.connect("clicked", self.lat, -1)
        self.xuong.connect("clicked", self.lat, 1)
        self.so_trang = Gtk.Label()
        cot.pack_start(self.len, True, True, 0)
        cot.pack_start(self.so_trang, False, False, 2)
        cot.pack_start(self.xuong, True, True, 0)
        duoi = Gtk.Box()
        duoi.pack_start(self.ds, True, True, 0)
        duoi.pack_start(cot, False, True, 0)
        self.content.pack_start(tren, False, True, 0)
        self.content.pack_start(duoi, True, True, 0)

    def activate(self):
        self._screen.files.add_callback(self._callback)
        self.ve()

    def deactivate(self):
        self._screen.files.remove_callback(self._callback)
        if self.cho_ve is not None:
            GLib.source_remove(self.cho_ve)
            self.cho_ve = None

    def _callback(self, action, data):
        # Lúc khởi động có hàng trăm tin báo liền nhau, gộp lại vẽ một lần
        if self.cho_ve is None:
            self.cho_ve = GLib.timeout_add(800, self.ve_lai)

    def ve_lai(self):
        self.cho_ve = None
        self.ve()
        return False

    def doi_che_do(self, widget, k):
        self.che_do, self.thu_muc, self.trang = k, "", 0
        self.ve()

    def lat(self, widget, n):
        self.trang += n
        self.ve()

    def mo_thu_muc(self, widget, duong_dan):
        self.thu_muc, self.trang = duong_dan, 0
        self.ve()

    def back(self):
        if self.thu_muc:
            self.mo_thu_muc(None, os.path.dirname(self.thu_muc))
            return True
        return False

    def muc(self):
        """Trả về danh sách (là thư mục, đường dẫn, thời gian), mới nhất trước."""
        tep = [
            (p, f.get("modified", 0))
            for p, f in self._screen.files.files.items()
            if self._screen.files.is_gcode(p)
            and not any(x.startswith(".") for x in p.split("/"))
        ]
        if self.che_do == "moi":
            return sorted(((False, p, t) for p, t in tep), key=lambda x: -x[2])
        goc = f"{self.thu_muc}/" if self.thu_muc else ""
        thu_muc, files = {}, []
        for p, t in tep:
            if not p.startswith(goc):
                continue
            con = p[len(goc):]
            if "/" in con:
                d = goc + con.split("/", 1)[0]
                thu_muc[d] = max(thu_muc.get(d, 0), t)
            else:
                files.append((False, p, t))
        ds = [(True, d, t) for d, t in thu_muc.items()]
        return sorted(ds, key=lambda x: -x[2]) + sorted(files, key=lambda x: -x[2])

    def ve(self):
        muc = self.muc()
        tong = max(-(-len(muc) // self.MOI_TRANG), 1)
        self.trang = min(max(self.trang, 0), tong - 1)
        for k, b in self.tab.items():
            (b.get_style_context().add_class if k == self.che_do
             else b.get_style_context().remove_class)("button_active")
        self.tab["thu_muc"].set_label(os.path.basename(self.thu_muc) or "Thư mục")
        for c in self.ds.get_children():
            self.ds.remove(c)
        dau = self.trang * self.MOI_TRANG
        trang = muc[dau:dau + self.MOI_TRANG]
        for m in trang:
            self.ds.pack_start(self.dong(*m), True, True, 0)
        for _i in range(self.MOI_TRANG - len(trang)):
            self.ds.pack_start(Gtk.Label(label="" if muc else "Không có file"), True, True, 0)
        self.len.set_sensitive(self.trang > 0)
        self.xuong.set_sensitive(self.trang < tong - 1)
        self.so_trang.set_label(f"{self.trang + 1}/{tong}")
        self.content.show_all()

    def dong(self, la_thu_muc, duong_dan, luc):
        co = self._gtk.img_scale * 2
        nut = lop(self._gtk.Button(), "nt-ten")
        anh = self._gtk.Image("folder" if la_thu_muc else "file", co, co)
        anh.set_size_request(co, co)
        ten = os.path.basename(duong_dan)
        ten = Gtk.Label(label=ten if la_thu_muc else os.path.splitext(ten)[0], xalign=0,
                        ellipsize=Pango.EllipsizeMode.MIDDLE)
        phu = [f"{datetime.fromtimestamp(luc):%d/%m %H:%M}"]
        tin = {} if la_thu_muc else self._screen.files.files.get(duong_dan, {})
        if tin.get("estimated_time"):
            phu.append(self.format_time(tin["estimated_time"]))
        if self.che_do == "moi" and "/" in duong_dan:
            phu.append(os.path.dirname(duong_dan))
        phu = Gtk.Label(label="  ·  ".join(phu), xalign=0, ellipsize=Pango.EllipsizeMode.END)
        phu.set_name("phu")
        lop(phu, "nt-phu")
        chu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        chu.add(ten)
        chu.add(phu)
        hang = Gtk.Box(spacing=8)
        hang.pack_start(anh, False, False, 2)
        hang.pack_start(chu, True, True, 0)
        nut.add(hang)
        if la_thu_muc:
            nut.connect("clicked", self.mo_thu_muc, duong_dan)
        else:
            nut.connect("clicked", self.confirm_print, duong_dan)
            if self._screen.files.has_thumbnail(duong_dan):
                self.load_image_async(
                    duong_dan, co, co, True,
                    lambda p: anh.set_from_pixbuf(p) if p is not None and anh.get_parent() else None,
                )
        return nut

    def confirm_print(self, widget, filename):
        nut = [
            {"name": _("Delete"), "response": Gtk.ResponseType.REJECT, "style": "nt-do"},
            {"name": _("Cancel"), "response": Gtk.ResponseType.CANCEL, "style": "dialog-info"},
            {"name": _("Print"), "response": Gtk.ResponseType.OK, "style": "nt-xanh"},
        ]
        tin = self._screen.files.get_file_info(filename)
        ten = Gtk.Label(label=os.path.basename(filename), wrap=True, lines=2,
                        wrap_mode=Pango.WrapMode.WORD_CHAR, ellipsize=Pango.EllipsizeMode.END)
        lop(ten, "nt-gio")
        chu = Gtk.Label(use_markup=True, ellipsize=Pango.EllipsizeMode.END, xalign=0,
                        label=self.get_file_info_extended(tin))
        hang = Gtk.Box(vexpand=True)
        hang.pack_start(chu, True, True, 6)
        khung = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, vexpand=True)
        khung.pack_start(ten, False, False, 2)
        khung.pack_start(hang, True, True, 0)
        self._gtk.Dialog(filename, nut, khung, self.confirm_print_response, filename)
        self.load_image_async(filename, 150, 130,
                              callback=lambda p: self._add_print_image(p, hang, filename))


class MenuCon(MenuPanel):
    """Menu con 3 cột, mỗi trang 9 ô lớn."""

    def arrangeMenuItems(self, items, columns=None, expand_last=False):
        # Hai mục hay dùng lên đầu, khỏi phải lật trang
        dau = ("gcode_macros", "network", "fan")
        items = sorted(items, key=lambda i: dau.index(p) if (p := next(iter(i.values()))["panel"])
                       in dau else len(dau))
        luoi_nut = super().arrangeMenuItems(items, columns or 3, expand_last)
        for b in luoi_nut.get_children():
            b.set_size_request(-1, 82)
        return luoi_nut


class DunNhua(extrude_mod.Panel):
    """Bớt số lựa chọn để nút to hơn, sửa chữ nạp/rút cho dễ hiểu."""

    def __init__(self, screen, title):
        goc = self.ks_printer_cfg
        if goc is None or not (goc.get("extrude_distances", "") or goc.get("extrude_speeds", "")):
            self.ks_printer_cfg = {"extrude_distances": "5,10,50", "extrude_speeds": "1,2,5"}
        super().__init__(screen, title)
        self.ks_printer_cfg = goc
        for ten, chu in (("load", "Nạp nhựa"), ("unload", "Rút nhựa")):
            if ten in self.buttons:
                self.buttons[ten].set_label(chu)

    def check_min_temp(self, widget, method, direction):
        co = self.load_filament if direction == "+" else self.unload_filament
        if method == "load_unload" and co:
            chay_nhua(self, NHUA[0] if direction == "+" else NHUA[1])
        else:
            super().check_min_temp(widget, method, direction)


NHUA = ("LOAD_FILAMENT", "UNLOAD_FILAMENT")
NONG_TOI_THIEU = 180


def chay_nhua(panel, macro):
    """Nạp/rút nhựa: không chạy khi đang in, đầu in nguội thì hỏi nung trước."""
    scr, may = panel._screen, panel._printer
    if may.state == "printing":
        scr.show_popup_message("Đang in, hãy tạm dừng trước khi nạp hoặc rút nhựa", 2)
        return
    dau = may.get_stat("toolhead", "extruder") or "extruder"
    nong = float(may.get_stat(dau, "temperature") or 0)
    if nong >= NONG_TOI_THIEU:
        scr._confirm_send_action(
            None, f"<big><b>{macro}</b></big>\n\nĐầu in đang {nong:.0f}°. Chạy macro này?",
            "printer.gcode.script", {"script": macro},
        )
        return
    muc = [
        (ten, int(float(o["extruder"])))
        for ten, o in scr._config.get_preheat_options().items()
        if o.get("extruder") and float(o["extruder"]) >= NONG_TOI_THIEU
    ][:3]
    nut = [{"name": f"{ten} {do}°", "response": i + 1, "style": "nt-cam"}
           for i, (ten, do) in enumerate(muc)]
    nut.append({"name": _("Cancel"), "response": Gtk.ResponseType.CANCEL, "style": "dialog-info"})

    def chon(dialog, tra_loi):
        scr.gtk.remove_dialog(dialog)
        if 1 <= tra_loi <= len(muc):
            do = muc[tra_loi - 1][1]
            scr.show_popup_message(f"Đang nung {do}°, đủ nóng sẽ tự chạy {macro}", 1)
            scr._ws.api.gcode_script(f"M109 S{do}\n{macro}")

    nhan = lop(Gtk.Label(label=f"{macro}\n\nĐầu in mới {nong:.0f}°, còn nguội.\n"
                         "Nung tới mức nào rồi chạy?", vexpand=True,
                         justify=Gtk.Justification.CENTER), "nt-gio")
    scr.gtk.Dialog(macro, nut, nhan, chon)


class Macro(macros_mod.Panel):
    """Mỗi trang 6 ô lớn, bấm cả ô, hỏi lại rồi mới chạy."""

    MOI_TRANG = 6

    def __init__(self, screen, title):
        super().__init__(screen, title)
        self.trang, self.dang_mo = 0, None
        khung = self.labels["macros_menu"]
        for c in khung.get_children():
            khung.remove(c)
        self.o = luoi()
        cot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cot.set_size_request(74, -1)
        cot.set_hexpand(False)
        self.len, self.xuong = self._gtk.Button("arrow-up"), self._gtk.Button("arrow-down")
        self.len.connect("clicked", self.lat, -1)
        self.xuong.connect("clicked", self.lat, 1)
        chon = self._gtk.Button("settings")
        chon.connect("clicked", self.load_menu, "options", "Ẩn / hiện macro")
        self.so_trang = Gtk.Label()
        cot.pack_start(self.len, True, True, 0)
        cot.pack_start(self.so_trang, False, False, 0)
        cot.pack_start(self.xuong, True, True, 0)
        cot.pack_start(chon, True, True, 0)
        hang = Gtk.Box(vexpand=True)
        hang.pack_start(self.o, True, True, 0)
        hang.pack_start(cot, False, True, 0)
        khung.pack_start(hang, True, True, 0)

    def load_gcode_macros(self):
        super().load_gcode_macros()
        self.ve()

    def lat(self, widget, n):
        self.trang += n
        self.ve()

    def ve(self):
        co = {m[12:].strip().upper() for m in self._printer.get_config_section_list("gcode_macro ")}
        ten = [m for m in NHUA if m in co] + sorted(self.macros, key=str.casefold)
        tong = max(-(-len(ten) // self.MOI_TRANG), 1)
        self.trang = min(max(self.trang, 0), tong - 1)
        for c in self.o.get_children():
            self.o.remove(c)
        dau = self.trang * self.MOI_TRANG
        for i in range(self.MOI_TRANG):
            if dau + i < len(ten):
                m = ten[dau + i]
                b = lop(self._gtk.Button(None, m.replace("_", " ")), "nt-vua")
                b.connect("clicked", self.chon_macro, m)
                if m in NHUA:
                    lop(b, "nt-cam")
            else:
                b = Gtk.Label()
            self.o.attach(b, i % 2, i // 2, 1, 1)
        self.len.set_sensitive(self.trang > 0)
        self.xuong.set_sensitive(self.trang < tong - 1)
        self.so_trang.set_label(f"{self.trang + 1}/{tong}")
        self.labels["macros_menu"].show_all()

    def chon_macro(self, widget, m):
        if m in NHUA:
            chay_nhua(self, m)
            return
        if not self.macros[m]["params"]:
            self._screen._confirm_send_action(
                None, f"<big><b>{m}</b></big>\n\nChạy macro này?",
                "printer.gcode.script", {"script": m},
            )
            return
        # Macro có tham số: mở hàng gốc để điền, bấm nút chạy ở bên phải
        hang = self.macros[m]["row"]
        if hang.get_parent():
            hang.get_parent().remove(hang)
        self.dang_mo = self._gtk.ScrolledWindow()
        self.dang_mo.add(hang)
        self.content.remove(self.labels["macros_menu"])
        self.content.add(self.dang_mo)
        self.content.show_all()

    def scroll_to_entry(self, entry):
        if self.dang_mo:
            self.dang_mo.get_vadjustment().set_value(entry.get_allocation().y - 10)

    def back(self):
        self._screen.nut_cuon.cot.hide()
        if self.dang_mo:
            self._screen.remove_keyboard()
            self.content.remove(self.dang_mo)
            self.dang_mo = None
            self.content.add(self.labels["macros_menu"])
            self.content.show_all()
            return True
        return super().back()


class Mang(network_mod.Panel):
    """Bấm cả dòng để nối Wi-Fi."""

    def __init__(self, screen, title):
        super().__init__(screen, title)
        khung = self.labels["main_box"]
        tren = khung.get_children()[0]
        if isinstance(tren.get_children()[0], Gtk.Label):
            tren.remove(tren.get_children()[0])
        khung.remove(self.hidden_button)
        self.hidden_button.set_label("")
        self.hidden_button.set_hexpand(False)
        tren.pack_end(self.hidden_button, False, False, 0)
        for b in (self.hidden_button, self.reload_button):
            b.set_size_request(62, 46)

    def _add_network_row(self, network):
        anh = self._gtk.Image()
        ten = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        tin = lop(Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END), "nt-phu")
        chu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        chu.add(ten)
        chu.add(tin)
        trong = Gtk.Box(spacing=8)
        trong.pack_start(anh, False, False, 4)
        trong.pack_start(chu, True, True, 0)
        noi = lop(self._gtk.Button(), "nt-ten")
        noi.add(trong)
        noi.connect("clicked", self.connect_network, network.ssid)
        xoa = self._gtk.Button("delete", None, None, self.bts)
        xoa.set_hexpand(False)
        xoa.set_size_request(62, -1)
        xoa.connect("clicked", self.remove_confirm_dialog, network.ssid, network.bssid)
        xoa.set_no_show_all(True)
        hang = Gtk.Box()
        hang.set_size_request(-1, 66)
        hang.pack_start(noi, True, True, 0)
        hang.pack_start(xoa, False, True, 0)
        self.network_rows[network.bssid] = hang
        self.networks[network.bssid] = {
            "ssid": network.ssid, "busy": False, "connect": noi, "delete": xoa,
            "icon": anh, "info": tin, "name": ten, "row": hang,
        }
        self.network_list.pack_start(hang, False, True, 0)

    def _update_network_row(self, network):
        super()._update_network_row(network)
        w = self.networks[network.bssid]
        w["name"].set_text(network.ssid)
        trang_thai = "Đang nối" if network.connected else "Đã lưu" if network.known else network.security
        w["info"].set_text(f"{trang_thai}  ·  {network.frequency} GHz  ·  {network.signal_level}%")
        nen = w["connect"].get_style_context()
        (nen.add_class if network.connected else nen.remove_class)("nt-xanh")

    def _update_interface_widget(self):
        super()._update_interface_widget()
        nhieu = len(self.snapshot.devices) > 1  # chỉ một card mạng thì khỏi hiện tên
        self.interface_box.set_no_show_all(not nhieu)
        self.interface_box.set_visible(nhieu)

    def show_add_network(self, ssid=None):
        if self.show_add:
            return
        super().show_add_network(ssid)
        self._screen.nut_cuon.cot.hide()
        o = self.labels["network_psk"]
        o.set_visibility(True)  # màn khó bấm nên cho thấy chữ đang gõ
        nhan = o.get_parent().get_child_at(0, 1)
        nhan.set_label("Mật khẩu ")
        self.labels["save_network"].set_label("Nối")
        self.labels["save_network"].set_size_request(80, 54)
        mang = self._network(ssid)
        if mang is not None and "802.1x" not in mang.security:
            GLib.idle_add(lambda: self._screen.show_keyboard(o) and False)

    def close_add_network(self):
        super().close_add_network()
        self._screen.nut_cuon.cot.hide()


class BanPhimTo:
    """Khi gõ chữ thì ẩn thanh nút trái và thanh tiêu đề để phím to hơn."""

    CAO = 212

    def __init__(self, screen):
        self.screen, self.base = screen, screen.base_panel
        self.goc_hien, self.goc_an = screen.show_keyboard, screen.remove_keyboard
        screen.gtk.keyboard_height = self.CAO
        screen.show_keyboard, screen.remove_keyboard = self.hien, self.an

    def phu(self, hien):
        for w in (self.base.action_bar, self.base.titlebar):
            w.set_no_show_all(not hien)
            w.set_visible(hien)

    def hien(self, entry=None, event=None, box=None, close_cb=None):
        self.screen.nut_cuon.cot.hide()
        self.phu(False)
        self.goc_hien(entry, event, box, close_cb)
        GLib.timeout_add(150, self.keo_toi, entry)

    def keo_toi(self, entry):
        """Đưa ô đang gõ vào phần còn nhìn thấy."""
        cha = entry and entry.get_ancestor(Gtk.ScrolledWindow)
        if cha:
            vi_tri = entry.translate_coordinates(cha.get_child().get_child(), 0, 0)
            if vi_tri:
                a = cha.get_vadjustment()
                a.set_value(vi_tri[1] + entry.get_allocated_height() / 2 - a.get_page_size() / 2)
        return False

    def an(self, *args, **kwargs):
        self.goc_an(*args, **kwargs)
        self.phu(True)


QuatGoc = fan_mod.Panel


class QuatPhan(ScreenPanel):
    """Bấm thẳng mức quạt thay cho kéo thanh trượt."""

    def __init__(self, screen, title):
        super().__init__(screen, title or _("Fan"))
        self.nhan = lop(Gtk.Label(), "nt-nhap")
        self.nhan.set_size_request(-1, 60)
        g = luoi()
        for i, pt in enumerate((0, 20, 40, 60, 80, 100)):
            b = lop(self._gtk.Button(None, f"{pt}%" if pt else "Tắt", lines=1), "nt-so")
            b.connect("clicked", self.dat, pt)
            g.attach(b, i % 3, i // 3, 1, 1)
        self.content.pack_start(self.nhan, False, True, 0)
        self.content.pack_start(g, True, True, 0)

    def dat(self, widget, pt):
        self._screen._ws.api.gcode_script(f"M106 S{round(pt * 2.55)}" if pt else "M107")

    def process_update(self, action, data):
        if action == "notify_status_update" and self._printer:
            self.nhan.set_label(f"Quạt đang {self._printer.get_fan_speed('fan') * 100:.0f}%")


def chon_man_quat(screen, title):
    # Máy có thêm quạt điều khiển được thì dùng màn gốc cho đủ
    quat = screen.printer.get_fans()
    don = "fan" in quat and not any(q.startswith("fan_generic") for q in quat)
    return (QuatPhan if don else QuatGoc)(screen, title)


class NutCuon:
    """Cột nút lên/xuống tự hiện khi màn hình đang mở có phần phải cuộn."""

    def __init__(self, screen):
        self.screen, self.base = screen, screen.base_panel
        self.cot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, homogeneous=True, no_show_all=True)
        self.cot.set_size_request(66, -1)
        self.cot.set_hexpand(False)
        for anh, n in (("arrow-up", -1), ("arrow-down", 1)):
            b = screen.gtk.Button(anh)
            b.connect("clicked", self.cuon, n)
            b.show_all()
            self.cot.pack_start(b, True, True, 0)
        self.base.main_grid.attach(self.cot, 2, 1, 1, 1)

        goc_them, goc_cuon = self.base.add_content, screen.gtk.ScrolledWindow

        def them(panel):
            self.cot.hide()
            goc_them(panel)
            GLib.idle_add(self.xet)

        def tao(steppers=True, **kwargs):
            sw = goc_cuon(steppers=False, **kwargs)
            sw.get_vadjustment().connect("changed", lambda *a: GLib.idle_add(self.xet))
            return sw

        self.base.add_content = them
        screen.gtk.ScrolledWindow = tao

    def tim(self, w):
        if not w.get_mapped():
            return
        if isinstance(w, Gtk.ScrolledWindow):
            a = w.get_vadjustment()
            if a.get_upper() - a.get_page_size() > 8:
                yield w
        elif isinstance(w, Gtk.Container):
            for c in w.get_children():
                yield from self.tim(c)

    def xet(self):
        # Chỉ hiện thêm, không tự ẩn, để bố cục khỏi nhấp nháy qua lại
        if self.screen.keyboard is None and not self.cot.get_visible() and next(self.tim(self.base.content), None):
            self.cot.show()
        return False

    def cuon(self, widget, n):
        ds = list(self.tim(self.base.content))
        if ds:
            a = max(ds, key=lambda w: w.get_allocated_width() * w.get_allocated_height()
                    ).get_vadjustment()
            a.set_value(a.get_value() + n * a.get_page_size() * 0.8)


def init(screen):
    if screen.vertical_mode or screen.width > 600:
        logging.info("nut_to: chỉ dành cho màn nhỏ nằm ngang, bỏ qua")
        return
    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER
    )
    khung = screen.base_panel.main_grid
    for canh, px in LE.items():
        getattr(khung, f"set_margin_{canh}")(px)
    g = screen.gtk
    cao = screen.height - LE["top"] - LE["bottom"]
    g.action_bar_width, g.action_bar_height = RONG_THANH, cao
    g.content_width = screen.width - LE["start"] - LE["end"] - RONG_THANH
    g.content_height = cao - g.titlebar_height
    screen.base_panel.action_bar.set_size_request(RONG_THANH, cao)
    screen.base_panel.action_bar.set_spacing(0)
    screen.nut_cuon = NutCuon(screen)
    move_mod.Panel.distances = [".1", "1", "10", "25", "50"]
    move_mod.Panel.distance = "10"
    extrude_mod.Panel = DunNhua
    BanPhimTo(screen)
    macros_mod.Panel = Macro
    if Mang.__bases__[0].__module__ == "panels.network":  # máy dùng bản dự phòng thì giữ nguyên
        network_mod.Panel = Mang
    fan_mod.Panel = chon_man_quat
    menu_mod.Panel = MenuCon
    gcodes_mod.Panel = ChonFile
    main_menu_mod.Panel = MenuChinh
    temperature_mod.Panel = NhietDo
    job_status_mod.Panel = DangIn
