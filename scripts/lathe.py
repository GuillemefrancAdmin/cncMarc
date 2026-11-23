"""Lathe mode for the A axis: spin it continuously, then return to CNC milling limits.

Usage (from the cncMarc folder):
    python scripts/lathe.py start          -> spin clockwise at full lathe speed (350 rpm)
    python scripts/lathe.py start 60       -> spin clockwise at 60 rpm (chuck rpm)
    python scripts/lathe.py start 60 ccw   -> spin counter-clockwise
    python scripts/lathe.py stop           -> smooth stop + restore milling limits
    python scripts/lathe.py status         -> print the board status line

Normal CNC use keeps A limited by config.yaml (milling speed). "start" raises A's
max rate/accel on the live board only (never saved), and "stop" sets them back,
so a reboot also returns A to milling limits. The board's Reset / E-stop always
stops the spin immediately.

Talks to FluidNC over WiFi telnet (works even when the USB port is missing).
Override the board address with: set CNC_HOST=192.168.x.x
"""
import os
import socket
import sys
import time

HOST = os.environ.get("CNC_HOST", "192.168.69.73")
PORT = 23

# Milling limits: keep in sync with axes/a in config.yaml.
MILL_RATE = 10800  # deg/min = 30 rpm at the chuck
MILL_ACCEL = 400   # deg/s^2

# Lathe limits on the 24 V supply (tested 2026-11-18, accel 600, 10-12 s runs):
# 350 rpm chuck (126000 deg/min, ~1400 rpm motor) OK, 400 rpm stalled.
LATHE_MAX_RPM = 350
LATHE_ACCEL = 600

# degrees; at full speed that is ~8 min of spinning, at 10 rpm ~4.6 h. Do NOT go higher:
# a 3,000,000 deg jog crept at ~2 deg/s and ignored jog-cancel (float precision loss in
# the planner on huge moves, tested 2026-11-23). 1,000,000 ran right from 10 to 350 rpm.
JOG_DISTANCE = 1_000_000


def connect(retries=5):
    for i in range(retries):
        try:
            return socket.create_connection((HOST, PORT), timeout=3)
        except OSError as e:
            print(f"connect to {HOST}:{PORT} failed ({e}), retrying...")
            time.sleep(3)
    sys.exit("Board not reachable over WiFi. Is it powered / rebooting?")


def read_for(s, seconds):
    s.settimeout(0.2)
    end = time.time() + seconds
    out = b""
    while time.time() < end:
        try:
            out += s.recv(4096)
        except socket.timeout:
            pass
    return out.decode(errors="replace")


def status(s):
    s.sendall(b"?")
    lines = [l for l in read_for(s, 0.5).splitlines() if l.startswith("<")]
    return lines[-1] if lines else "(no status)"


def send(s, cmd):
    s.sendall((cmd + "\n").encode())
    reply = read_for(s, 0.6).strip()
    print(f">>> {cmd}\n{reply}")
    return reply


def wait_idle(s, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        st = status(s)
        if "Idle" in st:
            return st
    return st


def start(rpm, direction):
    if rpm > LATHE_MAX_RPM:
        print(f"{rpm} rpm is above the tested continuous limit; using {LATHE_MAX_RPM} rpm.")
        rpm = LATHE_MAX_RPM
    feed = round(rpm * 360)
    sign = "-" if direction == "ccw" else ""
    s = connect()
    read_for(s, 0.5)
    st = status(s)
    print(st)
    if "Jog" in st or "Run" in st:
        s.sendall(b"\x85")  # cancel the current jog before restarting
        wait_idle(s)
    if "Alarm" in st:
        sys.exit("Board is in Alarm; clear it ($X) first.")
    send(s, f"$/axes/a/max_rate_mm_per_min={max(feed, MILL_RATE)}")
    send(s, f"$/axes/a/acceleration_mm_per_sec2={LATHE_ACCEL}")
    send(s, f"$J=G91 A{sign}{JOG_DISTANCE} F{feed}")
    time.sleep(1.5)
    print(status(s))
    print(f"Spinning {direction} at {rpm} rpm. Stop with: python scripts/lathe.py stop")
    s.close()


def stop():
    s = connect()
    read_for(s, 0.3)
    s.sendall(b"\x85")  # jog cancel: smooth decel to a stop
    print(wait_idle(s))
    send(s, f"$/axes/a/max_rate_mm_per_min={MILL_RATE}")
    send(s, f"$/axes/a/acceleration_mm_per_sec2={MILL_ACCEL}")
    print("Stopped; A is back to milling limits.")
    s.close()


def main():
    args = [a.lower() for a in sys.argv[1:]]
    if not args or args[0] not in ("start", "stop", "status"):
        sys.exit(__doc__)
    if args[0] == "stop":
        stop()
    elif args[0] == "status":
        s = connect()
        read_for(s, 0.3)
        print(status(s))
        s.close()
    else:
        rpm = float(args[1]) if len(args) > 1 else LATHE_MAX_RPM
        direction = "ccw" if "ccw" in args[2:] else "cw"
        start(rpm, direction)


if __name__ == "__main__":
    main()
