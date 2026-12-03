import csv
import os
import sqlite3
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

APP_DIR = os.path.join(os.path.expanduser("~"), "ToyotaCallLog")
os.makedirs(APP_DIR, exist_ok=True)
db = sqlite3.connect(os.path.join(APP_DIR, "calls.db"))
db.execute(
    """CREATE TABLE IF NOT EXISTS calls(
    id INTEGER PRIMARY KEY AUTOINCREMENT, call_date TEXT, customer TEXT, phone TEXT,
    vehicle TEXT, last_service TEXT, outcome TEXT, next_followup TEXT, remarks TEXT)"""
)
db.commit()

OUTCOMES = [
    "Answered - Will visit workshop",
    "Answered - Interested, call back later",
    "Answered - Not interested",
    "Answered - Sold / changed vehicle",
    "Not answered",
    "Phone off / unreachable",
    "Wrong number",
]
FIELDS = [
    ("Call date (YYYY-MM-DD)", "call_date"),
    ("Customer name", "customer"),
    ("Phone", "phone"),
    ("Vehicle / Reg no", "vehicle"),
    ("Last service date", "last_service"),
    ("Next follow-up (YYYY-MM-DD)", "next_followup"),
]
FILTERS = ["All calls", "Today's calls", "Follow-ups due"]
today = lambda: date.today().isoformat()

root = tk.Tk()
root.title("Toyota Mardan Motors - Dormant Customer Call Log")
root.geometry("1180x640")

entries, selected = {}, {"id": None}

form = ttk.LabelFrame(root, text=" Call entry ", padding=10)
form.pack(side="left", fill="y", padx=8, pady=8)
for i, (label, key) in enumerate(FIELDS):
    ttk.Label(form, text=label).grid(row=i * 2, column=0, sticky="w")
    e = ttk.Entry(form, width=34)
    e.grid(row=i * 2 + 1, column=0, pady=(0, 6))
    entries[key] = e
n = len(FIELDS) * 2
ttk.Label(form, text="Outcome").grid(row=n, column=0, sticky="w")
outcome = ttk.Combobox(form, values=OUTCOMES, width=31, state="readonly")
outcome.grid(row=n + 1, column=0, pady=(0, 6))
ttk.Label(form, text="Remarks").grid(row=n + 2, column=0, sticky="w")
remarks = tk.Text(form, width=33, height=4)
remarks.grid(row=n + 3, column=0, pady=(0, 8))

right = ttk.Frame(root)
right.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=8)
bar = ttk.Frame(right)
bar.pack(fill="x")
ttk.Label(bar, text="Search:").pack(side="left")
search = ttk.Entry(bar, width=28)
search.pack(side="left", padx=4)
flt = ttk.Combobox(bar, values=FILTERS, width=16, state="readonly")
flt.set(FILTERS[0])
flt.pack(side="left", padx=4)
status = ttk.Label(bar, text="")
status.pack(side="right")

cols = ("call_date", "customer", "phone", "vehicle", "outcome", "next_followup", "remarks")
heads = ("Date", "Customer", "Phone", "Vehicle", "Outcome", "Follow-up", "Remarks")
widths = (85, 140, 100, 100, 190, 85, 220)
tree = ttk.Treeview(right, columns=cols, show="headings", selectmode="browse")
for c, h, w in zip(cols, heads, widths):
    tree.heading(c, text=h)
    tree.column(c, width=w, anchor="w")
sb = ttk.Scrollbar(right, orient="vertical", command=tree.yview)
tree.configure(yscrollcommand=sb.set)
sb.pack(side="right", fill="y")
tree.pack(fill="both", expand=True, pady=6)


def refresh(*_):
    q, args = "SELECT id," + ",".join(cols) + " FROM calls WHERE 1=1", []
    s = search.get().strip()
    if s:
        q += " AND (customer LIKE ? OR phone LIKE ? OR vehicle LIKE ?)"
        args += [f"%{s}%"] * 3
    if flt.get() == FILTERS[1]:
        q += " AND call_date=?"
        args.append(today())
    elif flt.get() == FILTERS[2]:
        q += " AND next_followup<>'' AND next_followup<=?"
        args.append(today())
    q += " ORDER BY call_date DESC, id DESC"
    tree.delete(*tree.get_children())
    for r in db.execute(q, args):
        tree.insert("", "end", iid=str(r[0]), values=r[1:])
    t = db.execute("SELECT COUNT(*) FROM calls WHERE call_date=?", (today(),)).fetchone()[0]
    d = db.execute(
        "SELECT COUNT(*) FROM calls WHERE next_followup<>'' AND next_followup<=?", (today(),)
    ).fetchone()[0]
    status.config(text=f"Today: {t} calls   |   Follow-ups due: {d}")


def clear():
    selected["id"] = None
    for k, e in entries.items():
        e.delete(0, "end")
    entries["call_date"].insert(0, today())
    outcome.set("")
    remarks.delete("1.0", "end")
    tree.selection_remove(tree.selection())
    entries["customer"].focus()


def read_form():
    d = {k: e.get().strip() for k, e in entries.items()}
    d["outcome"], d["remarks"] = outcome.get(), remarks.get("1.0", "end").strip()
    if not d["customer"] or not d["phone"] or not d["outcome"]:
        messagebox.showwarning("Missing", "Customer name, phone and outcome are required.")
        return None
    for k in ("call_date", "last_service", "next_followup"):
        if d[k]:
            try:
                date.fromisoformat(d[k])
            except ValueError:
                messagebox.showwarning("Date", f"Use YYYY-MM-DD format (e.g. 2026-12-03) in: {k}")
                return None
    if not d["call_date"]:
        d["call_date"] = today()
    return d


def save(update=False):
    d = read_form()
    if not d:
        return
    names = ["call_date", "customer", "phone", "vehicle", "last_service", "outcome", "next_followup", "remarks"]
    vals = [d[k] for k in names]
    if update:
        if not selected["id"]:
            messagebox.showinfo("Select", "Click a row in the table first.")
            return
        db.execute("UPDATE calls SET " + ",".join(f"{k}=?" for k in names) + " WHERE id=?", vals + [selected["id"]])
    else:
        db.execute("INSERT INTO calls(" + ",".join(names) + ") VALUES(" + ",".join("?" * 8) + ")", vals)
    db.commit()
    clear()
    refresh()


def delete():
    if selected["id"] and messagebox.askyesno("Delete", "Delete this entry?"):
        db.execute("DELETE FROM calls WHERE id=?", (selected["id"],))
        db.commit()
        clear()
        refresh()


def on_select(_):
    sel = tree.selection()
    if not sel:
        return
    r = db.execute("SELECT * FROM calls WHERE id=?", (sel[0],)).fetchone()
    selected["id"] = r[0]
    clear_vals = dict(zip(["call_date", "customer", "phone", "vehicle", "last_service", "outcome", "next_followup", "remarks"], r[1:]))
    for k, e in entries.items():
        e.delete(0, "end")
        e.insert(0, clear_vals[k] or "")
    outcome.set(clear_vals["outcome"] or "")
    remarks.delete("1.0", "end")
    remarks.insert("1.0", clear_vals["remarks"] or "")


def export_csv():
    path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=f"calls_{today()}.csv", filetypes=[("CSV (Excel)", "*.csv")])
    if not path:
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(heads)
        for r in db.execute("SELECT " + ",".join(cols) + " FROM calls ORDER BY call_date DESC, id DESC"):
            w.writerow(r)
    messagebox.showinfo("Exported", f"Saved to:\n{path}")


btns = ttk.Frame(form)
btns.grid(row=n + 4, column=0, pady=4)
for text, cmd in (("Save new", save), ("Update selected", lambda: save(True)), ("Delete", delete), ("Clear", clear)):
    ttk.Button(btns, text=text, command=cmd, width=14).pack(pady=2)
ttk.Button(btns, text="Export to Excel (CSV)", command=export_csv, width=24).pack(pady=(10, 2))

tree.bind("<<TreeviewSelect>>", on_select)
search.bind("<KeyRelease>", refresh)
flt.bind("<<ComboboxSelected>>", refresh)
clear()
refresh()
root.mainloop()
