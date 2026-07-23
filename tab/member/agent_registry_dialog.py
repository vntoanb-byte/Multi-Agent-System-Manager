"""
tab/member/agent_registry_dialog.py
============================================================
AgentRegistryDialog — cửa sổ cấu hình THỦ CÔNG: mỗi vai trò (Giám đốc AI /
Quản lý / Nhân viên / Researcher / Coder) do LLM nào (provider + model +
temperature) điều khiển khi Triển khai Đội ngũ thật.

Đây là màn hình DUY NHẤT người dùng cần vào để đổi "ai dùng GPT, ai dùng
Gemini, ai dùng Claude" — không cần sửa code, không cần biết
member_bridge.py hoạt động ra sao.

Cách gắn vào member_view.py (file chứa toolbar chính của tab Member):

    from tab.member.agent_registry_dialog import AgentRegistryDialog
    ...
    tk.Button(toolbar, text="🧠 Cấu hình AI điều khiển",
              command=lambda: AgentRegistryDialog(self)).pack(side="left")
"""
import tkinter as tk
from tkinter import ttk, messagebox

from tab.member import theme
from tab.member.agent_registry import (
    agent_registry, PROVIDERS, PROVIDER_LABELS, SUGGESTED_MODELS,
)


class AgentRegistryDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("🧠 Cấu hình AI điều khiển từng vai trò")
        self.configure(bg=theme.PANEL_BG)
        self.geometry("620x460")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._rows = {}
        self._build()
        self.update_idletasks()
        self._center_on_parent(parent)

    def _center_on_parent(self, parent):
        try:
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            pw, ph = parent.winfo_width(), parent.winfo_height()
            w, h = 620, 460
            self.geometry(f"{w}x{h}+{px + (pw - w)//2}+{py + (ph - h)//2}")
        except Exception:
            pass

    def _build(self):
        tk.Label(self, text="🧠 AI nào điều khiển vai trò nào?",
                 bg=theme.PANEL_BG, fg=theme.TEXT_PRI,
                 font=("Helvetica", 12, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(self,
                 text="Áp dụng cho MỌI bong bóng cùng vai trò khi bấm "
                      "'🚀 Triển khai Đội ngũ'. Ví dụ: Giám đốc AI (director) "
                      "dùng GPT-4o để ra quyết định chiến lược, Researcher "
                      "dùng Gemini Flash cho rẻ & nhanh.",
                 bg=theme.PANEL_BG, fg=theme.TEXT_SEC, font=("Helvetica", 9),
                 wraplength=580, justify="left").pack(anchor="w", padx=16, pady=(0, 12))

        # Header cột
        hdr = tk.Frame(self, bg=theme.PANEL_BG)
        hdr.pack(fill="x", padx=16)
        for text, w in [("Vai trò", 16), ("Provider", 18), ("Model", 26), ("Temp.", 8)]:
            tk.Label(hdr, text=text, bg=theme.PANEL_BG, fg=theme.TEXT_SEC,
                     font=("Helvetica", 8, "bold"), width=w, anchor="w").pack(side="left")

        body = tk.Frame(self, bg=theme.PANEL_BG)
        body.pack(fill="both", expand=True, padx=16, pady=(2, 0))

        for role in theme.ROLE_ORDER:
            self._build_role_row(body, role)

        btn_frame = tk.Frame(self, bg=theme.PANEL_BG)
        btn_frame.pack(fill="x", padx=16, pady=14)
        tk.Button(btn_frame, text="Đóng", command=self.destroy,
                  bg=theme.BG_BTN, fg=theme.TEXT_PRI, relief="flat",
                  padx=12, pady=6).pack(side="right", padx=(6, 0))
        tk.Button(btn_frame, text="✓ Lưu tất cả", command=self._save_all,
                  bg=theme.ACCENT_BLUE, fg=theme.TEXT_PRI, relief="flat",
                  padx=12, pady=6).pack(side="right")

    def _build_role_row(self, parent, role):
        cfg = agent_registry.get(role)
        row = tk.Frame(parent, bg=theme.PANEL_BG, pady=6)
        row.pack(fill="x")

        tk.Label(row, text=f"{theme.ROLE_ICONS.get(role, '')} {theme.ROLE_LABELS.get(role, role)}",
                 bg=theme.PANEL_BG, fg=theme.TEXT_PRI, width=16,
                 font=("Helvetica", 9, "bold"), anchor="w").pack(side="left")

        provider_var = tk.StringVar()
        provider_combo = ttk.Combobox(
            row, textvariable=provider_var,
            values=[PROVIDER_LABELS[p] for p in PROVIDERS],
            state="readonly", width=16)
        provider_combo.set(PROVIDER_LABELS.get(cfg.get("provider", "openai"), "OpenAI (GPT)"))
        provider_combo.pack(side="left", padx=6)

        model_var = tk.StringVar(value=cfg.get("model", ""))
        model_combo = ttk.Combobox(row, textvariable=model_var, width=24, state="normal")
        model_combo.pack(side="left", padx=6)

        def refresh_models(*_):
            provider_key = self._label_to_key(provider_combo.get())
            model_combo.configure(values=SUGGESTED_MODELS.get(provider_key, []))

        provider_combo.bind("<<ComboboxSelected>>", refresh_models)
        refresh_models()

        temp_var = tk.DoubleVar(value=cfg.get("temperature", 0.7))
        temp_lbl = tk.Label(row, text=f"{cfg.get('temperature', 0.7):.2f}",
                             bg=theme.PANEL_BG, fg=theme.TEXT_PRI, width=4)
        tk.Scale(row, from_=0.0, to=1.0, resolution=0.05, orient="horizontal",
                 variable=temp_var, bg=theme.PANEL_BG, fg=theme.TEXT_PRI,
                 troughcolor="#1b1c26", highlightthickness=0, showvalue=False,
                 length=90,
                 command=lambda v: temp_lbl.config(text=f"{float(v):.2f}")
                 ).pack(side="left", padx=(6, 2))
        temp_lbl.pack(side="left")

        self._rows[role] = (provider_combo, model_var, temp_var)

    @staticmethod
    def _label_to_key(label):
        for k, v in PROVIDER_LABELS.items():
            if v == label:
                return k
        return "openai"

    def _save_all(self):
        for role, (provider_combo, model_var, temp_var) in self._rows.items():
            provider_key = self._label_to_key(provider_combo.get())
            model = model_var.get().strip()
            if not model:
                messagebox.showwarning(
                    "Thiếu model",
                    f"Vui lòng nhập model cho vai trò "
                    f"'{theme.ROLE_LABELS.get(role, role)}'.",
                    parent=self)
                return
            agent_registry.set(role, provider_key, model, round(float(temp_var.get()), 2))

        messagebox.showinfo("Đã lưu",
                             "Cấu hình AI điều khiển đã được lưu.\n"
                             "Lần 'Triển khai Đội ngũ' tiếp theo sẽ dùng cấu hình mới.",
                             parent=self)
        self.destroy()