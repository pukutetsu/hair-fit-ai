"""Open the personal hair trial only after the loopback server responds."""
from pathlib import Path
import json
from subprocess import Popen
import sys
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen
import webbrowser

LOCAL = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8765/"


def main():
    with Popen([
        sys.executable, str(LOCAL / "serve.py"),
        "--model-dir", str(LOCAL / "models" / "inpainting"),
        "--segmenter", str(LOCAL / "models" / "selfie-model.tflite"),
    ]) as server:
        try:
            print("Loading the image model. First launch can take several minutes.", flush=True)
            stop = monotonic() + 600
            while monotonic() < stop and server.poll() is None:
                try:
                    with urlopen(URL + "api/status", timeout=1) as response:
                        if response.status == 200 and json.load(response).get("ready") is True:
                            webbrowser.open(URL)
                            print("Keep this window open while using the app.")
                            return server.wait()
                except (URLError, TimeoutError, ValueError):
                    sleep(0.5)
            print("The app did not start. Check the error above.")
            return 1
        except KeyboardInterrupt:
            return 0
        finally:
            if server.poll() is None:
                server.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
