"""HTTP/1.1 keep-alive threaded static server + indirected GLB upload."""
import os, time, json, glob
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

AVATAR_DIR  = os.path.join(os.path.dirname(__file__), "avatars")
POINTER     = os.path.join(AVATAR_DIR, "current.txt")
MAX_UPLOAD  = 200 * 1024 * 1024
KEEP_LAST_N = 3

def current_avatar_path():
    """Return absolute path to the live avatar GLB."""
    try:
        with open(POINTER, "r", encoding="utf-8") as f:
            name = f.read().strip()
        p = os.path.join(AVATAR_DIR, name)
        if os.path.isfile(p):
            return p
    except Exception:
        pass
    fallback = os.path.join(AVATAR_DIR, "kangana.glb")
    return fallback if os.path.isfile(fallback) else None


def cleanup_old_uploads():
    """Keep only the most recent N timestamped uploads."""
    pattern = os.path.join(AVATAR_DIR, "kangana_*.glb")
    files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
    for old in files[KEEP_LAST_N:]:
        try:
            os.remove(old)
        except Exception:
            pass


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".mjs": "application/javascript",
        ".glb": "model/gltf-binary",
        ".js":  "application/javascript",
    }

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    # serve the canonical avatar URL from whichever file the pointer names
    def do_GET(self):
        # strip query string for path matching
        raw_path = self.path.split("?", 1)[0]
        if raw_path == "/avatars/kangana.glb":
            target = current_avatar_path()
            if not target:
                self.send_error(404, "no avatar uploaded yet")
                return
            try:
                size = os.path.getsize(target)
                self.send_response(200)
                self.send_header("Content-Type", "model/gltf-binary")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(target, "rb") as f:
                    while True:
                        chunk = f.read(64 * 1024)
                        if not chunk:
                            break
                        try:
                            self.wfile.write(chunk)
                        except (ConnectionAbortedError, BrokenPipeError):
                            return
            except FileNotFoundError:
                self.send_error(404, "avatar file vanished mid-read")
            return
        return super().do_GET()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        if self.path != "/upload":
            self.send_error(404, "POST only allowed on /upload")
            return

        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            self._json(400, {"error": "empty body"})
            return
        if length > MAX_UPLOAD:
            self._json(413, {"error": f"file too large (>{MAX_UPLOAD // 1024 // 1024} MB)"})
            return

        # write to a unique timestamped file — never touches the live avatar mid-write
        ts = time.strftime("%Y%m%d_%H%M%S")
        new_name = f"kangana_{ts}.glb"
        new_path = os.path.join(AVATAR_DIR, new_name)

        received = 0
        try:
            with open(new_path, "wb") as f:
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 256, remaining))
                    if not chunk:
                        break
                    f.write(chunk)
                    received += len(chunk)
                    remaining -= len(chunk)
        except Exception as e:
            try: os.remove(new_path)
            except: pass
            try: self._json(500, {"error": f"upload aborted: {e}"})
            except: pass
            return

        # validate GLB magic
        try:
            with open(new_path, "rb") as f:
                magic = f.read(4)
            if magic != b"glTF":
                os.remove(new_path)
                self._json(400, {"error": "not a valid GLB file (magic bytes mismatch)"})
                return
        except Exception as e:
            self._json(500, {"error": f"validation failed: {e}"})
            return

        # flip the pointer (this is a tiny text write — never contested)
        try:
            with open(POINTER, "w", encoding="utf-8") as f:
                f.write(new_name)
            cleanup_old_uploads()
            self._json(200, {
                "ok": True,
                "size": received,
                "savedAs": f"avatars/{new_name}",
                "timestamp": int(time.time())
            })
        except Exception as e:
            self._json(500, {"error": f"pointer write failed: {e}"})

    def _json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionAbortedError, BrokenPipeError):
            pass


if __name__ == "__main__":
    # one-time bootstrap: if there's a kangana.glb but no pointer, point at it
    legacy = os.path.join(AVATAR_DIR, "kangana.glb")
    if os.path.isfile(legacy) and not os.path.isfile(POINTER):
        with open(POINTER, "w", encoding="utf-8") as f:
            f.write("kangana.glb")

    addr = ("0.0.0.0", 8091)
    with ThreadingHTTPServer(addr, Handler) as httpd:
        print(f"Serving HTTP/1.1 (threaded) on http://{addr[0]}:{addr[1]}/")
        print(f"Current avatar: {current_avatar_path()}")
        httpd.serve_forever()
