"""Lokalne, maskowane okno do podania sekretow Meta bez zapisu na dysku."""

from __future__ import annotations

import argparse
import os
import sys
import tkinter as tk
from tkinter import messagebox

import bootstrap_credentials


DEFAULT_APP_ID = "909180432243138"


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bezpieczne lokalne okno podłączenia aplikacji Meta."
    )
    parser.add_argument("--app-id", default=DEFAULT_APP_ID)
    parser.add_argument("--label", default="Daniel Klimczak AI")
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    values: dict[str, str] = {}

    root = tk.Tk()
    root.title(f"{args.label} - bezpieczne podlaczenie Meta")
    root.geometry("680x300")
    root.resizable(False, False)

    frame = tk.Frame(root, padx=24, pady=20)
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="Sekrety zostana uzyte tylko w pamieci tego komputera.",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor="w", pady=(0, 16))

    tk.Label(frame, text="Meta App Secret", font=("Segoe UI", 10)).pack(anchor="w")
    secret_entry = tk.Entry(frame, show="*", font=("Segoe UI", 11))
    secret_entry.pack(fill="x", pady=(4, 14), ipady=5)

    tk.Label(
        frame,
        text="Access Token z Graph API Explorer (USER lub PAGE)",
        font=("Segoe UI", 10),
    ).pack(anchor="w")
    token_entry = tk.Entry(frame, show="*", font=("Segoe UI", 11))
    token_entry.pack(fill="x", pady=(4, 18), ipady=5)

    def submit() -> None:
        secret = secret_entry.get().strip()
        token = token_entry.get().strip()
        if not secret or not token:
            messagebox.showerror("Brak danych", "Wklej App Secret i Access Token.")
            return
        values["secret"] = secret
        values["token"] = token
        secret_entry.delete(0, tk.END)
        token_entry.delete(0, tk.END)
        root.destroy()

    buttons = tk.Frame(frame)
    buttons.pack(fill="x")
    tk.Button(buttons, text="Anuluj", command=root.destroy, width=14).pack(side="right")
    tk.Button(buttons, text="Polacz bezpiecznie", command=submit, width=20).pack(
        side="right", padx=(0, 10)
    )

    secret_entry.focus_set()
    root.mainloop()

    if not values:
        print("Anulowano. Nie zapisano zadnych sekretow.")
        return 1

    os.environ["META_APP_SECRET"] = values.pop("secret")
    os.environ["META_ACCESS_TOKEN"] = values.pop("token")
    sys.argv = [
        "bootstrap_credentials.py",
        "--app-id",
        args.app_id,
        "--token-kind",
        "auto",
    ]
    try:
        return bootstrap_credentials.main()
    finally:
        os.environ.pop("META_APP_SECRET", None)
        os.environ.pop("META_ACCESS_TOKEN", None)


if __name__ == "__main__":
    raise SystemExit(main())
