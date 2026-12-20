from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import webbrowser,functools
root=Path(__file__).resolve().parent/'browser'
assets={
  "vision.mjs": [
    "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.22-rc.20250304/vision_bundle.mjs",
    "3252b10e0fd26c4095e4b6ee545c1c898120b3a3813388ecd4876abe6f1399a9"
  ],
  "hand.task": [
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
    "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
  ],
  "crease.onnx": [
    "https://raw.githubusercontent.com/samuelwbarber/palm-line-reader/main/models/student_fp32.onnx",
    "3c02b88b82e54889d0ab2bf2ba108aec554a1b50759f7c7aaa45f2f114ed24ff"
  ],
  "ort-wasm-simd-threaded.mjs": [
    "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/ort-wasm-simd-threaded.mjs",
    "30dd851d9c00622940500f71ddd2ff8820c5cb65270816080175b958705385a8"
  ],
  "ort-wasm-simd-threaded.wasm": [
    "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/ort-wasm-simd-threaded.wasm",
    "71aef04959c5c1b6de461b6538e2058e306610034a85aad2742d0c7fd4533fe4"
  ],
  "ort.wasm.min.mjs": [
    "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/ort.wasm.min.mjs",
    "6ef726f355b791129f7ddf3f62e7877a16b9b777abe87004b8ab306e6b9cf265"
  ],
  "vision_wasm_internal.js": [
    "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.22-rc.20250304/wasm/vision_wasm_internal.js",
    "4a97e2520ba506c680ecd6ba6acfb146888afa0e2746d57f205352bc6ebb82eb"
  ],
  "vision_wasm_internal.wasm": [
    "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.22-rc.20250304/wasm/vision_wasm_internal.wasm",
    "f00ec4731faa23b3e714d00e88d4d10e2df5c0a427d3a2b4ae6e3526fdd14ef7"
  ]
}
class Local(SimpleHTTPRequestHandler):
    def list_directory(self,path):
        self.send_error(404)
    def do_GET(self):
        if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':
            self.send_error(403)
            return
        super().do_GET()
if __name__=='__main__':
    from urllib.request import urlopen
    import hashlib
    for name,(url,expected) in assets.items():
        path=root/name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==expected:continue
        print('Installing',name)
        with urlopen(url,timeout=120) as response:data=response.read()
        if hashlib.sha256(data).hexdigest()!=expected:raise ValueError('Asset mismatch: '+name)
        path.write_bytes(data)
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Local,directory=str(root))) as server:
        url=f'http://127.0.0.1:{server.server_port}/'
        print('VolarLab is running on',url,'\nKeep this window open while working.')
        webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
