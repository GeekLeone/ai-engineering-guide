"""流式输出为什么会变成“白屏很久，然后整段蹦出来”：在本机起一个流式服务和两种代理，量一量第一段什么时候到。
不联网，不调用模型。三个服务都只在这台机器上，运行两三秒后自己退出。时间每次运行略有出入。"""
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PIECES, GAP = 10, 0.2          # 上游一共写 10 段，每 0.2 秒写一段


def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return "http://127.0.0.1:%d/" % server.server_port


class Upstream(BaseHTTPRequestHandler):
    """假的模型服务：每隔 GAP 秒写出一行 data: …，写一行发一行。"""

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for number in range(PIECES):
            time.sleep(GAP)
            self.wfile.write(f"data: 第 {number + 1} 段\n\n".encode("utf8"))
            self.wfile.flush()

    def log_message(self, *args):
        pass


def proxy(upstream, buffered):
    class Proxy(BaseHTTPRequestHandler):
        def do_GET(self):
            with urllib.request.urlopen(upstream) as response:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                if buffered:
                    self.wfile.write(response.read())          # 等上游全部写完，再一次交给用户
                else:
                    for line in response:                      # 上游来一行，马上转一行
                        self.wfile.write(line)
                        self.wfile.flush()

        def log_message(self, *args):
            pass
    return Proxy


def arrivals(url):
    """请求 url，返回每一段到达的时刻（从发出请求算起，秒）。"""
    start, times = time.perf_counter(), []
    with urllib.request.urlopen(url) as response:
        for line in response:
            if line.startswith(b"data:"):
                times.append(time.perf_counter() - start)
    return times


if __name__ == "__main__":
    upstream = serve(Upstream)
    for label, url in (("直接连上游", upstream), ("经过逐行转发的代理", serve(proxy(upstream, False))), ("经过带缓冲的代理", serve(proxy(upstream, True)))):
        times = arrivals(url)
        print(f"{label}：收到 {len(times)} 段，第一段在 {times[0]:.1f} 秒到达，最后一段在 {times[-1]:.1f} 秒到达")
