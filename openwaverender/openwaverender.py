#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import math

import gi
gi.require_version('Gimp', '3.0')
from gi.repository import Gimp
gi.require_version('GimpUi', '3.0')
from gi.repository import GimpUi
gi.require_version('Gegl', '0.4')
from gi.repository import Gegl
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
from gi.repository import GLib
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


PRESETS = {
    0: None,  # Custom
    1: {"distort": 100.0, "freq": 450.0, "phase": 55.0, "thick": 2, "pitch": 2.0, "dens": 5, "decay": 1, "glow": 250.0, "limit": True, "xshift": 2, "yshift": 1, "gen": 7, "cmprs": 250.0},
    2: {"distort": -20.0, "freq": 500.0, "phase": 100.0, "thick": 2, "pitch": 2.0, "dens": 7, "decay": 1, "glow": 250.0, "limit": True, "xshift": 2, "yshift": 1, "gen": 10, "cmprs": 900.0},
    3: {"distort": -60.0, "freq": 495.0, "phase": 20.0, "thick": 2, "pitch": 1.8, "dens": 5, "decay": 1, "glow": 250.0, "limit": True, "xshift": 1, "yshift": 1, "gen": 1, "cmprs": 1.0},
    4: {"distort": 100.0, "freq": 140.0, "phase": 155.0, "thick": 1, "pitch": 2.2, "dens": 2, "decay": 1, "glow": 250.0, "limit": True, "xshift": 2, "yshift": 1, "gen": 2, "cmprs": 900.0},
    5: {"distort": 100.0, "freq": 350.0, "phase": 30.0, "thick": 2, "pitch": 1.2, "dens": 3, "decay": 2, "glow": 250.0, "limit": False, "xshift": 10, "yshift": 1, "gen": 2, "cmprs": 100.0},
    6: {"distort": 50.0, "freq": 240.0, "phase": 30.0, "thick": 2, "pitch": 1.4, "dens": 3, "decay": 1, "glow": 250.0, "limit": True, "xshift": 4, "yshift": 1, "gen": 10, "cmprs": 800.0},
    7: {"distort": 300.0, "freq": 300.0, "phase": 50.0, "thick": 1, "pitch": 1.8, "dens": 2, "decay": 1, "glow": 200.0, "limit": True, "xshift": 1, "yshift": 1, "gen": 1, "cmprs": 1.0},
    8: {"distort": -450.0, "freq": 1.0, "phase": 20.0, "thick": 2, "pitch": 2.2, "dens": 5, "decay": 1, "glow": 250.0, "limit": True, "xshift": 10, "yshift": 1, "gen": 1, "cmprs": 850.0},
    9: {"distort": 70.0, "freq": 450.0, "phase": 40.0, "thick": 2, "pitch": 1.7, "dens": 5, "decay": 5, "fade": 255.0, "glow": 250.0, "limit": True, "xshift": 2, "yshift": 1, "gen": 7, "cmprs": 250.0},
}


def process_openwaverender_numpy(raw_bytes, width, height, p):
    src = np.frombuffer(raw_bytes, dtype=np.uint8).reshape((height, width, 4)).astype(np.float32)

    alpha = src[:, :, 3] / 255.0
    lum = (0.299 * src[:, :, 0] + 0.587 * src[:, :, 1] + 0.114 * src[:, :, 2]) * alpha

    line_period = max(2, int(round(p["dens"] * 1.4)))
    thickness_ratio = min(0.95, max(0.12, (p["thick"] / 5.0) * 0.72 * (p["pitch"] / 2.0)))
    freq_scale = (501.0 - p["freq"]) * 0.00045 + 0.003
    phase_rad = (p["phase"] / 155.0) * math.pi * 2.0
    distort_amp = (p["distort"] / 500.0) * (width * 0.14)

    wave_len = max(8.0, (901.0 - p["cmprs"]) * 0.28)
    x_amp = (p["xshift"] - 1.0) * 3.5
    y_amp = (p["yshift"] - 1.0) * 3.5
    generators = max(1, int(round(p["gen"])))

    if p["fade"] >= 255.0:
        out_black = p["fade"] - 255.0
        out_white = 255.0
    else:
        out_black = 0.0
        out_white = p["fade"]

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)

    sq_x = np.zeros((height, width), dtype=np.float32)
    sq_y = np.zeros((height, width), dtype=np.float32)
    for g in range(1, generators + 1):
        s1 = np.sin(((yy * g) / wave_len) * math.pi * 2.0 + phase_rad)
        s2 = np.cos(((xx * g) / wave_len) * math.pi * 2.0 - phase_rad)
        sq_x += np.where(s1 >= 0.0, 1.0, -1.0) / g
        sq_y += np.where(s2 >= 0.0, 1.0, -1.0) / g

    sx = np.clip(np.round(xx + sq_x * x_amp).astype(np.int32), 0, width - 1)
    sy = np.clip(np.round(yy + sq_y * y_amp).astype(np.int32), 0, height - 1)

    l_val = lum[sy, sx]

    if p["limit"]:
        below = l_val < p["thresh"]
        l_val = np.where(
            below,
            l_val * max(0.0, 1.0 - p["range"] / 15.0),
            np.minimum(255.0, l_val + p["range"] * 8.0)
        )

    lum_norm = l_val / 255.0
    ortho_axis = yy if p["vertical"] else xx
    main_axis = xx if p["vertical"] else yy

    wave_offset = (
        np.sin(ortho_axis * freq_scale + phase_rad) * distort_amp * (0.35 + lum_norm)
        + (lum_norm - 0.5) * distort_amp * 0.9
    )

    axis_coord = main_axis + wave_offset
    mod_pos = np.mod(axis_coord, line_period) / float(line_period)
    dist_from_center = np.abs(mod_pos - 0.5) * 2.0

    dynamic_width = thickness_ratio * (0.2 + 0.95 * lum_norm)
    inside = dist_from_center < dynamic_width
    edge = 1.0 - (dist_from_center / np.maximum(0.001, dynamic_width))
    line_intensity = np.where(
        inside,
        np.minimum(1.0, edge * 2.2) * (0.35 + 0.65 * lum_norm),
        0.0
    )

    if p["decay"] > 1:
        grid_period = max(2, int(round(p["decay"] * 3)))
        grid_mask = (np.mod(ortho_axis.astype(np.int32), grid_period) == 0)
        line_intensity = np.where(grid_mask, line_intensity * 0.55, line_intensity)

    raw_mask = line_intensity * 255.0

    # Glow (box blur separabile veloce via cumsum)
    glow_radius = max(0, int(round((p["glow"] / 250.0) * 8.0)))
    glow_strength = (p["glow"] / 250.0) * 0.65
    if glow_radius > 0 and glow_strength > 0.01:
        k = glow_radius * 2 + 1
        pad_h = np.pad(raw_mask, ((0, 0), (glow_radius, glow_radius)), mode='edge')
        cs_h = np.cumsum(np.pad(pad_h, ((0, 0), (1, 0)), mode='constant'), axis=1)
        blur_h = (cs_h[:, k:] - cs_h[:, :-k]) / float(k)

        pad_v = np.pad(blur_h, ((glow_radius, glow_radius), (0, 0)), mode='edge')
        cs_v = np.cumsum(np.pad(pad_v, ((1, 0), (0, 0)), mode='constant'), axis=0)
        blur_v = (cs_v[k:, :] - cs_v[:-k, :]) / float(k)

        final_mask = np.minimum(255.0, raw_mask + blur_v * glow_strength)
    else:
        final_mask = raw_mask

    scale = (out_white - out_black) / 255.0
    val = np.clip(np.round(out_black + final_mask * scale), 0, 255)

    out = np.zeros((height, width, 4), dtype=np.uint8)
    color_mode = p.get("color_mode", 0)

    if color_mode == 1:
        sampled_rgb = src[sy, sx, :3]
        max_c = np.maximum(np.max(sampled_rgb, axis=2, keepdims=True), 1.0)
        norm_rgb = sampled_rgb / max_c
        colored = np.clip(np.round(norm_rgb * val[:, :, None]), 0, 255).astype(np.uint8)
        out[:, :, :3] = colored
    elif color_mode == 2:
        out[:, :, 0] = np.clip(np.round(val * 0.22), 0, 255).astype(np.uint8)
        out[:, :, 1] = np.clip(np.round(val * 0.85), 0, 255).astype(np.uint8)
        out[:, :, 2] = val.astype(np.uint8)
    else:
        v_u8 = val.astype(np.uint8)
        out[:, :, 0] = v_u8
        out[:, :, 1] = v_u8
        out[:, :, 2] = v_u8

    out[:, :, 3] = 255
    return out.tobytes()


def process_openwaverender_fallback(raw_bytes, width, height, p):
    src = memoryview(raw_bytes)
    out = bytearray(width * height * 4)
    lum = [0.0] * (width * height)

    for i in range(width * height):
        idx = i * 4
        a = src[idx + 3] / 255.0
        lum[i] = (0.299 * src[idx] + 0.587 * src[idx + 1] + 0.114 * src[idx + 2]) * a

    line_period = max(2, int(round(p["dens"] * 1.4)))
    thickness_ratio = min(0.95, max(0.12, (p["thick"] / 5.0) * 0.72 * (p["pitch"] / 2.0)))
    freq_scale = (501.0 - p["freq"]) * 0.00045 + 0.003
    phase_rad = (p["phase"] / 155.0) * math.pi * 2.0
    distort_amp = (p["distort"] / 500.0) * (width * 0.14)
    wave_len = max(8.0, (901.0 - p["cmprs"]) * 0.28)
    x_amp = (p["xshift"] - 1.0) * 3.5
    y_amp = (p["yshift"] - 1.0) * 3.5
    generators = max(1, int(round(p["gen"])))

    out_black = (p["fade"] - 255.0) if p["fade"] >= 255.0 else 0.0
    out_white = 255.0 if p["fade"] >= 255.0 else p["fade"]
    scale = (out_white - out_black) / 255.0

    for y in range(height):
        for x in range(width):
            sq_x = 0.0
            sq_y = 0.0
            for g in range(1, generators + 1):
                s1 = math.sin(((y * g) / wave_len) * math.pi * 2.0 + phase_rad)
                s2 = math.cos(((x * g) / wave_len) * math.pi * 2.0 - phase_rad)
                sq_x += (1.0 if s1 >= 0.0 else -1.0) / g
                sq_y += (1.0 if s2 >= 0.0 else -1.0) / g

            sx = max(0, min(width - 1, int(round(x + sq_x * x_amp))))
            sy = max(0, min(height - 1, int(round(y + sq_y * y_amp))))
            l_val = lum[sy * width + sx]

            if p["limit"]:
                if l_val < p["thresh"]:
                    l_val *= max(0.0, 1.0 - p["range"] / 15.0)
                else:
                    l_val = min(255.0, l_val + p["range"] * 8.0)

            lum_norm = l_val / 255.0
            ortho = y if p["vertical"] else x
            main = x if p["vertical"] else y
            wave_offset = (
                math.sin(ortho * freq_scale + phase_rad) * distort_amp * (0.35 + lum_norm)
                + (lum_norm - 0.5) * distort_amp * 0.9
            )
            axis_coord = main + wave_offset
            mod_pos = (((axis_coord % line_period) + line_period) % line_period) / float(line_period)
            dist = abs(mod_pos - 0.5) * 2.0
            dyn_w = thickness_ratio * (0.2 + 0.95 * lum_norm)

            intensity = 0.0
            if dist < dyn_w:
                edge = 1.0 - dist / max(0.001, dyn_w)
                intensity = min(1.0, edge * 2.2) * (0.35 + 0.65 * lum_norm)

            v = max(0, min(255, int(round(out_black + (intensity * 255.0) * scale))))
            o_idx = (y * width + x) * 4
            out[o_idx] = v
            out[o_idx + 1] = v
            out[o_idx + 2] = v
            out[o_idx + 3] = 255

    return bytes(out)


class OpenWaveRenderDialog(GimpUi.Dialog):
    def __init__(self, params, on_preview_callback):
        super().__init__(title="OpenWaveRender — Scanline & Wave Distortion", use_header_bar=True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_keep_above(True)
        self.params = dict(params)
        self.widgets = {}
        self._updating_preset = False
        self._on_preview_callback = on_preview_callback
        self._debounce_id = None
        self.live_preview_enabled = True

        self.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        self.add_button("_Render", Gtk.ResponseType.OK)
        self.set_default_response(Gtk.ResponseType.OK)
        self.set_default_size(390, 650)

        content = self.get_content_area()
        content.set_border_width(12)
        content.set_spacing(8)

        # Toggle Live Preview in cima
        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        chk_preview = Gtk.CheckButton(label="Live Canvas Preview")
        chk_preview.set_active(True)
        chk_preview.connect("toggled", self._on_toggle_preview)
        top_bar.pack_start(chk_preview, False, False, 0)
        content.pack_start(top_bar, False, False, 0)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        content.add(scrolled)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        vbox.set_margin_end(8)
        scrolled.add(vbox)

        # Preset & Color Mode
        preset_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        preset_lbl = Gtk.Label(label="Preset:")
        preset_lbl.set_xalign(0.0)
        preset_combo = Gtk.ComboBoxText()
        preset_names = [
            "Custom",
            "1 - Wave Preset",
            "2 - Signal Preset",
            "3 - Chaos Preset",
            "4 - CRT LED Preset",
            "5 - Raw LED Preset",
            "6 - Glitch Preset",
            "7 - Jagged Preset",
            "8 - Modular Preset",
            "9 - Particle Preset",
        ]
        for name in preset_names:
            preset_combo.append_text(name)
        preset_combo.set_active(self.params["preset"])
        preset_combo.connect("changed", self.on_preset_changed)
        preset_box.pack_start(preset_lbl, False, False, 0)
        preset_box.pack_end(preset_combo, True, True, 0)
        vbox.pack_start(preset_box, False, False, 0)

        color_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        color_lbl = Gtk.Label(label="Color Mode:")
        color_combo = Gtk.ComboBoxText()
        color_combo.append_text("Mono (B&W)")
        color_combo.append_text("Original Color (FX Color)")
        color_combo.append_text("Cyan CRT Tint")
        color_combo.set_active(self.params["color_mode"])
        color_combo.connect("changed", lambda c: self._set_param("color_mode", c.get_active()))
        color_box.pack_start(color_lbl, False, False, 0)
        color_box.pack_end(color_combo, True, True, 0)
        vbox.pack_start(color_box, False, False, 0)

        # Sezione 1: WAVEFORM MODIFIERS
        vbox.pack_start(self._make_header("WAVEFORM MODIFIERS"), False, False, 4)
        self._add_slider(vbox, "thresh", "Cutoff", 1.0, 255.0, 1.0, 0)
        self._add_slider(vbox, "range", "Range", 0.2, 15.0, 0.1, 1)
        self._add_slider(vbox, "fade", "Fade", 1.0, 510.0, 1.0, 0)
        self._add_slider(vbox, "distort", "Distortion", -500.0, 500.0, 1.0, 0)
        self._add_slider(vbox, "freq", "Frequency", 1.0, 500.0, 1.0, 0)
        self._add_slider(vbox, "phase", "Phase", 1.0, 155.0, 1.0, 0)

        # Sezione 2: LINE CONTROLLERS
        vbox.pack_start(self._make_header("LINE CONTROLLERS"), False, False, 4)
        self._add_slider(vbox, "thick", "Thickness", 1.0, 5.0, 1.0, 0)
        self._add_slider(vbox, "pitch", "Pitch", 0.2, 3.0, 0.1, 1)
        self._add_slider(vbox, "dens", "Density", 2.0, 12.0, 1.0, 0)
        self._add_slider(vbox, "decay", "Decay", 1.0, 5.0, 1.0, 0)
        self._add_slider(vbox, "glow", "Glow", 1.0, 250.0, 1.0, 0)

        orient_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        orient_lbl = Gtk.Label(label="Orientation:")
        rb_vert = Gtk.RadioButton.new_with_label_from_widget(None, "Vertical")
        rb_horiz = Gtk.RadioButton.new_with_label_from_widget(rb_vert, "Horizontal")
        rb_vert.set_active(self.params["vertical"])
        rb_horiz.set_active(not self.params["vertical"])
        rb_vert.connect("toggled", lambda b: self._set_param("vertical", b.get_active()))
        self.widgets["vertical"] = rb_vert
        self.widgets["horizontal"] = rb_horiz
        orient_box.pack_start(orient_lbl, False, False, 0)
        orient_box.pack_start(rb_vert, False, False, 0)
        orient_box.pack_start(rb_horiz, False, False, 0)
        vbox.pack_start(orient_box, False, False, 2)

        chk_limit = Gtk.CheckButton(label="Limit (Cutoff & Range)")
        chk_limit.set_active(self.params["limit"])
        chk_limit.connect("toggled", lambda b: self._set_param("limit", b.get_active()))
        self.widgets["limit"] = chk_limit
        vbox.pack_start(chk_limit, False, False, 2)

        # Sezione 3: FILTER CONTROLLERS
        vbox.pack_start(self._make_header("FILTER CONTROLLERS"), False, False, 4)
        self._add_slider(vbox, "xshift", "X Shift", 1.0, 10.0, 1.0, 0)
        self._add_slider(vbox, "yshift", "Y Shift", 1.0, 10.0, 1.0, 0)
        self._add_slider(vbox, "gen", "Generators", 1.0, 10.0, 1.0, 0)
        self._add_slider(vbox, "cmprs", "Compress", 1.0, 900.0, 1.0, 0)

        self.show_all()
        self.schedule_preview()

    def _on_toggle_preview(self, chk):
        self.live_preview_enabled = chk.get_active()
        if self._on_preview_callback:
            self._on_preview_callback(self.params, visible=self.live_preview_enabled)

    def schedule_preview(self):
        if not self.live_preview_enabled or not self._on_preview_callback:
            return
        if self._debounce_id is not None:
            GLib.source_remove(self._debounce_id)
        self._debounce_id = GLib.timeout_add(110, self._run_debounced_preview)

    def _run_debounced_preview(self):
        self._debounce_id = None
        if self.live_preview_enabled and self._on_preview_callback:
            self._on_preview_callback(self.params, visible=True)
        return False

    def _make_header(self, text):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        lbl = Gtk.Label()
        lbl.set_markup(f"<b>{text}</b>")
        lbl.set_xalign(0.0)
        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        box.pack_start(lbl, False, False, 0)
        box.pack_start(sep, False, False, 0)
        return box

    def _add_slider(self, parent, key, label_text, min_v, max_v, step, digits):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label=label_text)
        lbl.set_width_chars(11)
        lbl.set_xalign(0.0)

        adj = Gtk.Adjustment(
            value=float(self.params[key]),
            lower=min_v,
            upper=max_v,
            step_increment=step,
            page_increment=step * 5.0,
            page_size=0.0
        )
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj)
        scale.set_digits(digits)
        scale.set_value_pos(Gtk.PositionType.RIGHT)
        scale.set_hexpand(True)
        adj.connect("value-changed", lambda a: self._set_param(key, a.get_value()))

        self.widgets[key] = adj
        row.pack_start(lbl, False, False, 0)
        row.pack_start(scale, True, True, 0)
        parent.pack_start(row, False, False, 0)

    def _set_param(self, key, val):
        self.params[key] = val
        if not self._updating_preset:
            self.schedule_preview()

    def on_preset_changed(self, combo):
        idx = combo.get_active()
        self.params["preset"] = idx
        preset_data = PRESETS.get(idx)
        if not preset_data:
            return
        self._updating_preset = True
        for k, v in preset_data.items():
            self.params[k] = v
            if k in self.widgets:
                w = self.widgets[k]
                if isinstance(w, Gtk.Adjustment):
                    w.set_value(float(v))
                elif isinstance(w, Gtk.CheckButton):
                    w.set_active(bool(v))
        self._updating_preset = False
        self.schedule_preview()


class OpenWaveRenderPlugin(Gimp.PlugIn):
    def do_query_procedures(self):
        return ["plug-in-openwaverender"]

    def do_set_i18n(self, name):
        return False

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(
            self,
            name,
            Gimp.PDBProcType.PLUGIN,
            self.run,
            None
        )
        procedure.set_image_types("RGB*, GRAY*")
        procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE)
        procedure.set_menu_label("_OpenWaveRender...")
        procedure.add_menu_path("<Image>/Filters/Distorts")
        procedure.set_documentation(
            "Genera effetti scanline, wave displacement e glitch con anteprima in tempo reale",
            "Porting per GIMP 3.2 di OpenWaveRender con Live Preview",
            name
        )
        procedure.set_attribution("OpenWaveRender Port", "OpenWaveRender Port", "2026")
        return procedure

    def run(self, procedure, run_mode, image, drawables, config, run_data):
        if len(drawables) != 1:
            error = GLib.Error.new_literal(
                Gimp.PlugIn.error_quark(),
                "Seleziona un singolo livello prima di avviare OpenWaveRender.",
                0
            )
            return procedure.new_return_values(Gimp.PDBStatusType.CALLING_ERROR, error)

        drawable = drawables[0]

        params = {
            "preset": 1,
            "color_mode": 0,
            "thresh": 128.0,
            "range": 0.2,
            "fade": 255.0,
            "distort": 100.0,
            "freq": 450.0,
            "phase": 55.0,
            "thick": 2.0,
            "pitch": 2.0,
            "dens": 5.0,
            "decay": 1.0,
            "glow": 250.0,
            "vertical": True,
            "limit": True,
            "xshift": 2.0,
            "yshift": 1.0,
            "gen": 7.0,
            "cmprs": 250.0,
        }

        Gegl.init(None)
        width = drawable.get_width()
        height = drawable.get_height()
        _, off_x, off_y = drawable.get_offsets()

        src_buffer = drawable.get_buffer()
        rect = Gegl.Rectangle.new(0, 0, width, height)
        raw_bytes = src_buffer.get(rect, 1.0, "R'G'B'A u8", Gegl.AbyssPolicy.CLAMP)

        image.undo_group_start()

        preview_layer = Gimp.Layer.new(
            image,
            "OpenWaveRender Preview",
            width,
            height,
            Gimp.ImageType.RGBA_IMAGE,
            100.0,
            Gimp.LayerMode.NORMAL
        )
        preview_layer.set_offsets(off_x, off_y)
        parent = drawable.get_parent()
        pos = image.get_item_position(drawable)
        image.insert_layer(preview_layer, parent, pos)

        def update_preview_layer(current_params, visible=True):
            preview_layer.set_visible(visible)
            if visible:
                if HAS_NUMPY:
                    out_bytes = process_openwaverender_numpy(raw_bytes, width, height, current_params)
                else:
                    out_bytes = process_openwaverender_fallback(raw_bytes, width, height, current_params)

                dst_buffer = preview_layer.get_buffer()
                dst_buffer.set(rect, "R'G'B'A u8", out_bytes)
                dst_buffer.flush()
                preview_layer.update(0, 0, width, height)
            Gimp.displays_flush()

        if run_mode == Gimp.RunMode.INTERACTIVE:
            GimpUi.init("plug-in-openwaverender")
            dialog = OpenWaveRenderDialog(params, update_preview_layer)
            response = dialog.run()
            final_params = dialog.params
            if dialog._debounce_id is not None:
                GLib.source_remove(dialog._debounce_id)
            dialog.destroy()

            if response != Gtk.ResponseType.OK:
                image.remove_layer(preview_layer)
                image.undo_group_end()
                Gimp.displays_flush()
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)

            update_preview_layer(final_params, visible=True)
            preview_layer.set_name("OpenWaveRender")
            image.undo_group_end()
            Gimp.displays_flush()
        else:
            update_preview_layer(params, visible=True)
            preview_layer.set_name("OpenWaveRender")
            image.undo_group_end()
            Gimp.displays_flush()

        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, None)


Gimp.main(OpenWaveRenderPlugin.__gtype__, sys.argv)
