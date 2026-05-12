CS 305: Operating Systems
Process Scheduling Simulator
Name: Levent Karasu
Number: 200444032

DESCRIPTION
- CPU scheduling simulator implementing: FCFS, SJF (Non-preemptive), Priority (Non-preemptive), Round Robin (Preemptive).
- Outputs Gantt chart, per-process metrics, averages, and CPU utilization.

FILES
- scheduler_cli.py : Command-line version.
- scheduler_gui.py : Optional GUI version.
- processes.txt     : Sample input file.
- starvation.txt    : Custom input demonstrating starvation in Priority scheduling.
- REPORT.pdf        : Report.

HOW TO RUN (CLI - REQUIRED)
Windows:
  py scheduler_cli.py processes.txt --tq 3
Linux/macOS:
  python3 scheduler_cli.py processes.txt --tq 3

HOW TO RUN (GUI - OPTIONAL)
  py scheduler_gui.py
(or run scheduler_gui.exe on Windows)

INPUT FORMAT
Process_ID, Arrival_Time, Burst_Time, Priority
Example:
P1, 0, 8, 3

REQUIREMENTS
- Python 3.7 or higher (for dataclasses support).
- Standard libraries only (no pip install required).
- For Linux users running the GUI: Ensure python3-tk is installed.
