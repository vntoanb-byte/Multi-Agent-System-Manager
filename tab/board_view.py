import tkinter as tk
from tab.config import BG_DARK, TEXT_PRI

class BoardView(tk.Frame):
    def __init__(self, parent, controller=None):  # FIX: thêm controller=None
        super().__init__(parent, bg=BG_DARK)
        label = tk.Label(self, text="⊞ Màn hình Kanban Board", fg=TEXT_PRI, bg=BG_DARK, font=("Helvetica", 16))
        label.pack(expand=True)
