import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("SPEECH_URL", "http://speech:8000")
MODEL = os.environ.get("SPEECH_MODEL", "Systran/faster-whisper-small")


def main() -> int:
    request = urllib.request.Request(f"{BASE}/v1/models/{MODEL}", method="POST")
    for _ in range(120):
        try:
            with urllib.request.urlopen(request, timeout=900) as response:
                print(f"model {MODEL}: {response.status}")
                return 0
        except urllib.error.HTTPError as error:
            if error.code in {200, 201, 409}:
                return 0
            time.sleep(3)
        except urllib.error.URLError, TimeoutError, ConnectionError:
            time.sleep(3)
    return 1


sys.exit(main())
