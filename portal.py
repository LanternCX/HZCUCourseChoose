import json
import socket
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

BASE = "https://ijw.hzcu.edu.cn"
LOGIN = BASE + "/xtgl/login_slogin.html"


def request(session, url, data=None):
    for _ in range(6):
        if not url.startswith(BASE + "/"):
            raise ValueError("非本站 HTTPS 地址，已停止")
        response = session.request("GET" if data is None else "POST", url,
                                   data=data, allow_redirects=False, timeout=(10, 45))

        response.raise_for_status()
        if not response.is_redirect:
            return response
        if data is not None and response.status_code in (307, 308):
            raise ValueError("拒绝重发登录表单")
        url = urljoin(url, response.headers["Location"])
        data = None
    raise ValueError("重定向次数过多")


def login(session):
    path = Path.home() / ".hzcu-login.json"
    if path.stat().st_mode & 0o077:
        raise ValueError("账号文件权限过宽")
    account = json.loads(path.read_text())
    page = BeautifulSoup(request(session, LOGIN).content, "html.parser")
    if page.select_one('#mmsfjm[value="0"]') is None or page.select_one('[name=yzm]'):
        raise ValueError("登录流程变化或需要验证码")
    token = page.select_one('input[name=csrftoken]')["value"]
    password = account["password"]
    session.headers.update({"Origin": BASE, "Referer": LOGIN})
    return request(session, LOGIN, {"csrftoken": token, "language": "zh_CN",
                                    "ydType": "", "yhm": account["username"],
                                    "mm": [password, password]})


@contextmanager
def connection(campus=False):
    """CLI 专用。校内解析仅在当前进程的会话期间生效。"""
    resolve = socket.getaddrinfo

    def campus_dns(host, *args, **kwargs):
        return resolve("10.61.183.186" if host == urlsplit(BASE).hostname else host,
                       *args, **kwargs)

    with requests.Session() as session:
        session.trust_env = False
        try:
            if campus:
                socket.getaddrinfo = campus_dns
            yield session
        finally:
            socket.getaddrinfo = resolve
