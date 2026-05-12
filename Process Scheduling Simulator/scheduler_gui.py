from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Deque, Callable
from collections import deque
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

Segment = Tuple[int, int, str]  # (start, end, label)

@dataclass
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int
    order: int
    remaining: int = field(init=False)
    finish: Optional[int] = None
    turnaround: Optional[int] = None
    waiting: Optional[int] = None

    def __post_init__(self):
        self.remaining = self.burst

# ---------- Core parsing & metrics ----------
def parse_input(path: str) -> List[Process]:
    procs: List[Process] = []
    with open(path, "r", encoding="utf-8") as f:
        order = 0
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) != 4:
                raise ValueError(f"Bad line (need 4 comma-separated fields): {line}")
            pid, at, bt, pr = parts
            procs.append(Process(pid, int(at), int(bt), int(pr), order))
            order += 1
    return procs

def reset_processes(original: List[Process]) -> List[Process]:
    return [Process(p.pid, p.arrival, p.burst, p.priority, p.order) for p in original]

def finalize_metrics(procs: List[Process]) -> None:
    for p in procs:
        if p.finish is None:
            raise RuntimeError(f"Process {p.pid} never finished.")
        p.turnaround = p.finish - p.arrival
        p.waiting = p.turnaround - p.burst

def cpu_utilization(segments: List[Segment]) -> float:
    if not segments:
        return 0.0
    total = segments[-1][1] - segments[0][0]
    if total <= 0:
        return 0.0
    idle = sum(e - s for s, e, lab in segments if lab == "IDLE")
    return (total - idle) / total * 100.0

def gantt_str(segments: List[Segment]) -> str:
    if not segments:
        return ""
    out = [f"[{segments[0][0]}]"]
    for s, e, lab in segments:
        out.append(f"--{lab}--[{e}]")
    return "".join(out)

def format_report(name: str, segments: List[Segment], procs: List[Process]) -> str:
    lines = []
    lines.append(f"--- Scheduling Algorithm: {name} ---")
    lines.append(f"Gantt Chart: {gantt_str(segments)}\n")
    lines.append("Process   | Finish Time | Turnaround Time | Waiting Time")
    lines.append("--------------------------------------------------------")
    for p in sorted(procs, key=lambda x: x.order):
        lines.append(f"{p.pid:<9}| {p.finish:<11}| {p.turnaround:<15}| {p.waiting}")
    avg_ta = sum(p.turnaround for p in procs) / len(procs) if procs else 0.0
    avg_wt = sum(p.waiting for p in procs) / len(procs) if procs else 0.0
    util = cpu_utilization(segments)
    lines.append("")
    lines.append(f"Average Turnaround Time: {avg_ta:.2f}")
    lines.append(f"Average Waiting Time: {avg_wt:.2f}")
    lines.append(f"CPU Utilization: {util:.1f}%")
    lines.append("")
    return "\n".join(lines)

# ---------- Simulation helpers ----------
def add_arrivals_until(time: int, not_arrived: List[Process], ready: List[Process]) -> None:
    i = 0
    while i < len(not_arrived):
        if not_arrived[i].arrival <= time:
            ready.append(not_arrived.pop(i))
        else:
            i += 1

def add_arrivals(time_from: int, time_to: int, not_arrived: List[Process], ready: List[Process]) -> None:
    i = 0
    while i < len(not_arrived):
        if time_from < not_arrived[i].arrival <= time_to:
            ready.append(not_arrived.pop(i))
        else:
            i += 1

def jump_to_next_arrival(time: int, not_arrived: List[Process], segments: List[Segment]) -> int:
    if not not_arrived:
        return time
    nxt = not_arrived[0].arrival
    if nxt > time:
        segments.append((time, nxt, "IDLE"))
    return nxt

# ---------- Pick rules ----------
def pick_fcfs(ready: List[Process]) -> Process:
    return min(ready, key=lambda p: (p.arrival, p.order))

def pick_sjf(ready: List[Process]) -> Process:
    return min(ready, key=lambda p: (p.burst, p.arrival, p.order))

def pick_priority(ready: List[Process]) -> Process:
    return min(ready, key=lambda p: (p.priority, p.arrival, p.order))

# ---------- Simulators ----------
def simulate_nonpreemptive(procs: List[Process], pick_fn: Callable[[List[Process]], Process]) -> Tuple[List[Segment], List[Process]]:
    not_arrived = sorted(procs, key=lambda p: (p.arrival, p.order))
    ready: List[Process] = []
    segments: List[Segment] = []
    time = 0

    add_arrivals_until(time, not_arrived, ready)

    while ready or not_arrived:
        if not ready:
            time = jump_to_next_arrival(time, not_arrived, segments)
            add_arrivals_until(time, not_arrived, ready)

        p = pick_fn(ready)
        ready.remove(p)

        start = time
        run = p.remaining
        end = start + run
        segments.append((start, end, p.pid))

        add_arrivals(start, end, not_arrived, ready)
        time = end
        p.remaining = 0
        p.finish = time

    finalize_metrics(procs)
    return segments, procs

def simulate_rr(procs: List[Process], tq: int) -> Tuple[List[Segment], List[Process]]:
    if tq <= 0:
        raise ValueError("Time quantum (tq) must be > 0")

    not_arrived = sorted(procs, key=lambda p: (p.arrival, p.order))
    q: Deque[Process] = deque()
    segments: List[Segment] = []
    time = 0

    while not_arrived and not_arrived[0].arrival <= time:
        q.append(not_arrived.pop(0))

    while q or not_arrived:
        if not q:
            time = jump_to_next_arrival(time, not_arrived, segments)
            while not_arrived and not_arrived[0].arrival <= time:
                q.append(not_arrived.pop(0))

        p = q.popleft()
        start = time
        run = min(tq, p.remaining)
        end = start + run
        segments.append((start, end, p.pid))

        while not_arrived and not_arrived[0].arrival <= end:
            q.append(not_arrived.pop(0))

        time = end
        p.remaining -= run

        if p.remaining == 0:
            p.finish = time
        else:
            q.append(p)

    finalize_metrics(procs)
    return segments, procs

# ---------- GUI ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CS305 Process Scheduling Simulator")
        self.geometry("980x680")

        self.input_path = tk.StringVar(value="")
        self.tq = tk.IntVar(value=3)

        self.alg = tk.StringVar(value="ALL")  # FCFS/SJF/RR/PRIORITY/ALL

        self._build()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Input file:").grid(row=0, column=0, sticky="w")
        entry = ttk.Entry(top, textvariable=self.input_path, width=70)
        entry.grid(row=0, column=1, padx=8, sticky="we")

        ttk.Button(top, text="Browse...", command=self.browse).grid(row=0, column=2, padx=4)

        ttk.Label(top, text="RR time quantum (tq):").grid(row=1, column=0, sticky="w", pady=(8,0))
        ttk.Spinbox(top, from_=1, to=1000, textvariable=self.tq, width=8).grid(row=1, column=1, sticky="w", pady=(8,0))

        algo = ttk.LabelFrame(top, text="Algorithm", padding=8)
        algo.grid(row=2, column=0, columnspan=3, sticky="we", pady=(10,0))

        ttk.Radiobutton(algo, text="Run ALL", value="ALL", variable=self.alg).grid(row=0, column=0, padx=6, sticky="w")
        ttk.Radiobutton(algo, text="FCFS", value="FCFS", variable=self.alg).grid(row=0, column=1, padx=6, sticky="w")
        ttk.Radiobutton(algo, text="SJF (Non-preemptive)", value="SJF", variable=self.alg).grid(row=0, column=2, padx=6, sticky="w")
        ttk.Radiobutton(algo, text="Round Robin", value="RR", variable=self.alg).grid(row=0, column=3, padx=6, sticky="w")
        ttk.Radiobutton(algo, text="Priority (Non-preemptive)", value="PRIORITY", variable=self.alg).grid(row=0, column=4, padx=6, sticky="w")

        ttk.Button(top, text="Run", command=self.run).grid(row=3, column=0, columnspan=3, pady=10, sticky="we")

        top.columnconfigure(1, weight=1)

        mid = ttk.Frame(self, padding=(10,0,10,10))
        mid.pack(fill="both", expand=True)

        self.out = tk.Text(mid, wrap="none", font=("Consolas", 11))
        self.out.pack(fill="both", expand=True)

        # scrollbars
        yscroll = ttk.Scrollbar(self.out, orient="vertical", command=self.out.yview)
        self.out.configure(yscrollcommand=yscroll.set)
        yscroll.pack(side="right", fill="y")

    def browse(self):
        path = filedialog.askopenfilename(
            title="Select processes input file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if path:
            self.input_path.set(path)

    def run(self):
        path = self.input_path.get().strip()
        if not path:
            messagebox.showerror("Missing input file", "Please select an input .txt file.")
            return

        try:
            original = parse_input(path)
        except Exception as e:
            messagebox.showerror("Input error", str(e))
            return

        algo = self.alg.get()
        tq = int(self.tq.get())

        self.out.delete("1.0", "end")

        try:
            reports = []

            def add(rep: str):
                reports.append(rep)

            if algo in ("ALL", "FCFS"):
                procs = reset_processes(original)
                seg, done = simulate_nonpreemptive(procs, pick_fcfs)
                add(format_report("FCFS", seg, done))

            if algo in ("ALL", "SJF"):
                procs = reset_processes(original)
                seg, done = simulate_nonpreemptive(procs, pick_sjf)
                add(format_report("SJF (Non-preemptive)", seg, done))

            if algo in ("ALL", "RR"):
                procs = reset_processes(original)
                seg, done = simulate_rr(procs, tq)
                add(format_report(f"Round Robin (tq={tq})", seg, done))

            if algo in ("ALL", "PRIORITY"):
                procs = reset_processes(original)
                seg, done = simulate_nonpreemptive(procs, pick_priority)
                add(format_report("Priority (Non-preemptive)", seg, done))

            self.out.insert("1.0", "\n".join(reports))

        except Exception as e:
            messagebox.showerror("Run error", str(e))

if __name__ == "__main__":
    App().mainloop()
