# Comtrend ES-7226 Generic Managed Switch & Raspberry Pi OpenWrt Guide

This guide covers:
1. Debloating a stock Comtrend ES-7226 / Jio RMDU into a **generic managed switch** (with persistent `admin` password and clean factory-reset defaults).
2. Configuring it as a **Router-on-a-Stick** switch with a **Raspberry Pi running OpenWrt** (**Port 8 = WAN**, **Port 7 = RPi**, **Ports 1–6 = LAN**).

---

## Part 1: Convert a New Switch to Generic Managed Switch (SSH or UART)

### Option A: Over SSH (No UART / No Disassembly Required)
SSH (`dropbear`) is running by default on the ES-7226:

1. **On a factory-fresh switch** (`192.168.33.1` is on **VLAN 960 tagged** on **Ports 7 & 8**):
   - Plug your PC into **Port 7** or **Port 8** of the switch.
   - Configure your PC's Ethernet adapter with **VLAN ID `960`** and static IP **`192.168.33.2/24`**.
   - *(On Linux: `sudo ip link add link eth0 name eth0.960 type vlan id 960 && sudo ip addr add 192.168.33.2/24 dev eth0.960 && sudo ip link set eth0.960 up`)*
   - *(On Windows: Device Manager → Network Adapter → Advanced → VLAN ID = `960`, and set static IP `192.168.33.2`, mask `255.255.255.0`.)*
2. Run [`convert_es7226.py`](convert_es7226.py) over SSH (requires `plink` on Windows, or `sshpass`/`paramiko` on Linux):
   ```powershell
   python convert_es7226.py --ssh 192.168.33.1 --user admin --password admin
   ```
   *(If the unit has the factory MAC-derived `admin` password `JRDU4311<lowercase_mac_no_colons>` or `root` password `YG*vd2!C2DL=LYXn3ni@`, pass that with `--user` / `--password`.)*
3. After the switch reboots, remove VLAN `960` / static IP from your PC and set it back to DHCP.

### Option B: Over UART (38400 Baud)
If you prefer serial console (`38400` baud, `8N1`, `pip install pyserial`):
```powershell
python convert_es7226.py --uart COM9
```

What the script does:
- Backs up `/hw_setting/hw.bin` to `/hw_setting/hw.bin.orig` and `/var/tmp/data/hw.bin.orig`.
- Sets both active and default WebUI/SSH `admin` password to `admin`.
- Disables Jio TR-069 (`CWMP_ENABLED=0`, `CWMP_INFORM_ENABLE=0`) and MQTT telemetry (`MQTT_ENABLE=0`).
- Disables unused TI PoE MCU recovery (`DISABLE_MCU_RECOVERY=1`).
- Disables Port Isolation (`ISOLATION_CFG=0`, `PORT_ISOLATION_MASK_GROUP1=255`).
- Disables DHCP Snooping (`DHCP_SNOOPING_ENABLED=0`).
- Sets flat switch (`VLAN_ENABLED=0`) and DHCP client (`DHCP=1`) as both active and `DEF_*` factory-reset defaults.
- Saves `/hw_setting/hw.bin.generic` and reboots.

---

## Part 2: Physical Wiring (Raspberry Pi OpenWrt Setup)

| Switch Port | Connected To | Role | Traffic Type |
| :--- | :--- | :--- | :--- |
| **Port 8** | ISP ONT / Modem | **WAN** | Untagged (`VLAN 10`) |
| **Port 7** | Raspberry Pi (`eth0`) | **Trunk Uplink** | Tagged (`VLAN 1` + `VLAN 10`) |
| **Ports 1–6** | PCs, APs, LAN devices | **LAN** | Untagged (`VLAN 1`) |

---

## Part 3: IP Addressing Plan

| Device | Interface | IP Address | Subnet Mask | Gateway | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **RPi OpenWrt (LAN)** | `br-lan` (`eth0.1`) | `192.168.1.1` | `255.255.255.0` | — | Runs DHCP server (`192.168.1.100–249`) |
| **RPi OpenWrt (WAN)** | `eth0.10` | ISP PPPoE / DHCP | — | ISP | Handles NAT & Firewall |
| **Comtrend ES-7226** | `br0` (VLAN 1) | `192.168.1.2` *(or DHCP)* | `255.255.255.0` | `192.168.1.1` | WebUI at `http://192.168.1.2` |
| **LAN Clients (Ports 1–6)** | — | `192.168.1.x` (DHCP) | `255.255.255.0` | `192.168.1.1` | Automatic via OpenWrt DHCP |

---

## Part 4: Switch WebUI Settings (Comtrend ES-7226)

1. **802.1Q VLAN** (`8021q_vlan.htm`):
   - **Enable 802.1Q VLAN**: Checked (`✓`)
   - **Management VLAN ID**: `1`
   - Port table:
     - **Ports 1–6**: Type = `access`, VLAN List = `1`
     - **Port 7**: Type = `trunk`, VLAN List = `1, 10`
     - **Port 8**: Type = `access`, VLAN List = `10`
   - Click **Save & Apply**.
2. **Port Isolation** (`isolation.htm`): **Disabled**.
3. **DHCP Snooping** (`dhcpsnooping.htm`): **Disabled**.
4. **LAN / Management IP** (`tcpiplan.htm`):
   - Set **DHCP** to **Client** (or **Disabled** with Static IP `192.168.1.2`, Mask `255.255.255.0`, Gateway `192.168.1.1`).
5. **NTP** (`ntp.htm`): Set server to `in.pool.ntp.org` (or `pool.ntp.org`).

---

## Part 5: Raspberry Pi OpenWrt Settings

### Option A: Using LuCI Web Interface
1. Go to **Network → Interfaces → Devices** tab.
2. Click **Add device configuration...**:
   - **Device type**: `VLAN (802.1q)`
   - **Base device**: `eth0`
   - **VLAN ID**: `1` (creates `eth0.1`) → **Save**.
3. Click **Add device configuration...** again:
   - **Device type**: `VLAN (802.1q)`
   - **Base device**: `eth0`
   - **VLAN ID**: `10` (creates `eth0.10`) → **Save**.
4. On the **Devices** tab, click **Configure** on **`br-lan`**:
   - Change **Bridge ports** from `eth0` to **`eth0.1`** → **Save**.
5. On the **Interfaces** tab:
   - **`lan`**: Keep **Protocol: Static address** (`192.168.1.1/24`), DHCP Server enabled, Firewall zone **`lan`**.
   - **`wan`** (or `wan4`): Set **Device** to **`eth0.10`**, **Protocol** to **PPPoE** (with your ISP credentials) or **DHCP client**, Firewall zone **`wan`**.
6. Click **Save & Apply** (use **Apply unchecked** if switching cables right after).

### Option B: Using OpenWrt CLI (SSH to RPi)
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

# 2. Point br-lan to eth0.1 (find the br-lan device section, usually @device[0])
uci set network.@device[0].ports='eth0.1'

# 3. Ensure lan is 192.168.1.1/24 and wan uses eth0.10
uci set network.lan.ipaddr='192.168.1.1'
uci set network.lan.netmask='255.255.255.0'
uci set network.wan.device='eth0.10'

# 4. Commit and restart networking
uci commit network
/etc/init.d/network restart
```
