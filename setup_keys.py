"""A small window to save the Marwadi XTS market-data keys into Windows Credential Manager. Nothing is sent anywhere."""
import tkinter as tk
from tkinter import messagebox, ttk

import secrets_store

FIELDS = [
    ("app_key", "Market Data app key", True),
    ("secret_key", "Market Data secret key", True),
    ("base_url", "API address Marwadi gives you (starts with https://)", False),
]


def build() -> tk.Tk:
    root = tk.Tk()
    root.title("Market Desk: Marwadi market-data keys")
    root.resizable(False, False)
    box = ttk.Frame(root, padding=16)
    box.grid()
    entries = {}
    row = 0
    for name, label, hidden in FIELDS:
        saved = secrets_store.load(name) is not None
        ttk.Label(box, text=label + ("  (saved)" if saved else "")).grid(row=row, column=0, sticky="w")
        entry = ttk.Entry(box, width=58, show="*" if hidden else "")
        entry.grid(row=row + 1, column=0, sticky="we", pady=(2, 10))
        entries[name] = entry
        row += 2

    status = ttk.Label(box, text="Leave a box empty to keep what is already saved.")
    status.grid(row=row, column=0, sticky="w", pady=(0, 8))

    def save():
        values = {name: entry.get().strip() for name, entry in entries.items()}
        if values["base_url"] and not values["base_url"].lower().startswith("https://"):
            messagebox.showerror("API address", "Not saved: the address must start with https://")
            return
        for name, value in values.items():
            if value:
                secrets_store.save(name, value)
                entries[name].delete(0, "end")
        missing = [label for name, label, _hidden in FIELDS if secrets_store.load(name) is None]
        status.config(text="Saved. Still missing: " + ", ".join(missing) if missing else "Saved. All set.")

    def forget():
        if messagebox.askyesno("Delete", "Delete the saved Marwadi keys from this PC?"):
            for name, *_ in FIELDS:
                secrets_store.delete(name)
            status.config(text="Deleted.")

    buttons = ttk.Frame(box)
    buttons.grid(row=row + 1, column=0, sticky="we")
    ttk.Button(buttons, text="Save", command=save).pack(side="left")
    ttk.Button(buttons, text="Delete all", command=forget).pack(side="right")
    return root


if __name__ == "__main__":
    build().mainloop()
