"""
EMO body link: the laptop side of the Wi-Fi connection to the robot body (ESP32-S3).

    laptop  --"EMO?" (UDP broadcast, port 47777)-->  robot   "where are you?"
    laptop  <--"EMO EMO-01 47778 ..."--------------  robot   "here I am"
    laptop  ==TCP connection, port 47778===========  robot

Every message on the TCP connection is: 1 byte type, 4 byte length (little-endian), data.
    'J'  a JSON message (both directions)
    'C'  a camera picture, JPEG (robot -> laptop)

Robot -> laptop JSON: hello, telemetry (every 2 s), event (touch, tipped, upright), face.
Laptop -> robot JSON: {"cmd": "face", "expression": "happy"}, {"cmd": "camera", "fps": 5},
                      {"cmd": "move", "direction": "forward"}, {"cmd": "ping"}

The robot and the laptop must be on the same Wi-Fi network. Try it on its own:
    python robot/body_link.py              # finds the robot, prints what it sends
    python robot/body_link.py --ip 192.168.45.130
"""
import base64
import collections
import ipaddress
import json
import socket
import struct
import threading
import time

import psutil

DISCOVERY_PORT = 47777
LINK_PORT = 47778


def broadcast_addresses() -> list[str]:
    """The broadcast address of every network this computer is on."""
    out = []
    for addrs in psutil.net_if_addrs().values():
        for a in addrs:
            if a.family == socket.AF_INET and a.netmask and not a.address.startswith(("127.", "169.254.")):
                net = ipaddress.IPv4Network(f"{a.address}/{a.netmask}", strict=False)
                out.append(str(net.broadcast_address))
    return out + ["255.255.255.255"]


def discover(timeout: float = 3.0) -> str | None:
    """Ask every network "EMO?" and return the robot's IP address, or None."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.bind(("", 0))
    s.settimeout(0.4)
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            for addr in broadcast_addresses():
                try:
                    s.sendto(b"EMO?", (addr, DISCOVERY_PORT))
                except OSError:
                    pass
            try:
                data, (ip, _) = s.recvfrom(128)
                if data.startswith(b"EMO "):
                    return ip
            except socket.timeout:
                pass
    finally:
        s.close()
    try:                                                   # second way: the robot's name on the network
        ip = socket.gethostbyname("emo.local")
        # Some internet providers answer unknown names with their own server: only accept
        # an address on a home or hotspot network.
        return ip if ipaddress.IPv4Address(ip).is_private else None
    except (OSError, ValueError):
        return None


def jpeg_size(data: bytes) -> tuple[int, int]:
    """Width and height from a JPEG header, without decoding the picture."""
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return 0, 0


class BodyLink:
    """Finds the robot, keeps the connection open, and remembers what it last sent."""

    def __init__(self, ip: str | None = None, fps: float = 5.0, log=print):
        self.fixed_ip = ip
        self.fps = fps
        self.log = log
        self.ip: str | None = None
        self.sock: socket.socket | None = None
        self.connected = False
        self.hello: dict = {}
        self.telemetry: dict = {}
        self.events: collections.deque = collections.deque(maxlen=50)
        self.face = "neutral"
        self.last_jpeg: bytes | None = None
        self.frame_id = 0
        self._send_lock = threading.Lock()
        self._stop = False

    # -- public ------------------------------------------------------------------
    def start(self):
        threading.Thread(target=self._run, name="body-link", daemon=True).start()
        return self

    def stop(self):
        self._stop = True
        self._close()

    def set_face(self, expression: str):
        self.face = expression
        self.send({"cmd": "face", "expression": expression})

    def set_camera_fps(self, fps: float):
        self.fps = fps
        self.send({"cmd": "camera", "fps": round(fps)})

    def move(self, direction: str):
        self.send({"cmd": "move", "direction": direction})

    def send(self, msg: dict) -> bool:
        if not self.connected:
            return False
        data = json.dumps(msg).encode()
        try:
            with self._send_lock:
                self.sock.sendall(b"J" + struct.pack("<I", len(data)) + data)
            return True
        except OSError:
            self._close()
            return False

    @property
    def status(self) -> str:
        if self.connected:
            rssi = self.telemetry.get("rssi")
            return f"connected ({self.ip}{f', Wi-Fi {rssi} dBm' if rssi is not None else ''})"
        return "searching"

    # -- connection --------------------------------------------------------------
    def _run(self):
        announced_search = False
        while not self._stop:
            ip = self.fixed_ip or discover() or self.ip   # last known address as a fallback
            if not ip:
                if not announced_search:
                    self.log("[body] Looking for the robot on the Wi-Fi... "
                             "(it must be on the same network as this laptop)")
                    announced_search = True
                time.sleep(2)
                continue
            try:
                sock = socket.create_connection((ip, LINK_PORT), timeout=5)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                sock.settimeout(10)                        # telemetry arrives every 2 s
            except OSError as e:
                self.log(f"[body] Robot found at {ip} but could not connect: {e}")
                time.sleep(2)
                continue
            self.sock, self.ip, self.connected = sock, ip, True
            announced_search = False
            self.log(f"[body] Connected to the robot at {ip}")
            self.send({"cmd": "camera", "fps": round(self.fps)})
            self.send({"cmd": "face", "expression": self.face})
            try:
                self._read_loop(sock)
            except (OSError, ValueError) as e:
                if not self._stop:
                    self.log(f"[body] Connection to the robot lost: {e}")
            self._close()
            time.sleep(1)

    def _close(self):
        self.connected = False
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def _recv_exact(self, sock: socket.socket, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise ValueError("the robot closed the connection")
            buf += chunk
        return bytes(buf)

    def _read_loop(self, sock: socket.socket):
        while not self._stop:
            header = self._recv_exact(sock, 5)
            kind, size = chr(header[0]), struct.unpack("<I", header[1:])[0]
            if size > 2_000_000:
                raise ValueError(f"message too big ({size} bytes)")
            data = self._recv_exact(sock, size)
            if kind == "C":
                self.last_jpeg = data
                self.frame_id += 1
            elif kind == "J":
                self._handle(json.loads(data))

    def _handle(self, msg: dict):
        kind = msg.get("type")
        if kind == "hello":
            self.hello = msg
            self.log(f"[body] {msg.get('name')} ({msg.get('fw')}): camera "
                     f"{'ok' if msg.get('camera') else 'MISSING'}, tilt sensor "
                     f"{'ok' if msg.get('tilt_sensor') else 'not connected'}")
        elif kind == "telemetry":
            self.telemetry = msg
        elif kind == "event":
            self.events.append((time.time(), msg.get("event")))
            self.log(f"[body] Event: {msg.get('event')}")
        elif kind == "face":
            self.face = msg.get("expression", self.face)


class BodyCamera:
    """The robot's own camera, with the same interface as robot_agent.Camera."""

    def __init__(self, link: BodyLink):
        self.link = link
        self._sent_id = 0

    @property
    def available(self) -> bool:
        return True

    @property
    def source(self) -> str:
        return "robot camera" if self.link.connected and self.link.last_jpeg else "robot camera (waiting)"

    @property
    def last_jpeg(self) -> bytes | None:
        return self.link.last_jpeg

    def read_jpeg(self):
        """The newest picture as (base64 JPEG, width, height), or None if nothing new."""
        if not self.link.connected or self.link.frame_id == self._sent_id or not self.link.last_jpeg:
            return None
        self._sent_id = self.link.frame_id
        jpeg = self.link.last_jpeg
        w, h = jpeg_size(jpeg)
        return base64.b64encode(jpeg).decode("ascii"), w, h

    def release(self):
        pass


if __name__ == "__main__":                                  # quick test on its own
    import argparse
    p = argparse.ArgumentParser(description="Find the EMO robot on the Wi-Fi and show what it sends.")
    p.add_argument("--ip", help="the robot's address, if finding it automatically fails")
    p.add_argument("--seconds", type=float, default=20)
    a = p.parse_args()
    link = BodyLink(a.ip, fps=5).start()
    t0 = time.time()
    faces = ["happy", "curious", "surprised", "sleepy", "processing", "neutral"]
    shown = 0
    while time.time() - t0 < a.seconds:
        time.sleep(2.5)
        if link.connected:
            tele = link.telemetry
            print(f"[test] pictures: {link.frame_id}, Wi-Fi {tele.get('rssi')} dBm, "
                  f"tilt {tele.get('tilt')}, touches {tele.get('touches')}")
            if shown < len(faces):
                print(f"[test] face -> {faces[shown]}")
                link.set_face(faces[shown])
                shown += 1
    link.stop()
