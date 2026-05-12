from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Optional
import argparse


@dataclass
class Proc:
    pid: str
    arrival: int
    burst: int
    priority: int
    order: int  # input order for FCFS tie-break
    remaining: int = field(init=False)
    finish: Optional[int] = None

    def __post_init__(self):
        self.remaining = self.burst


@dataclass
class Segment:
    start: int
    end: int
    label: str  # pid or "IDLE"


def parse_process_file(path: str) -> List[Proc]:
    procs: List[Proc] = []
    with open(path, "r", encoding="utf-8") as f:
        order = 0
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            parts = [p.strip() for p in raw.split(",")]
            if len(parts) != 4:
                raise ValueError(f"Invalid line (expected 4 comma-separated fields): {raw}")

            pid = parts[0]
            arrival = int(parts[1])
            burst = int(parts[2])
            priority = int(parts[3])

            procs.append(Proc(pid, arrival, burst, priority, order))
            order += 1

    if not procs:
        raise ValueError("Input file has no processes.")
    return procs


def reset_procs(procs: List[Proc]) -> List[Proc]:
    # deep-ish copy without importing copy
    fresh = []
    for p in procs:
        fresh.append(Proc(p.pid, p.arrival, p.burst, p.priority, p.order))
    return fresh


def format_gantt(segments: List[Segment]) -> str:
    # Example: [0]--P1--[8]--IDLE--[10]--P2--[12]
    if not segments:
        return "[0]"
    out = f"[{segments[0].start}]"
    for seg in segments:
        out += f"--{seg.label}--[{seg.end}]"
    return out


def compute_metrics(procs: List[Proc], total_time: int, idle_time: int) -> Tuple[Dict[str, Dict[str, int]], float, float, float]:
    table: Dict[str, Dict[str, int]] = {}
    sum_tat = 0
    sum_wt = 0

    for p in sorted(procs, key=lambda x: x.order):
        if p.finish is None:
            raise RuntimeError(f"Process {p.pid} has no finish time (bug in scheduler).")
        tat = p.finish - p.arrival
        wt = tat - p.burst
        table[p.pid] = {
            "finish": p.finish,
            "turnaround": tat,
            "waiting": wt,
        }
        sum_tat += tat
        sum_wt += wt

    n = len(procs)
    avg_tat = sum_tat / n
    avg_wt = sum_wt / n
    cpu_util = 0.0 if total_time == 0 else ((total_time - idle_time) / total_time) * 100.0
    return table, avg_tat, avg_wt, cpu_util


def print_result(name: str, segments: List[Segment], procs: List[Proc], total_time: int, idle_time: int) -> None:
    table, avg_tat, avg_wt, cpu_util = compute_metrics(procs, total_time, idle_time)

    print(f"--- Scheduling Algorithm: {name} ---")
    print(f"Gantt Chart: {format_gantt(segments)}\n")

    print("Process   | Finish Time | Turnaround Time | Waiting Time")
    print("--------------------------------------------------------")
    for p in sorted(procs, key=lambda x: x.order):
        m = table[p.pid]
        print(f"{p.pid:<9}| {m['finish']:<11}| {m['turnaround']:<15}| {m['waiting']}")
    print()
    print(f"Average Turnaround Time: {avg_tat:.2f}")
    print(f"Average Waiting Time: {avg_wt:.2f}")
    print(f"CPU Utilization: {cpu_util:.1f}%\n")


def push_ready_by_arrival(time: int, all_procs: List[Proc], idx: int, ready: List[Proc]) -> int:
    # all_procs must be sorted by (arrival, order)
    while idx < len(all_procs) and all_procs[idx].arrival <= time:
        ready.append(all_procs[idx])
        idx += 1
    return idx


def pick_fcfs(ready: List[Proc]) -> Proc:
    # FCFS tie-break: arrival then input order (ready already appended in that order)
    return ready.pop(0)


def pick_sjf(ready: List[Proc]) -> Proc:
    # Non-preemptive: pick smallest burst among ready
    # tie-break FCFS -> by arrival then order; since ready is in arrival/order append order,
    # sorting by (burst, arrival, order) respects FCFS as secondary.
    ready.sort(key=lambda p: (p.burst, p.arrival, p.order))
    return ready.pop(0)


def pick_priority_np(ready: List[Proc]) -> Proc:
    # Non-preemptive: lower number => higher priority
    # tie-break FCFS -> by arrival then order
    ready.sort(key=lambda p: (p.priority, p.arrival, p.order))
    return ready.pop(0)


def schedule_non_preemptive(procs: List[Proc], picker, name: str) -> None:
    all_procs = sorted(procs, key=lambda p: (p.arrival, p.order))
    time = 0
    idx = 0
    ready: List[Proc] = []
    segments: List[Segment] = []
    idle_time = 0

    while True:
        idx = push_ready_by_arrival(time, all_procs, idx, ready)

        if not ready:
            if idx >= len(all_procs):
                break  # done
            # CPU idle until next arrival
            next_t = all_procs[idx].arrival
            if next_t > time:
                segments.append(Segment(time, next_t, "IDLE"))
                idle_time += (next_t - time)
                time = next_t
            continue

        p = picker(ready)
        start = time
        end = time + p.burst
        segments.append(Segment(start, end, p.pid))
        time = end
        p.finish = time

    total_time = segments[-1].end if segments else 0
    print_result(name, segments, procs, total_time, idle_time)


def schedule_rr(procs: List[Proc], tq: int) -> None:
    if tq <= 0:
        raise ValueError("Time quantum must be positive.")

    all_procs = sorted(procs, key=lambda p: (p.arrival, p.order))
    time = 0
    idx = 0
    ready: List[Proc] = []
    segments: List[Segment] = []
    idle_time = 0

    # If CPU is idle at start until first arrival
    if all_procs and all_procs[0].arrival > 0:
        segments.append(Segment(0, all_procs[0].arrival, "IDLE"))
        idle_time += all_procs[0].arrival
        time = all_procs[0].arrival

    idx = push_ready_by_arrival(time, all_procs, idx, ready)

    while ready or idx < len(all_procs):
        if not ready:
            # idle until next arrival
            next_t = all_procs[idx].arrival
            if next_t > time:
                segments.append(Segment(time, next_t, "IDLE"))
                idle_time += (next_t - time)
                time = next_t
            idx = push_ready_by_arrival(time, all_procs, idx, ready)
            continue

        p = ready.pop(0)

        run = min(tq, p.remaining)
        start = time
        end = time + run
        segments.append(Segment(start, end, p.pid))
        time = end
        p.remaining -= run

        # New arrivals during this slice join the queue before re-queuing current process
        idx = push_ready_by_arrival(time, all_procs, idx, ready)

        if p.remaining > 0:
            ready.append(p)
        else:
            p.finish = time

    total_time = segments[-1].end if segments else 0
    print_result(f"Round Robin (tq={tq})", segments, procs, total_time, idle_time)


def main():
    ap = argparse.ArgumentParser(description="CS305 Process Scheduling Simulator (CLI)")
    ap.add_argument("input_file", help="Path to process input file (e.g., processes.txt)")
    ap.add_argument("--tq", type=int, default=3, help="Time quantum for Round Robin (default: 3)")
    args = ap.parse_args()

    base = parse_process_file(args.input_file)

    # FCFS
    schedule_non_preemptive(reset_procs(base), pick_fcfs, "FCFS")

    # SJF
    schedule_non_preemptive(reset_procs(base), pick_sjf, "SJF (Non-preemptive)")

    # RR
    schedule_rr(reset_procs(base), args.tq)

    # Priority
    schedule_non_preemptive(reset_procs(base), pick_priority_np, "Priority (Non-preemptive)")


if __name__ == "__main__":
    main()
