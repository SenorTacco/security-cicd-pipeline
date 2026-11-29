# Semgrep kural testi: semgrep --test --config semgrep/custom/ semgrep/tests/
import os
import subprocess


def unsafe(host, cmd):
    # ruleid: custom-os-popen-injection
    os.popen("ping -c 1 " + host)
    # ruleid: custom-os-popen-injection
    subprocess.os.popen("ping -c 1 " + host)
    # ruleid: custom-os-popen-injection
    subprocess.getoutput("ping -c 1 " + host)
    # ruleid: custom-os-system-injection
    os.system("ping -c 1 " + host)
    # ruleid: custom-subprocess-shell-true
    subprocess.run(cmd, shell=True)
    # ruleid: custom-subprocess-shell-true
    subprocess.check_output(cmd, shell=True)


def safe(host):
    # ok: custom-subprocess-shell-true, custom-os-popen-injection, custom-os-system-injection
    subprocess.run(["ping", "-c", "1", host], capture_output=True, check=False)
    # ok: custom-subprocess-shell-true
    subprocess.run(["ls"], shell=False)
