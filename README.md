# Comtrend ES-7226 (Jio RMDU) — Generic Managed Switch & OpenWrt RPi Guide

A complete, beginner-friendly guide and automation script to debloat a **Comtrend ES-7226** (or Jio RMDU `JRDU4311` / `JRDU4301`) into a clean, **generic 8-port Gigabit managed switch**, and optionally use it with a **Raspberry Pi / Banana Pi running OpenWrt** in a **Router-on-a-Stick** setup (**Port 8 = WAN**, **Port 7 = RPi**, **Ports 1–6 = LAN**).

---

## Table of Contents
1. [What This Guide Does](#1-what-this-guide-does)
2. [Hardware & Default Info](#2-hardware--default-info)
3. [Step 1: Debloat & Convert the Switch (3 Options)](#3-step-1-debloat--convert-the-switch-3-options)
   - [Option A: Automated via SSH (No Disassembly / No UART)](#option-a-automated-via-ssh-no-disassembly--no-uart)
   - [Option B: Automated via UART Serial (38400 Baud)](#option-b-automated-via-uart-serial-38400-baud)
   - [Option C: Manual via WebUI](#option-c-manual-via-webui)
4. [Step 2: Use as a Normal Flat Switch (Optional)](#4-step-2-use-as-a-normal-flat-switch-optional)
5. [Step 3: Raspberry Pi / BPi OpenWrt Router-on-a-Stick Setup](#5-step-3-raspberry-pi--bpi-openwrt-router-on-a-stick-setup)
   - [Physical Wiring](#physical-wiring)
   - [IP Addressing Plan](#ip-addressing-plan)
   - [Switch WebUI Settings](#switch-webui-settings)
   - [OpenWrt Settings (LuCI GUI)](#openwrt-settings-luci-gui)
   - [OpenWrt Settings (CLI / SSH)](#openwrt-settings-cli--ssh)
6. [All Managed Switch Features Available](#6-all-managed-switch-features-available)
7. [Troubleshooting & FAQ](#7-troubleshooting--faq)

---

## 1. What This Guide Does

Out of the box, ISP-provisioned Comtrend ES-7226 switches have restrictions that prevent normal home/lab use:
- **Port Isolation (`ISO`)**: Ports 1–6 cannot talk to each other (only to uplink Ports 7–8).
- **Carrier VLANs (`960`, `1015`, `1022`)**: Management WebUI (`192.168.33.1`) is hidden behind tagged VLAN `960` on Ports 7–8.
- **DHCP Snooping**: Enabled with only Port 8 trusted, which blocks DHCP from any router plugged into Ports 1–7.
- **ISP Phone-Home**: TR-069 (`cwmpClient` -> `acs.oss.jio.com`) and MQTT telemetry (`data_collect`) are enabled.
- **Factory Reset**: Resets `admin` password back to `JRDU4311<mac>` and re-enables Jio VLANs/isolation.

This guide and [`convert_es7226.py`](convert_es7226.py) fix **all** of those permanently—including the `DEF_*` factory-reset defaults, so even after a WebUI reset the switch stays clean with `admin` / `admin` and DHCP client enabled.

---

## 2. Hardware & Default Info

- **Model**: Comtrend ES-7226 (non-PoE) / JRDU4311 (PoE variant)
- **CPU / SoC**: Realtek `RTL8197F-VG` (MIPS 24Kc)
- **Switch Chip**: Realtek `RTL8370B` (8x 1 Gbps ports)
- **Default Management IP**: `192.168.33.1/24` (on VLAN `960` tagged on Ports 7–8)
- **UART Serial Settings**: `38400` baud, `8N1` *(not 115200!)*
- **Default Credentials**:
  - **WebUI / SSH (`admin`)**: `admin` (or `JRDU4311<lowercase_mac_without_colons>` on some factory units)
  - **UART / SSH (`root`)**: `YG*vd2!C2DL=LYXn3ni@`

---

## 3. Step 1: Debloat & Convert the Switch (3 Options)

### Option A: Automated via SSH (No Disassembly / No UART)

SSH (`dropbear`) is already running on the switch by default.

1. **Connect your PC to Port 7 or Port 8** of the switch with an Ethernet cable.
2. **Set VLAN `960` and IP `192.168.33.2/24` on your PC:**
   - **Windows 10/11**:
     1. Open **Device Manager** → **Network adapters** → right-click your Ethernet adapter → **Properties** → **Advanced**.
     2. Find **VLAN ID** (or *Packet Priority & VLAN* / *VLAN*) and set it to **`960`**.
     3. Open **Control Panel → Network and Sharing Center → Change adapter settings** → right-click Ethernet → **Properties** → **IPv4** → set IP **`192.168.33.2`**, Subnet Mask **`255.255.255.0`**.
   - **Linux**:
     ```bash
     sudo ip link add link eth0 name eth0.960 type vlan id 960
     sudo ip addr add 192.168.33.2/24 dev eth0.960
     sudo ip link set eth0.960 up
     ```
3. **Run the conversion script:**
   - On Windows, install [PuTTY](https://www.putty.org/) (so `plink` is available) or `pip install paramiko`.
   - On Linux, install `sshpass` (`sudo apt install sshpass`) or `pip install paramiko`.
   ```bash
   python convert_es7226.py --ssh 192.168.33.1 --user admin --password admin
   ```
   *(If your factory unit uses the MAC-derived password, pass `--password JRDU4311aabbccddeeff` or `--user root --password 'YG*vd2!C2DL=LYXn3ni@'`.)*
4. **Restore your PC network settings:**
   - **Windows**: Set VLAN ID back to `0` / *Disabled* and IPv4 back to **Obtain an IP address automatically (DHCP)**.
   - **Linux**: `sudo ip link delete eth0.960`

---

### Option B: Automated via UART Serial (38400 Baud)

1. Connect a **3.3V USB-to-UART** adapter (`TX` -> `RX`, `RX` -> `TX`, `GND` -> `GND`; **do NOT connect VCC**).
2. Install `pyserial`:
   ```bash
   pip install pyserial
   ```
3. Run the script (replace `COM9` on Windows or `/dev/ttyUSB0` on Linux):
   ```bash
   python convert_es7226.py --uart COM9
   ```

---

### Option C: Manual via WebUI

If you prefer clicking in the WebUI (`http://192.168.33.1/` via Port 7/8 with VLAN `960` tagged):
1. **802.1Q VLAN** (`8021q_vlan.htm`): Uncheck **Enable 802.1Q VLAN** → **Save & Apply**.
2. **Port Isolation** (`isolation.htm`): Disable Port Isolation → **Save & Apply**.
3. **DHCP Snooping** (`dhcpsnooping.htm`): Disable DHCP Snooping → **Save & Apply**.
4. **TR-069** (`tr069config.htm`) & **MQTT** (`mqttConfig.htm`): Disable both → **Save & Apply**.
5. **LAN IP** (`tcpiplan.htm`): Set **DHCP** to **Client** (or **Disabled** with a static IP in your router's subnet) → **Save & Apply**.
6. **Password** (`password.htm`): Change `admin` password to `admin`.

*(Note: WebUI changes update active settings only. Running `convert_es7226.py` via Option A or B also updates the `DEF_*` factory-reset defaults.)*

---

## 4. Step 2: Use as a Normal Flat Switch (Optional)

If you just want a regular 8-port Gigabit switch connected to an existing router:
- Plug **any port (1–8)** into a LAN port on your router.
- Plug your PCs/APs into any of the remaining ports.
- Find the switch's DHCP IP from your router's DHCP lease table and open `http://<switch-ip>/` to manage it.

---

## 5. Step 3: Raspberry Pi / BPi OpenWrt Router-on-a-Stick Setup

Use this if your **Raspberry Pi / Banana Pi** has only **1 Ethernet port** and you want the switch to split **WAN** and **LAN** using 802.1Q VLANs.

### Physical Wiring

| Switch Port | Connected To | Role | Traffic Type |
| :--- | :--- | :--- | :--- |
| **Port 8** | ISP ONT / Modem | **WAN** | Untagged (`VLAN 10`) |
| **Port 7** | Raspberry Pi (`eth0`) | **Trunk Uplink** | Tagged (`VLAN 1` + `VLAN 10`) |
| **Ports 1–6** | PCs, APs, LAN devices | **LAN** | Untagged (`VLAN 1`) |

### IP Addressing Plan

| Device | Interface | IP Address | Subnet Mask | Gateway | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **RPi OpenWrt (LAN)** | `br-lan` (`eth0.1`) | `192.168.1.1` | `255.255.255.0` | — | Runs DHCP server (`192.168.1.100–249`) |
| **RPi OpenWrt (WAN)** | `eth0.10` | ISP PPPoE / DHCP | — | ISP | Handles NAT & Firewall |
| **Comtrend ES-7226** | `br0` (`VLAN 1`) | `192.168.1.2` *(or DHCP)* | `255.255.255.0` | `192.168.1.1` | WebUI at `http://192.168.1.2` |
| **LAN Clients (Ports 1–6)** | — | `192.168.1.x` (DHCP) | `255.255.255.0` | `192.168.1.1` | Automatic via OpenWrt DHCP |

### Switch WebUI Settings

1. Open the switch WebUI (`http://<switch-ip>/`).
2. Go to **802.1Q VLAN** (`8021q_vlan.htm`):
   - **Enable 802.1Q VLAN**: Checked (`✓`)
   - **Management VLAN ID**: `1`
   - Configure the table:
     - **Ports 1–6**: Type = **`access`**, VLAN List = **`1`**
     - **Port 7**: Type = **`trunk`**, VLAN List = **`1, 10`**
     - **Port 8**: Type = **`access`**, VLAN List = **`10`**
   - Click **Save & Apply**.
   *(On this switch, `trunk` tags all VLANs in the list—so Port 7 sends/receives both VLAN `1` and VLAN `10` tagged.)*
3. Confirm **Port Isolation** (`isolation.htm`) is **Disabled**.
4. Confirm **DHCP Snooping** (`dhcpsnooping.htm`) is **Disabled**.
5. Under **LAN** (`tcpiplan.htm`), set **DHCP** to **Client** (or **Disabled** with Static IP `192.168.1.2`, Subnet `255.255.255.0`, Gateway `192.168.1.1`).

### OpenWrt Settings (LuCI GUI)

1. Go to **Network → Interfaces → Devices** tab.
2. Click **Add device configuration...**:
   - **Device type**: `VLAN (802.1q)`
   - **Base device**: `eth0`
   - **VLAN ID**: `1` (creates `eth0.1`) → **Save**.
3. Click **Add device configuration...** again:
   - **Device type**: `VLAN (802.1q)`
   - **Base device**: `eth0`
   - **VLAN ID**: `10` (creates `eth0.10`) → **Save**.
4. Still on **Devices**, click **Configure** on **`br-lan`**:
   - Change **Bridge ports** from `eth0` to **`eth0.1`** → **Save**.
5. On the **Interfaces** tab:
   - **`lan`**: Keep **Static address** (`192.168.1.1/24`), DHCP Server enabled, Firewall zone **`lan`**.
   - **`wan`** (or `wan4`): Set **Device** to **`eth0.10`**, **Protocol** to **PPPoE** (or **DHCP client**), Firewall zone **`wan`**.
6. Click the dropdown next to **Save & Apply** and select **Apply unchecked** (if switching cables right now), then plug RPi into **Port 7**, ISP ONT into **Port 8**, and your PC into **Ports 1–6**.

### OpenWrt Settings (CLI / SSH)

```sh
# 1. Create 802.1Q VLAN devices eth0.1 (LAN) and eth0.10 (WAN)
uci add network device
uci set network.@device[-1].type='8021q'
uci set network.@device[-1].ifname='eth0'
uci set network.@device[-1].vid='1'
uci set network.@device[-1].name='eth0.1'

uci add network device
uci set network.@device[-1].type='8021q'
uci set network.@device[-1].ifname='eth0'
uci set network.@device[-1].vid='10'
uci set network.@device[-1].name='eth0.10'

# 2. Point br-lan to eth0.1 (adjust @device[0] if br-lan is at another index)
uci set network.@device[0].ports='eth0.1'

# 3. Set lan IP and wan device
uci set network.lan.ipaddr='192.168.1.1'
uci set network.lan.netmask='255.255.255.0'
uci set network.wan.device='eth0.10'

# 4. Commit and restart network
uci commit network
/etc/init.d/network restart
```

---

## 6. All Managed Switch Features Available

You can access any of these built-in features directly at `http://<switch-ip>/<page>.htm`:

| Feature | WebUI Page |
| :--- | :--- |
| 802.1Q VLANs | `8021q_vlan.htm` |
| Link Aggregation / Port Trunking | `trunking.htm` |
| Port Isolation | `isolation.htm` |
| DHCP Snooping | `dhcpsnooping.htm` |
| IGMP Snooping | `igmp.htm` |
| Loop Detection | `loop.htm` |
| Storm Control | `storm.htm` |
| Port Rate Limiting | `rate.htm` |
| Hardware QoS | `qos.htm` |
| Port Mirroring | `mirror.htm` |
| Static MAC Binding / MAC Table | `macbind.htm`, `maclist.htm` |
| Cable Diagnostics (VCT / RTCT) | `rtct.htm` |
| Port Link Speed & Traffic Stats | `link.htm`, `stats.htm`, `status.htm` |
| SNMP / NTP / Syslog / Config Backup | `snmp.htm`, `ntp.htm`, `syslog.htm`, `saveconf.htm` |

---

## 7. Troubleshooting & FAQ

- **PC can ping `192.168.1.1` with a manual IP, but doesn't get a DHCP IP:**
  - Make sure **DHCP Snooping** is **Disabled** on the switch (`dhcpsnooping.htm` or `DHCP_SNOOPING_ENABLED=0`). By default, Jio firmware enables DHCP Snooping with only Port 8 trusted, which drops DHCP replies from OpenWrt on Port 7.
- **OpenWrt reverted `br-lan` back to `eth0`:**
  - LuCI rolls back changes if it loses connection for 90 seconds. Use **Save & Apply → Apply unchecked** or apply via SSH/CLI.
- **Warning about NAND backups:**
  - Never run `dd` or `md5sum` on `/dev/mtd0` (or raw `/dev/mtd*` devices) on this switch—it triggers a kernel panic in `rtkn_ecc_read_page`. Back up `/hw_setting/hw.bin` and `flash all` instead.
