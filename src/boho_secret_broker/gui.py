"""Cross-platform graphical client for Boho Secret Broker."""

from __future__ import annotations

import argparse
import threading
from functools import partial
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .client import default_config_path, invoke, load_host, read_json, validate_manifest
from .errors import ClientError
from .gui_model import (
    build_file_payload,
    build_store_payload,
    demo_manifest,
    display_filename,
    validate_target_alias,
)


COLORS = {
    "ink": "#173332",
    "ink_soft": "#526564",
    "pine": "#123B39",
    "pine_light": "#1D514D",
    "cream": "#F5F1E8",
    "paper": "#FFFFFF",
    "line": "#DCDDD6",
    "clay": "#D76A45",
    "clay_dark": "#B85132",
    "sage": "#DDE8DE",
    "sage_dark": "#2F6B55",
    "gold": "#E7C77B",
    "muted": "#81908E",
    "danger": "#9D3D38",
}


class BrokerController:
    """Thin GUI adapter around the audited command-line client functions."""

    def __init__(self, config_path: Path, profile: str) -> None:
        self.config_path = config_path
        self.profile = profile

    def _host(self) -> dict[str, Any]:
        return load_host(self.config_path, self.profile)

    def probe(self) -> dict[str, Any]:
        from .client import request_id

        return invoke(
            self._host(),
            {"protocol_version": 1, "action": "capabilities", "request_id": request_id("probe")},
        )

    def store(
        self, manifest: dict[str, Any], values: dict[str, str], allow_overwrite: bool
    ) -> dict[str, Any]:
        return invoke(self._host(), build_store_payload(manifest, values, allow_overwrite))

    def put_file(self, target: str, path: Path, allow_overwrite: bool) -> dict[str, Any]:
        return invoke(self._host(), build_file_payload(target, path, allow_overwrite))


class DemoController:
    """Offline controller used for documentation and evaluation."""

    profile = "Example receiver"

    def probe(self) -> dict[str, Any]:
        return {
            "ok": True,
            "action": "capabilities",
            "result": "demo",
            "protocol_version": 1,
            "actions": ["capabilities", "status", "store", "put_file"],
        }

    def store(
        self, manifest: dict[str, Any], values: dict[str, str], allow_overwrite: bool
    ) -> dict[str, Any]:
        payload = build_store_payload(manifest, values, allow_overwrite)
        return {
            "ok": True,
            "action": "store",
            "result": "demo_not_sent",
            "reference": payload["reference"],
            "field_count": len(payload["fields"]),
        }

    def put_file(self, target: str, path: Path, allow_overwrite: bool) -> dict[str, Any]:
        validate_target_alias(target)
        return {
            "ok": True,
            "action": "put_file",
            "result": "demo_not_sent",
            "target": target,
            "filename": display_filename(str(path)),
            "allow_overwrite": allow_overwrite,
        }


class BrokerApp:
    """Polished Tk interface with no separate transport or secret-storage path."""

    def __init__(
        self,
        root: Any,
        *,
        config_path: Path,
        profile: str,
        manifest_path: Path | None,
        demo: bool,
        initial_view: str,
    ) -> None:
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.root = root
        self.config_path = config_path
        self.demo = demo
        self.controller: BrokerController | DemoController = (
            DemoController() if demo else BrokerController(config_path, profile)
        )
        self.manifest: dict[str, Any] | None = demo_manifest() if demo else None
        self.manifest_path = manifest_path
        self.field_vars: dict[str, Any] = {}
        self.file_path = tk.StringVar(value="signing-key.pem" if demo else "")
        self.target_var = tk.StringVar(value="example.service.signing-key" if demo else "")
        self.overwrite_var = tk.BooleanVar(value=False)
        self.profile_var = tk.StringVar(value="Example receiver" if demo else profile)
        self.status_var = tk.StringVar(
            value="Offline demo · nothing sent" if demo else "Ready"
        )
        self.status_kind = "info"
        self.busy = False
        self.nav_buttons: dict[str, Any] = {}

        root.title(f"Boho Secret Broker {__version__}")
        root.geometry("1180x720")
        root.minsize(1080, 680)
        root.configure(bg=COLORS["cream"])
        root.option_add("*Font", "{Segoe UI} 10")
        self._configure_styles()
        self._build_shell()
        root.update_idletasks()
        if manifest_path is not None and not demo:
            self._load_manifest(manifest_path)
        self.show_view("overview")
        if initial_view != "overview":
            root.after(100, lambda: self.show_view(initial_view))

    def _configure_styles(self) -> None:
        style = self.ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except self.tk.TclError:
            pass
        style.configure(
            "Primary.TButton",
            background=COLORS["clay"],
            foreground="white",
            borderwidth=0,
            padding=(22, 13),
            font=("Segoe UI Semibold", 10),
        )
        style.map("Primary.TButton", background=[("active", COLORS["clay_dark"])])
        style.configure(
            "Secondary.TButton",
            background=COLORS["paper"],
            foreground=COLORS["pine"],
            bordercolor=COLORS["line"],
            padding=(18, 12),
            font=("Segoe UI Semibold", 10),
        )
        style.map("Secondary.TButton", background=[("active", COLORS["sage"])])
        style.configure(
            "Broker.TEntry",
            fieldbackground=COLORS["paper"],
            foreground=COLORS["ink"],
            bordercolor=COLORS["line"],
            lightcolor=COLORS["line"],
            darkcolor=COLORS["line"],
            padding=11,
        )
        style.configure(
            "Broker.TCombobox",
            fieldbackground=COLORS["paper"],
            foreground=COLORS["ink"],
            padding=10,
        )
        style.configure(
            "Broker.TCheckbutton",
            background=COLORS["paper"],
            foreground=COLORS["ink_soft"],
            font=("Segoe UI", 9),
        )

    def _build_shell(self) -> None:
        self.sidebar = self.tk.Frame(self.root, bg=COLORS["pine"], width=258)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.content = self.tk.Frame(self.root, bg=COLORS["cream"])
        self.content.pack(side="left", fill="both", expand=True)

        brand = self.tk.Frame(self.sidebar, bg=COLORS["pine"])
        brand.pack(fill="x", padx=26, pady=(28, 30))
        mark = self._mosaic(brand, 42, COLORS["pine"])
        mark.pack(side="left")
        brand_text = self.tk.Frame(brand, bg=COLORS["pine"])
        brand_text.pack(side="left", padx=(11, 0))
        self.tk.Label(
            brand_text,
            text="BOHO",
            bg=COLORS["pine"],
            fg="white",
            font=("Segoe UI Semibold", 13),
        ).pack(anchor="w")
        self.tk.Label(
            brand_text,
            text="SECRET BROKER",
            bg=COLORS["pine"],
            fg="#9FC0BC",
            font=("Segoe UI Semibold", 8),
        ).pack(anchor="w")

        nav = [
            ("overview", "Overview", "01"),
            ("store", "Store a secret", "02"),
            ("file", "Send a small file", "03"),
            ("connection", "Connection", "04"),
        ]
        for key, label, number in nav:
            button = self.tk.Button(
                self.sidebar,
                text=f"  {number}    {label}",
                command=partial(self.show_view, key),
                anchor="w",
                relief="flat",
                bd=0,
                bg=COLORS["pine"],
                fg="#D8E4E1",
                activebackground=COLORS["pine_light"],
                activeforeground="white",
                cursor="hand2",
                padx=18,
                pady=14,
                font=("Segoe UI Semibold", 10),
            )
            button.pack(fill="x", padx=16, pady=3)
            self.nav_buttons[key] = button

        self.page = self.tk.Frame(self.content, bg=COLORS["cream"])
        self.page.pack(fill="both", expand=True)

    def _clear_page(self) -> None:
        for child in self.page.winfo_children():
            child.destroy()

    def _activate_nav(self, selected: str) -> None:
        for key, button in self.nav_buttons.items():
            active = key == selected
            button.configure(
                bg=COLORS["pine_light"] if active else COLORS["pine"],
                fg="white" if active else "#D8E4E1",
            )

    def show_view(self, view: str) -> None:
        builders = {
            "overview": self._overview,
            "store": self._store_view,
            "file": self._file_view,
            "connection": self._connection_view,
        }
        if view not in builders:
            view = "overview"
        self._clear_page()
        self._activate_nav(view)
        builders[view]()

    def _page_header(self, eyebrow: str, title: str, subtitle: str) -> Any:
        header = self.tk.Frame(self.page, bg=COLORS["cream"])
        header.pack(fill="x", padx=44, pady=(34, 22))
        self.tk.Label(
            header,
            text=eyebrow.upper(),
            bg=COLORS["cream"],
            fg=COLORS["clay"],
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        self.tk.Label(
            header,
            text=title,
            bg=COLORS["cream"],
            fg=COLORS["ink"],
            font=("Segoe UI Semibold", 27),
        ).pack(anchor="w", pady=(5, 3))
        self.tk.Label(
            header,
            text=subtitle,
            bg=COLORS["cream"],
            fg=COLORS["ink_soft"],
            font=("Segoe UI", 10),
        ).pack(anchor="w")
        return header

    def _card(self, parent: Any, *, bg: str | None = None) -> Any:
        color = bg or COLORS["paper"]
        return self.tk.Frame(
            parent,
            bg=color,
            highlightbackground=COLORS["line"],
            highlightthickness=1,
            padx=24,
            pady=22,
        )

    def _pill(self, parent: Any, text: str, *, accent: bool = False) -> Any:
        return self.tk.Label(
            parent,
            text=f"  {text}  ",
            bg=COLORS["sage_dark"] if accent else COLORS["sage"],
            fg="white" if accent else COLORS["sage_dark"],
            font=("Segoe UI Semibold", 8),
            padx=4,
            pady=5,
        )

    def _mosaic(self, parent: Any, size: int, background: str) -> Any:
        """Draw the small geometric signature used throughout the product."""
        canvas = self.tk.Canvas(
            parent,
            width=size,
            height=size,
            bg=background,
            highlightthickness=0,
        )
        gap = max(2, size // 18)
        unit = (size - gap * 4) // 3
        palette = [
            COLORS["clay"],
            COLORS["gold"],
            "#E8E0D2",
            "#6A9287",
            COLORS["clay"],
            COLORS["gold"],
            "#E8E0D2",
            "#6A9287",
            COLORS["clay"],
        ]
        for row in range(3):
            for column in range(3):
                index = row * 3 + column
                x1 = gap + column * (unit + gap)
                y1 = gap + row * (unit + gap)
                x2 = x1 + unit
                y2 = y1 + unit
                if index in {1, 5}:
                    canvas.create_polygon(
                        x1,
                        y1,
                        x2,
                        y1,
                        x2,
                        y2,
                        fill=palette[index],
                        outline="",
                    )
                else:
                    canvas.create_rectangle(
                        x1,
                        y1,
                        x2,
                        y2,
                        fill=palette[index],
                        outline="",
                    )
        return canvas

    def _overview(self) -> None:
        self._page_header(
            "Overview",
            "Secret Broker",
            "Choose an operation or verify the active connection.",
        )
        body = self.tk.Frame(self.page, bg=COLORS["cream"])
        body.pack(fill="both", expand=True, padx=44, pady=(0, 26))
        operations = self._card(body)
        operations.pack(side="left", fill="both", expand=True, padx=(0, 12))
        self.tk.Label(
            operations,
            text="OPERATIONS",
            bg=COLORS["paper"],
            fg=COLORS["clay"],
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        self.tk.Label(
            operations,
            text="Transfer",
            bg=COLORS["paper"],
            fg=COLORS["ink"],
            font=("Segoe UI Semibold", 20),
        ).pack(anchor="w", pady=(12, 6))
        self.tk.Label(
            operations,
            text="Values stay local until you send them.",
            bg=COLORS["paper"],
            fg=COLORS["ink_soft"],
            font=("Segoe UI", 10),
        ).pack(anchor="w")
        actions = self.tk.Frame(operations, bg=COLORS["paper"])
        actions.pack(anchor="w", pady=(24, 0))
        self.ttk.Button(
            actions,
            text="Store a secret",
            style="Primary.TButton",
            command=lambda: self.show_view("store"),
        ).pack(side="left")
        self.ttk.Button(
            actions,
            text="Send a file",
            style="Secondary.TButton",
            command=lambda: self.show_view("file"),
        ).pack(side="left", padx=10)

        status = self._card(body)
        status.pack(side="left", fill="y", padx=(12, 0))
        self.tk.Label(
            status,
            text="CONNECTION",
            bg=COLORS["paper"],
            fg=COLORS["clay"],
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        rows = [
            ("Profile", self.profile_var.get()),
            ("Transport", "OpenSSH"),
            ("Host key", "Strict checking"),
            ("Mode", "Offline demo" if self.demo else "Ready"),
        ]
        for label, value in rows:
            row = self.tk.Frame(status, bg=COLORS["paper"])
            row.pack(fill="x", pady=(15, 0))
            self.tk.Label(
                row,
                text=label,
                width=11,
                anchor="w",
                bg=COLORS["paper"],
                fg=COLORS["muted"],
                font=("Segoe UI", 9),
            ).pack(side="left")
            self.tk.Label(
                row,
                text=value,
                bg=COLORS["paper"],
                fg=COLORS["ink"],
                font=("Segoe UI Semibold", 9),
            ).pack(side="left")
        self.ttk.Button(
            status,
            text="Connection details",
            style="Secondary.TButton",
            command=lambda: self.show_view("connection"),
        ).pack(anchor="w", pady=(24, 0))

    def _store_view(self) -> None:
        self._page_header(
            "Secret record",
            "Store a secret",
            "Choose a manifest. Review the reference. Send.",
        )
        area = self.tk.Frame(self.page, bg=COLORS["cream"])
        area.pack(fill="both", expand=True, padx=44, pady=(0, 25))
        manifest_card = self._card(area)
        manifest_card.pack(side="left", fill="y", padx=(0, 12))
        self.tk.Label(
            manifest_card,
            text="01  REQUEST",
            bg=COLORS["paper"],
            fg=COLORS["clay"],
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        title = self.manifest.get("title", "Value-free manifest") if self.manifest else "No manifest loaded"
        reference = self.manifest.get("reference", "Choose a public manifest file") if self.manifest else "Choose a public manifest file"
        self.tk.Label(
            manifest_card,
            text=title,
            wraplength=250,
            justify="left",
            bg=COLORS["paper"],
            fg=COLORS["ink"],
            font=("Segoe UI Semibold", 17),
        ).pack(anchor="w", pady=(16, 6))
        self.tk.Label(
            manifest_card,
            text=reference,
            wraplength=250,
            justify="left",
            bg=COLORS["paper"],
            fg=COLORS["sage_dark"],
            font=("Consolas", 9),
        ).pack(anchor="w")
        self.tk.Label(
            manifest_card,
            text=(
                f"{len(self.manifest.get('fields', []))} fields · no embedded values"
                if self.manifest
                else "Value-free definition"
            ),
            wraplength=250,
            justify="left",
            bg=COLORS["paper"],
            fg=COLORS["ink_soft"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(18, 18))
        if not self.demo:
            self.ttk.Button(
                manifest_card,
                text="Choose manifest",
                style="Secondary.TButton",
                command=self._choose_manifest,
            ).pack(anchor="w")
        self._pill(manifest_card, "VALUE-FREE").pack(anchor="w", pady=(24, 0))

        form = self._card(area)
        form.pack(side="left", fill="both", expand=True, padx=(12, 0))
        top = self.tk.Frame(form, bg=COLORS["paper"])
        top.pack(fill="x")
        self.tk.Label(
            top,
            text="02  SECURE FORM",
            bg=COLORS["paper"],
            fg=COLORS["clay"],
            font=("Segoe UI Semibold", 9),
        ).pack(side="left")
        self._pill(top, "LOCAL INPUT").pack(side="right")
        fields_frame = self.tk.Frame(form, bg=COLORS["paper"])
        fields_frame.pack(fill="both", expand=True, pady=(15, 3))
        self._render_fields(fields_frame)
        check = self.ttk.Checkbutton(
            form,
            text="Replace the existing record with this reference",
            variable=self.overwrite_var,
            style="Broker.TCheckbutton",
        )
        check.pack(anchor="w", pady=(6, 12))
        status = self.tk.Label(
            form,
            textvariable=self.status_var,
            bg=COLORS["sage"],
            fg=COLORS["sage_dark"],
            anchor="w",
            padx=12,
            pady=9,
            font=("Segoe UI Semibold", 9),
        )
        status.pack(fill="x", pady=(2, 13))
        actions = self.tk.Frame(form, bg=COLORS["paper"])
        actions.pack(fill="x")
        self.ttk.Button(
            actions,
            text="Test connection",
            style="Secondary.TButton",
            command=self._probe,
        ).pack(side="left")
        self.ttk.Button(
            actions,
            text="Store securely  →",
            style="Primary.TButton",
            command=self._store,
        ).pack(side="right")

    def _render_fields(self, parent: Any) -> None:
        self.field_vars = {}
        if not self.manifest:
            self.tk.Label(
                parent,
                text="Choose a value-free manifest to build the secure form.",
                bg=COLORS["paper"],
                fg=COLORS["muted"],
            ).pack(anchor="w", pady=20)
            return
        for field in self.manifest["fields"]:
            block = self.tk.Frame(parent, bg=COLORS["paper"])
            block.pack(fill="x", pady=5)
            self.tk.Label(
                block,
                text=f"{field.get('label', field['id'])}{'  *' if field.get('required', True) else ''}",
                bg=COLORS["paper"],
                fg=COLORS["ink"],
                font=("Segoe UI Semibold", 9),
            ).pack(anchor="w", pady=(0, 4))
            value = ""
            if self.demo:
                if field["kind"] == "secret":
                    value = "offline demonstration"
                else:
                    value = {
                        "account": "Example Operations",
                        "environment": "Production",
                    }.get(field["id"], "")
            var = self.tk.StringVar(value=value)
            self.field_vars[field["id"]] = var
            if field["kind"] == "choice":
                widget: Any = self.ttk.Combobox(
                    block,
                    textvariable=var,
                    values=field.get("options", []),
                    state="readonly",
                    style="Broker.TCombobox",
                )
            else:
                widget = self.ttk.Entry(
                    block,
                    textvariable=var,
                    show="•" if field["kind"] == "secret" else "",
                    style="Broker.TEntry",
                )
            widget.pack(fill="x")

    def _file_view(self) -> None:
        self._page_header(
            "Managed file",
            "Send a small key file",
            "Alias in. Host policy decides the rest.",
        )
        area = self.tk.Frame(self.page, bg=COLORS["cream"])
        area.pack(fill="both", expand=True, padx=44, pady=(0, 28))
        form = self._card(area)
        form.pack(side="left", fill="both", expand=True, padx=(0, 12))
        self.tk.Label(
            form,
            text="POLICY TARGET",
            bg=COLORS["paper"],
            fg=COLORS["clay"],
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        self._field_label(form, "Target alias")
        self.ttk.Entry(form, textvariable=self.target_var, style="Broker.TEntry").pack(fill="x")
        self.tk.Label(
            form,
            text="An approved alias — never a server path",
            bg=COLORS["paper"],
            fg=COLORS["muted"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(4, 10))
        self._field_label(form, "Local file")
        file_row = self.tk.Frame(form, bg=COLORS["paper"])
        file_row.pack(fill="x")
        self.file_label = self.tk.Label(
            file_row,
            text=display_filename(self.file_path.get()),
            bg="#F7F8F5",
            fg=COLORS["ink"],
            anchor="w",
            padx=12,
            pady=11,
            highlightbackground=COLORS["line"],
            highlightthickness=1,
        )
        self.file_label.pack(side="left", fill="x", expand=True)
        if not self.demo:
            self.ttk.Button(
                file_row,
                text="Browse",
                style="Secondary.TButton",
                command=self._choose_file,
            ).pack(side="left", padx=(8, 0))
        self.ttk.Checkbutton(
            form,
            text="Replace the existing target file",
            variable=self.overwrite_var,
            style="Broker.TCheckbutton",
        ).pack(anchor="w", pady=(18, 12))
        self.tk.Label(
            form,
            textvariable=self.status_var,
            bg=COLORS["sage"],
            fg=COLORS["sage_dark"],
            anchor="w",
            padx=12,
            pady=9,
            font=("Segoe UI Semibold", 9),
        ).pack(fill="x", pady=(0, 14))
        self.ttk.Button(
            form,
            text="Send through secure broker  →",
            style="Primary.TButton",
            command=self._put_file,
        ).pack(anchor="e")

        policy = self._card(area, bg=COLORS["pine"])
        policy.pack(side="left", fill="y", padx=(12, 0))
        policy_mosaic = self._mosaic(policy, 92, COLORS["pine"])
        policy_mosaic.pack(anchor="w", pady=(0, 12))
        self.tk.Label(
            policy,
            text="HOST POLICY",
            bg=COLORS["pine"],
            fg=COLORS["gold"],
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        for number, title, detail in [
            ("01", "Destination", "Fixed path"),
            ("02", "Size", "Up to 512 KiB"),
            ("03", "Format", "Binary · UTF-8 · JSON"),
            ("04", "Rotation", "Dual consent"),
            ("05", "Write", "Locked · atomic · private"),
        ]:
            row = self.tk.Frame(policy, bg=COLORS["pine"])
            row.pack(fill="x", pady=10)
            self.tk.Label(
                row,
                text=number,
                bg=COLORS["pine"],
                fg=COLORS["clay"],
                font=("Segoe UI Semibold", 9),
            ).pack(anchor="w")
            self.tk.Label(
                row,
                text=title,
                bg=COLORS["pine"],
                fg="white",
                font=("Segoe UI Semibold", 10),
            ).pack(anchor="w")
            self.tk.Label(
                row,
                text=detail,
                wraplength=250,
                justify="left",
                bg=COLORS["pine"],
                fg="#BBD0CD",
                font=("Segoe UI", 8),
            ).pack(anchor="w")

    def _connection_view(self) -> None:
        self._page_header(
            "Trust before transport",
            "Connection",
            "One profile. Four fixed boundaries.",
        )
        area = self.tk.Frame(self.page, bg=COLORS["cream"])
        area.pack(fill="both", expand=True, padx=44, pady=(0, 28))
        profile = self._card(area)
        profile.pack(fill="x")
        top = self.tk.Frame(profile, bg=COLORS["paper"])
        top.pack(fill="x")
        self.tk.Label(
            top,
            text="ACTIVE PROFILE",
            bg=COLORS["paper"],
            fg=COLORS["clay"],
            font=("Segoe UI Semibold", 9),
        ).pack(side="left")
        self._pill(top, "OFFLINE DEMO" if self.demo else "STRICT HOST KEY", accent=self.demo).pack(
            side="right"
        )
        self.tk.Label(
            profile,
            text=self.profile_var.get(),
            bg=COLORS["paper"],
            fg=COLORS["ink"],
            font=("Segoe UI Semibold", 20),
        ).pack(anchor="w", pady=(15, 3))
        self.tk.Label(
            profile,
            text=(
                "broker.example.net · dedicated transfer identity · protocol v1"
                if self.demo
                else "Private configuration · dedicated identity · strict known_hosts"
            ),
            bg=COLORS["paper"],
            fg=COLORS["ink_soft"],
            font=("Segoe UI", 9),
        ).pack(anchor="w")
        self.ttk.Button(
            profile,
            text="Test secure connection",
            style="Primary.TButton",
            command=self._probe,
        ).pack(anchor="e", pady=(0, 4))

        grid = self.tk.Frame(area, bg=COLORS["cream"])
        grid.pack(fill="both", expand=True, pady=(18, 0))
        items = [
            ("1", "Host identity", "StrictHostKeyChecking=yes", "Pinned before credentials move"),
            ("2", "Client identity", "Ed25519 transfer key", "Not a normal admin identity"),
            ("3", "Server boundary", "OpenSSH forced command", "No shell, SFTP, or forwarding"),
            ("4", "Audit boundary", "Metadata-only JSONL", "No values, paths, or SSH output"),
        ]
        for index, (number, title, value, detail) in enumerate(items):
            card = self._card(grid)
            card.grid(row=index // 2, column=index % 2, sticky="nsew", padx=8, pady=8)
            grid.grid_columnconfigure(index % 2, weight=1)
            grid.grid_rowconfigure(index // 2, weight=1)
            self.tk.Label(
                card,
                text=f"0{number}",
                bg=COLORS["paper"],
                fg=COLORS["clay"],
                font=("Segoe UI Semibold", 9),
            ).pack(anchor="w")
            self.tk.Label(
                card,
                text=title,
                bg=COLORS["paper"],
                fg=COLORS["ink"],
                font=("Segoe UI Semibold", 13),
            ).pack(anchor="w", pady=(8, 3))
            self.tk.Label(
                card,
                text=value,
                bg=COLORS["paper"],
                fg=COLORS["sage_dark"],
                font=("Consolas", 9),
            ).pack(anchor="w")
            self.tk.Label(
                card,
                text=detail,
                bg=COLORS["paper"],
                fg=COLORS["muted"],
                font=("Segoe UI", 8),
            ).pack(anchor="w", pady=(4, 0))

    def _field_label(self, parent: Any, text: str) -> None:
        self.tk.Label(
            parent,
            text=text,
            bg=COLORS["paper"],
            fg=COLORS["ink"],
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w", pady=(18, 5))

    def _choose_manifest(self) -> None:
        from tkinter import filedialog

        selected = filedialog.askopenfilename(
            title="Choose a value-free manifest",
            filetypes=[("JSON manifest", "*.json"), ("All files", "*.*")],
        )
        if selected:
            self._load_manifest(Path(selected))
            self.show_view("store")

    def _load_manifest(self, path: Path) -> None:
        try:
            self.manifest = validate_manifest(path)
            self.manifest_path = path
            self._set_status(f"Manifest ready · {self.manifest['reference']}", "success")
        except ClientError as exc:
            self._set_status(f"Manifest rejected · {exc}", "error")

    def _choose_file(self) -> None:
        from tkinter import filedialog

        selected = filedialog.askopenfilename(title="Choose a small file")
        if selected:
            self.file_path.set(selected)
            self.file_label.configure(text=display_filename(selected))

    def _set_status(self, message: str, kind: str = "info") -> None:
        self.status_kind = kind
        self.status_var.set(message)

    def _run(self, task: Callable[[], dict[str, Any]], success: Callable[[dict[str, Any]], str]) -> None:
        if self.busy:
            self._set_status("A request is already in progress", "error")
            return
        self.busy = True
        self._set_status("Working through the restricted SSH path…")

        def finish_ok(response: dict[str, Any]) -> None:
            self.busy = False
            self._set_status(success(response), "success")

        def finish_error(exc: Exception) -> None:
            self.busy = False
            if isinstance(exc, ClientError):
                self._set_status(f"Request stopped · {exc}", "error")
            else:
                self._set_status("Request stopped · unexpected client error", "error")

        if self.demo:
            try:
                response = task()
            except Exception as exc:  # noqa: BLE001 - converted to sanitized GUI status
                self.root.after(180, lambda error=exc: finish_error(error))
            else:
                self.root.after(180, lambda: finish_ok(response))
            return

        def worker() -> None:
            try:
                response = task()
            except Exception as exc:  # noqa: BLE001 - converted to sanitized GUI status
                self.root.after(0, lambda error=exc: finish_error(error))
            else:
                self.root.after(0, lambda: finish_ok(response))

        threading.Thread(target=worker, daemon=True).start()

    def _probe(self) -> None:
        self._run(
            self.controller.probe,
            lambda response: (
                "Demo verified · no connection was attempted"
                if self.demo
                else f"Connection ready · protocol {response.get('protocol_version', 1)}"
            ),
        )

    def _store(self) -> None:
        if self.manifest is None:
            self._set_status("Choose a value-free manifest first", "error")
            return
        values = {field_id: variable.get() for field_id, variable in self.field_vars.items()}
        allow_overwrite = self.overwrite_var.get()

        def task() -> dict[str, Any]:
            return self.controller.store(self.manifest or {}, values, allow_overwrite)

        def success(response: dict[str, Any]) -> str:
            if not self.demo:
                for variable in self.field_vars.values():
                    variable.set("")
            values.clear()
            return (
                "Demo complete · values were validated but not sent"
                if self.demo
                else f"Stored securely · {response.get('field_count', 0)} field(s)"
            )

        self._run(task, success)

    def _put_file(self) -> None:
        target = self.target_var.get()
        selected = Path(self.file_path.get())
        allow_overwrite = self.overwrite_var.get()
        self._run(
            lambda: self.controller.put_file(target, selected, allow_overwrite),
            lambda response: (
                "Demo complete · file was not read or sent"
                if self.demo
                else f"Delivered securely · {response.get('target', target)}"
            ),
        )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--version", action="version", version=__version__)
    root.add_argument("--config", type=Path, default=default_config_path())
    root.add_argument("--host-profile", default="default")
    root.add_argument("--manifest", type=Path)
    root.add_argument("--demo", action="store_true", help="run offline with public dummy data")
    root.add_argument(
        "--view",
        choices=["overview", "store", "file", "connection"],
        default="overview",
        help="initial screen",
    )
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        import tkinter as tk
    except ImportError:
        print("Error: Tk is required for the graphical client.")
        return 1
    demo = args.demo or (args.manifest is None and not args.config.expanduser().exists())
    if not demo:
        try:
            document = read_json(args.config.expanduser(), "broker config", private=True)
            profiles = document.get("hosts")
            if not isinstance(profiles, dict) or args.host_profile not in profiles:
                raise ClientError("unknown_host", "the selected host profile is not configured")
        except ClientError as exc:
            print(f"Error [{exc.code}]: {exc}")
            return 1
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"Error: unable to open the graphical display: {exc}")
        return 1
    BrokerApp(
        root,
        config_path=args.config.expanduser(),
        profile=args.host_profile,
        manifest_path=args.manifest,
        demo=demo,
        initial_view=args.view,
    )
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
