#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过 SSH 在远程主机执行命令（流式输出）。

依赖: pip install paramiko
环境变量:
  ASA_SSH_HOST      远程主机 IP/域名（必填）
  ASA_SSH_USER      用户名（默认 root）
  ASA_SSH_PASSWORD  密码（密码登录时必填）
  ASA_SSH_PORT      端口（默认 22）
  ASA_SSH_KEY       私钥文件路径（可选；使用密钥时设置）
用法:
  python3 ssh_run.py "docker ps"
  python3 ssh_run.py -f some_script.sh
"""
import os
import sys
import time

import paramiko


def connect():
    host = os.environ["ASA_SSH_HOST"]
    user = os.environ.get("ASA_SSH_USER", "root")
    port = int(os.environ.get("ASA_SSH_PORT", "22"))
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    kw = dict(hostname=host, port=port, username=user, timeout=20,
              banner_timeout=20, auth_timeout=20)
    if os.environ.get("ASA_SSH_KEY"):
        kw["key_filename"] = os.environ["ASA_SSH_KEY"]
        kw["look_for_keys"] = True
    else:
        kw["password"] = os.environ.get("ASA_SSH_PASSWORD", "")
        kw["look_for_keys"] = False
        kw["allow_agent"] = False
    c.connect(**kw)
    return c


def main():
    args = sys.argv[1:]
    if args and args[0] == "-f" and len(args) > 1:
        cmd = open(args[1], "r", encoding="utf-8").read()
    elif args:
        cmd = " ".join(args)
    else:
        cmd = sys.stdin.read()

    c = connect()
    ch = c.get_transport().open_session()
    ch.exec_command(cmd)
    out, err = sys.stdout.buffer, sys.stderr.buffer
    while True:
        got = False
        while ch.recv_ready():
            out.write(ch.recv(65536)); out.flush(); got = True
        while ch.recv_stderr_ready():
            err.write(ch.recv_stderr(65536)); err.flush(); got = True
        if ch.exit_status_ready() and not ch.recv_ready() and not ch.recv_stderr_ready():
            break
        if not got:
            time.sleep(0.05)
    rc = ch.recv_exit_status()
    c.close()
    sys.exit(rc)


if __name__ == "__main__":
    main()
