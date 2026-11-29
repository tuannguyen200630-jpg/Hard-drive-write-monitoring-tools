# Physical Disk Monitor

A Python 3.11+ 64-bit application for Windows 10/11 with a CustomTkinter dark-mode UI and system tray support. It tracks read/write counters on each `\\.\PhysicalDriveN` using `IOCTL_DISK_PERFORMANCE`, and queries device descriptors using `IOCTL_STORAGE_QUERY_PROPERTY`. PowerShell `Get-Disk` / `Get-PhysicalDisk` / `Get-Partition` provide metadata and partition mapping, with WMI as a fallback. Drive types that cannot be determined are shown as Unknown.

## Install and Run

Open a Terminal with Administrator rights:

```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
diskperf -y
python -B -m src.main
```

Restart Windows if the counters are still unavailable. Closing the window minimizes the app to the tray; choose Open dashboard or Exit in the tray menu to quit completely. No network service is required. SQLite history is stored at `%LOCALAPPDATA%\PhysicalDiskMonitor\history.sqlite3`; back it up only after the app has exited. Each serial number has daily statistics and an all-time tracked total. Counters already present at the first sample are not added. Missing/duplicate serials or API errors display a notice instead of being replaced with fake data.

## Testing and Packaging

```bat
python -m pytest -q
build.bat
```

Build on Windows with 64-bit Python. The resulting `dist\PhysicalDiskMonitor.exe` runs with the current user's privileges (UAC is not forced, in order to support the HKCU Run key); you can choose Run as administrator when needed. On Linux, only install pytest in a virtualenv and run `python -m pytest -q`; do not install pywin32 or run the Windows GUI. The mock provider is for tests only.

## What the Numbers Mean and Their Limits

These are bytes of I/O completed at the Windows device layer, **not** physical bytes inside the NAND: write amplification, firmware cache, RAID/Storage Spaces, compression, and wear leveling cannot be measured accurately through this API. Virtual drives/RAID may represent a single logical device rather than each member drive. The app does not claim to measure NAND. Lifetime NVMe data, if supported by the driver, comes from the controller's Health Log and consists of Data Units reported by the controller, not NAND writes; a controller with multiple namespaces may report a shared total.

Decimal units: KB = 1000 B, MB = 1000000 B. Deltas use Python integers, so there is no 32/64-bit overflow. When a counter decreases, a device disconnects, or the index changes, the baseline is re-taken. A sampling interval longer than 5 seconds keeps the delta but discards the instantaneous speed to avoid misleading values after sleep. I/O that occurs while the app is closed, or between the last write and a crash, cannot be recovered; a reset where the new counter has already exceeded the old value cannot be reliably detected. A delta that crosses midnight is assigned to the day the sample ends, not split precisely across days. Non-standard or duplicate serials are not merged arbitrarily.

## Required Verification on Windows Before Release

Test with real NVMe/SATA SSD/HDD drives; cross-check against Disk Management and Performance Monitor's PhysicalDisk Disk Read/Write Bytes/sec; create test files on the target drive; test sleep/wake, drive unplug/replug, port changes, tray, reopening history, access permissions, and the exe on a clean machine. These hardware/GUI checks have not been performed in the Linux environment.

## RAM-Only Mode and Background Operation

- The 0.5/1/2-second measurement loop only queries `IOCTL_DISK_PERFORMANCE` on already-open handles (`dwDesiredAccess=0`) and accumulates in RAM. It does not scan PowerShell/WMI, reopen handles, write logs, or commit SQL every second.
- Metadata is scanned only at startup and when **Refresh** is clicked. After plugging/unplugging a drive, changing partitions, or when a handle fails, click this button. A failed handle stops being queried; all handles are closed when the worker ends. Refresh creates a new baseline and does not wrongly add the difference between the old and new devices.
- NVMe Health uses a separate `IOCTL_STORAGE_QUERY_PROPERTY` at startup, then no more often than once every 15 minutes. Counters are 128-bit, and each Data Unit = 512000 bytes. SATA/USB/unsupported drivers show "no data yet" and do not fall back to continuous WMI SMART queries. Clicking Refresh does not bypass the 15-minute Health limit.
- SQLite has no periodic save timer. At startup, an existing database is read immutable/read-only into RAM; if no file exists, no file/folder is created. The measurement loop, UI, and history all use RAM. Data is flushed only on Sleep/Hibernate, shutdown/restart/logoff, `atexit`, or the Reset session / Export CSV / Exit actions. The Today and All-time totals in the UI include data that has not yet been flushed.
- SQLite configuration: `journal_mode=MEMORY`, `synchronous=NORMAL`, `temp_store=MEMORY`. No WAL/journal is created on disk during normal operation; a write connection is opened only during a flush. If an old WAL/journal containing data is detected, the app reports that recovery is needed first rather than writing for recovery at startup. Do not delete these files manually.
- When a flush fails, RAM is kept intact, the UI reports the error, and automatic retries stop; fix permissions/disk space, then use Reset / Export CSV / Exit to try saving again. A successful exit is not confirmed when the flush fails.
- The **X** button only hides the app to the tray. Only the **Exit** button or the tray menu item **Exit** closes the application. While hidden, the worker keeps measuring but does not update/draw widgets; only the latest snapshot is kept, with no frame queue buildup. Reopening the window draws the snapshot immediately.

Start directly in the tray:

```bat
python -B -m src.main --minimized
rem Or the packaged build:
PhysicalDiskMonitor.exe --minimized
```

The **Start with Windows** switch creates/removes exactly one value, `PhysicalDiskIOMonitor`, at `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. The command uses an absolute path, correctly quotes paths with spaces, and includes `--minimized`; the source build prefers `pythonw.exe -B` so no bytecode cache is created. Keep the exe/virtualenv location fixed, or toggle the switch off and on again after moving it. This is autostart at user logon, not a Windows service, and it does not self-elevate. `diskperf -y` needs Administrator once; the exact read permissions still depend on the driver/Windows policy.

### Durability Limits and Verifying Effectiveness

The app flushes synchronously when it receives `WM_POWERBROADCAST / PBT_APMSUSPEND` before Sleep/Hibernate, and stops sampling until Resume. `PBT_APMRESUMEAUTOMATIC` (along with the manual resume notification) clears the old baseline and does not add sleep time or deltas across sleep. A sample that was in progress before suspend is also discarded. The app also flushes on `WM_QUERYENDSESSION`; a real `WM_ENDSESSION` that ends the session stops sampling and flushes. `atexit` is a fallback layer when Python exits normally. There are no guarantees on power loss, Task Manager End task, forced OS termination, or a hung driver. **All data since the most recent event-driven save may be lost**; there is no longer a 5-minute bound. The in-RAM journal also increases the risk of database corruption if a crash occurs during a commit. This is a deliberate trade-off of the requested low-write configuration.

Exactly zero physical writes is not guaranteed: writes still occur at permitted events, CSV/Registry per user action, OS cache/paging, driver activity, and PyInstaller onefile extraction at startup. Linux tests verify call structure, no timer-based saving, and event-based saving; the app's write level and `Service Host: Windows Event Log` must be re-measured on Windows using Resource Monitor/Process Monitor over at least 10 minutes. Do not modify or disable the Windows Event Log service.

## Tracked Time and Daily History

- The header shows `Current session (01h 24m 15s)`; each card has its own per-drive tracked time. Reset session sets the byte counts and the session clock to 0 after history has been saved successfully.
- The clock sums the intervals between two consecutive valid samples using monotonic time, including when the drive has no I/O. It does not add sleep intervals, periods without samples, counter resets, epoch changes, or gaps longer than 5 seconds. The header clock is not multiplied by the number of drives.
- `Today (measured …)` and `All-time (X days • Y hours)` tie bytes to the total **tracked time**, not the number of calendar days since installation. One all-time day equals 24 tracked hours. Time is split at local midnight; bytes in an interval crossing midnight are still assigned to the day the sample ends, because it is impossible to know exactly when the bytes were transferred within that interval.
- The schema adds `tracked_seconds` (REAL, accumulating fractional seconds) and `model`. An old schema is migrated only on a permitted flush, not written at startup. Historical bytes are preserved; older days without tracked time stay at 0 and are not estimated. Therefore the displayed time only includes intervals recorded since this upgrade.
- **Daily history** opens a table with Date / Tracked time / Drive name / Serial / Total Read / Total Write, including older data and data still in RAM. The Update table button only reads RAM. The CSV adds `TrackedSeconds` and `Model`.
- **Open data folder** opens Explorer with `%LOCALAPPDATA%\PhysicalDiskMonitor\history.sqlite3` selected (the old file name is kept so history is not lost). If no flush has happened yet, the app opens the existing parent folder and reports that the file has not been created; this action does not force the database to be saved.
