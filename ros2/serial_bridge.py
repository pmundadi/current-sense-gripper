"""Forward the Pico's USB serial port to a TCP port, so the driver in Docker can reach it.

Why: Docker Desktop on a Mac runs containers in a Linux VM and can't pass USB devices
into it. So this runs on the Mac itself (normal Python, the repo's .venv), and the
container connects to it with pyserial's socket:// URL. Bytes go through unchanged.

    python ros2/serial_bridge.py                 # finds /dev/cu.usbmodem*, listens on 7777
    python ros2/serial_bridge.py --port /dev/cu.usbmodem1101 --tcp 7777

Then start the driver with:  BACKEND=real PORT=socket://host.docker.internal:7777 docker compose up
On Linux you don't need this: pass the device straight in (see docker-compose.yml).
"""
import argparse
import glob
import socket
import sys
import threading

import serial   # pip install pyserial

client = None   # the one connected TCP client, or None


def serial_to_tcp(ser):
    """Runs forever in a thread: whatever the Pico sends goes to the client (if any)."""
    global client
    while True:
        data = ser.read(ser.in_waiting or 1)    # blocks until at least 1 byte
        c = client
        if c is not None:
            try:
                c.sendall(data)
            except OSError:
                client = None                   # client went away; keep reading the Pico


def main():
    global client
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="serial device (default: first /dev/cu.usbmodem*)")
    ap.add_argument("--tcp", type=int, default=7777)
    ap.add_argument("--host", default="127.0.0.1",
                    help="127.0.0.1 = this Mac only (Docker Desktop still reaches it)")
    args = ap.parse_args()

    port = args.port or next(iter(sorted(glob.glob("/dev/cu.usbmodem*") +
                                         glob.glob("/dev/ttyACM*"))), None)
    if not port:
        sys.exit("No Pico found. Plugged in with a data cable? Thonny/mpremote closed?")
    ser = serial.Serial(port, 115200, timeout=None)   # USB serial ignores the baud rate
    threading.Thread(target=serial_to_tcp, args=(ser,), daemon=True).start()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.tcp))
    srv.listen(1)
    print("Bridging %s <-> tcp %s:%d. Ctrl+C to stop." % (port, args.host, args.tcp))
    while True:
        conn, addr = srv.accept()               # one client at a time
        print("client connected:", addr)
        client = conn
        while True:                             # client -> Pico (commands)
            data = conn.recv(1024)
            if not data:
                break
            ser.write(data)
        client = None
        conn.close()
        print("client disconnected")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
