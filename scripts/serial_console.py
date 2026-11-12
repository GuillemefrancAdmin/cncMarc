"""Send commands to FluidNC over USB serial and print the replies.

Usage:
    python scripts/serial_console.py            -> prints boot log + status
    python scripts/serial_console.py "$$" "?"   -> sends each command in order
    python scripts/serial_console.py "$Bye"     -> restarts the board

Requires: pip install pyserial
Note: opening the port resets the ESP32, so the boot log prints first.
Close the FluidNC web UI / any other serial program first (the port can only be open once).
"""
import os
import sys
import time

import serial

PORT = os.environ.get("CNC_PORT", "COM4")  # override: set CNC_PORT=COMx
BAUD = 115200


def read_for(s, seconds):
    end = time.time() + seconds
    out = b""
    while time.time() < end:
        out += s.read(4096)
    return out.decode(errors="replace")


def main():
    cmds = sys.argv[1:] or ["?"]
    with serial.Serial(PORT, BAUD, timeout=0.3) as s:
        s.dtr = False
        s.rts = False
        print(read_for(s, 6))  # boot messages after the reset
        for c in cmds:
            data = c.encode() if c == "?" else (c + "\n").encode()
            s.write(data)
            print(f">>> {c}")
            print(read_for(s, 8 if c.lower() == "$bye" else 2))


if __name__ == "__main__":
    main()
