"""Exercise the documented launch command and UI on an isolated loopback port."""
from pathlib import Path
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
os.umask(0o077)
if not __debug__:
    raise SystemExit("Run without Python optimization so assertions are enabled.")
if (ROOT / ".env.local").exists():
    raise SystemExit("For isolation, run the checks in a fresh checkout without .env.local.")
if not Path("/usr/bin/chromium").is_file():
    raise SystemExit("The UI tests require /usr/bin/chromium.")
ENV = {key: val for key, val in os.environ.items() if key in {
    "HOME", "PATH", "USER", "TMPDIR", "LANG", "LC_ALL", "LD_LIBRARY_PATH",
    "XDG_CACHE_HOME", "FONTCONFIG_FILE", "TESSDATA_PREFIX", "TZ"
}}
ENV["PYTHONDONTWRITEBYTECODE"] = "1"
ENV["PATH"] = str(Path(sys.executable).parent) + os.pathsep + ENV["PATH"]


def test(name, *args):
    print("Testing", name, flush=True)
    subprocess.run([sys.executable, "-B", "v6/tests/" + name + ".py", *args],
                   check=True, env=ENV)


def main():
    full = "--full" in sys.argv
    if full:
        subprocess.run([sys.executable,"-B","scripts/check.py"],check=True,env=ENV)
        for name in ("fixture", "deliberate_test", "deliberate_matrix", "sandbox_check",
                     "sandbox_privacy", "models", "contract_flow", "contract_ui", "agent_contract", "handoff_contract", "issue_contract", "facts_contract", "mandate_contract", "closure_contract",
                     "leaders_ui"):
            test(name)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    url = "http://127.0.0.1:" + port
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    cmd = [sys.executable,"-B","-m","uvicorn","v6.tests.archive:app","--host","127.0.0.1",
           "--port",port,"--no-access-log"] if full else ["bash","v6/run.sh"]
    proc = subprocess.Popen(cmd, env={**ENV, "PORT": port})
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise SystemExit("Could not start CONTRA")
            try:
                with client.open(url + "/v6-api/status", timeout=3) as response:
                    info = json.load(response)
                break
            except OSError:
                time.sleep(.2)
        else:
            raise SystemExit("No response from CONTRA")
        assert info["version"] == "6.7" and info["automaticFallback"] is False
        assert not any(x["configured"] for x in info["providers"])
        if not full:
            with client.open(url+"/v6-api/example") as res:
                assert not json.load(res)["pages"]
            try:
                client.open(url+"/v6/example.pptx")
            except urllib.error.HTTPError as ex:
                assert ex.code == 404
            else:
                raise AssertionError("sample should be unavailable")
            test("planning_contract",url)
            test("continuity_contract")
            print("Upload-first verification passed. Local only.")
            return
        with client.open(url + "/v6/example.pptx", timeout=10) as response:
            assert response.read(2) == b"PK"
        cases = ["meeting", "upload"] if not full else ["meeting", "review", "upload"]
        test("journey", "--port", port, "--width", "1366", "--height", "768", "--case", *cases)
        if full:
            for name in ("committee", "presence_check"):
                test(name)
            for name in ("resume", "long_deck"):
                test(name, port)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=20)
    print("Local verification passed. No online inference requested.")


if __name__ == "__main__":
    main()
