#!/usr/bin/env python3
"""
Comtrend ES-7226 / Jio RMDU -> Generic Managed Switch Converter (via SSH or UART)

No UART soldering required if SSH is enabled on the switch:
  - Factory unit: connect PC to Port 7 or Port 8 with VLAN 960 tagged (IP 192.168.33.2/24)
    and target 192.168.33.1.
  - Already on LAN: target the switch's LAN IP directly.

Usage:
    # Over SSH (no UART needed; uses plink on Windows or sshpass/ssh on Linux)
    python convert_es7226.py --ssh 192.168.33.1 --user admin --password admin

    # Over UART (38400 baud)
    python convert_es7226.py --uart COM9
"""

import argparse
import shutil
import subprocess
import sys
import time


COMMANDS = [
    # 1. Backup original hw.bin
    "cp /hw_setting/hw.bin /hw_setting/hw.bin.orig",
    "cp /hw_setting/hw.bin /var/tmp/data/hw.bin.orig",
    # 2. Set active and factory-default admin password
    "flash set USER_PASSWORD {new_pass}",
    "flash set DEF_USER_PASSWORD {new_pass}",
    # 3. Disable Jio TR-069 / CWMP and MQTT telemetry
    "flash set CWMP_ENABLED 0",
    "flash set DEF_CWMP_ENABLED 0",
    "flash set CWMP_INFORM_ENABLE 0",
    "flash set DEF_CWMP_INFORM_ENABLE 0",
    "flash set MQTT_ENABLE 0",
    "flash set DEF_MQTT_ENABLE 0",
    # 4. Disable TI PoE MCU recovery check (for non-PWR ES-7226)
    "flash set DISABLE_MCU_RECOVERY 1",
    "flash set DEF_DISABLE_MCU_RECOVERY 1",
    # 5. Disable Port Isolation (allow all ports 1-8 to communicate)
    "flash set ISOLATION_CFG 0",
    "flash set DEF_ISOLATION_CFG 0",
    "flash set PORT_ISOLATION_MASK_GROUP1 255",
    "flash set DEF_PORT_ISOLATION_MASK_GROUP1 255",
    # 6. Disable DHCP Snooping (so DHCP works on all ports)
    "flash set DHCP_SNOOPING_ENABLED 0",
    "flash set DEF_DHCP_SNOOPING_ENABLED 0",
    # 7. Flat switch & DHCP client defaults
    "flash set VLAN_ENABLED 0",
    "flash set DEF_VLAN_ENABLED 0",
    "flash set DHCP 1",
    "flash set DEF_DHCP 1",
    # 8. Save generic backup and flush to NAND
    "cp /hw_setting/hw.bin /hw_setting/hw.bin.generic",
    "cp /hw_setting/hw.bin /var/tmp/data/hw.bin.generic",
    "sync",
]

VERIFY_CMDS = [
    "flash get USER_PASSWORD",
    "flash get DEF_USER_PASSWORD",
    "flash get VLAN_ENABLED",
    "flash get DEF_VLAN_ENABLED",
    "flash get DHCP",
    "flash get DEF_DHCP",
    "flash get ISOLATION_CFG",
    "flash get DEF_ISOLATION_CFG",
    "flash get DHCP_SNOOPING_ENABLED",
    "flash get CWMP_ENABLED",
    "flash get CWMP_INFORM_ENABLE",
    "flash get MQTT_ENABLE",
    "flash get DISABLE_MCU_RECOVERY",
]


def run_ssh_batch(host: str, user: str, password: str, cmds: list[str]) -> str:
    """Execute a shell command list over SSH using plink, sshpass, or paramiko."""
    joined = "; ".join(cmds)

    if shutil.which("plink"):
        # Accept host key on first connect if needed, then run batch
        proc = subprocess.run(
            ["plink", "-pw", password, f"{user}@{host}", joined],
            input="y\n",
            text=True,
            capture_output=True,
            timeout=60,
        )
        if proc.returncode != 0 and proc.stderr:
            print(f"[!] plink stderr: {proc.stderr.strip()}", file=sys.stderr)
        return proc.stdout

    if shutil.which("sshpass"):
        proc = subprocess.run(
            [
                "sshpass", "-p", password,
                "ssh", "-o", "StrictHostKeyChecking=no",
                f"{user}@{host}", joined,
            ],
            text=True,
            capture_output=True,
            timeout=60,
        )
        if proc.returncode != 0 and proc.stderr:
            print(f"[!] ssh stderr: {proc.stderr.strip()}", file=sys.stderr)
        return proc.stdout

    try:
        import paramiko  # type: ignore
    except ImportError:
        raise RuntimeError(
            "No SSH client found. Install PuTTY (plink), sshpass, or `pip install paramiko`."
        )

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(host, username=user, password=password, timeout=15)
    _, stdout, stderr = client.exec_command(joined)
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    client.close()
    if err:
        print(f"[!] ssh stderr: {err.strip()}", file=sys.stderr)
    return out


def send_paced(ser, text: str, chunk_size: int = 16, delay: float = 0.025) -> None:
    data = text.encode("utf-8")
    for i in range(0, len(data), chunk_size):
        ser.write(data[i : i + chunk_size])
        ser.flush()
        time.sleep(delay)


def run_uart_cmd(ser, cmd: str, wait: float = 0.6) -> str:
    ser.reset_input_buffer()
    send_paced(ser, cmd.strip() + "\r\n")
    time.sleep(wait)
    out = b""
    deadline = time.time() + 3.0
    while time.time() < deadline:
        n = ser.in_waiting
        if n:
            out += ser.read(n)
            time.sleep(0.15)
        else:
            if out:
                break
            time.sleep(0.1)
    return out.decode("utf-8", errors="replace")


def run_via_uart(port: str, baud: int, cmds: list[str], verify_cmds: list[str], reboot: bool) -> None:
    import serial  # type: ignore

    print(f"[*] Connecting to {port} at {baud} baud...")
    ser = serial.Serial(port, baud, timeout=0.2)
    time.sleep(0.2)
    send_paced(ser, "\r\n")
    time.sleep(0.4)
    buf = ser.read(ser.in_waiting).decode("utf-8", errors="replace")
    if "login:" in buf.lower():
        send_paced(ser, "root\r\n")
        time.sleep(0.4)
        send_paced(ser, "YG*vd2!C2DL=LYXn3ni@\r\n")
        time.sleep(0.6)
        ser.read(ser.in_waiting)

    for cmd in cmds:
        print(f"[>] {cmd}")
        run_uart_cmd(ser, cmd, wait=0.6)

    print("\n[*] Verifying applied settings:")
    for cmd in verify_cmds:
        res = run_uart_cmd(ser, cmd, wait=0.4).strip().splitlines()
        if res:
            print("   ", res[-1])

    if reboot:
        print("\n[*] Rebooting switch...")
        run_uart_cmd(ser, "reboot", wait=0.5)
    ser.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert Comtrend ES-7226 to a generic managed switch via SSH or UART."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--ssh", metavar="HOST", help="Switch IP address (e.g. 192.168.33.1)")
    group.add_argument("--uart", metavar="PORT", help="Serial port (e.g. COM9 or /dev/ttyUSB0)")
    parser.add_argument("--user", default="admin", help="SSH username (default: admin)")
    parser.add_argument("--password", default="admin", help="Current SSH password (default: admin)")
    parser.add_argument("--new-password", default="admin", help="New active & default admin password (default: admin)")
    parser.add_argument("--baud", type=int, default=38400, help="UART baud rate (default: 38400)")
    parser.add_argument("--no-reboot", action="store_true", help="Do not reboot automatically after applying")
    args = parser.parse_args()

    cmds = [c.format(new_pass=args.new_password) for c in COMMANDS]

    if args.ssh:
        print(f"[*] Connecting via SSH to {args.user}@{args.ssh}...")
        run_ssh_batch(args.ssh, args.user, args.password, cmds)
        print("[*] Configuration commands applied. Verifying...")
        out = run_ssh_batch(args.ssh, args.user, args.password, VERIFY_CMDS)
        for line in out.strip().splitlines():
            print("   ", line)
        if not args.no_reboot:
            print("\n[*] Rebooting switch...")
            try:
                run_ssh_batch(args.ssh, args.user, args.password, ["reboot"])
            except Exception:
                pass
    else:
        run_via_uart(args.uart, args.baud, cmds, VERIFY_CMDS, not args.no_reboot)

    print("\n[*] Done!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
