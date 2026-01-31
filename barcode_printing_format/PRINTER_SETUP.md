# Zebra Printer Setup Guide

## Current Status
- **Printer**: Zebra GK420d
- **Connection**: USB (connected to Mac)
- **Problem**: USB printers don't have IP addresses, so Odoo can't print directly

## Solution Options

### Option 1: Use Mac Print Server (RECOMMENDED FOR MAC USERS)

Since your printer is connected to your Mac:

#### Step 1: Start the Print Server
1. Open Terminal
2. Navigate to the module directory:
   ```bash
   cd /Users/macbook/Desktop/odoo/custom_modules/barcode_printing_format
   ```
3. Start the print server:
   ```bash
   ./start_print_server.sh
   ```
   
   Or run in background (so it keeps running):
   ```bash
   nohup ./start_print_server.sh > print_server.log 2>&1 &
   ```

#### Step 2: Test the Connection
In a new terminal window:
```bash
cd /Users/macbook/Desktop/odoo/custom_modules/barcode_printing_format
./test_local_printer.sh
```

This will send a test print to your printer.

#### Step 3: Configure in Odoo
1. Go to: **Settings → Administration → Printing → Labels 5x2.5 (ZPL)**
2. **Zebra printer IP/Host**: `127.0.0.1` (or `localhost`)
3. **Port**: `9100`
4. **DPI**: `203` (or `300` if your printer supports it)
5. Click **Save**

#### Step 4: Keep Server Running
The print server must be running whenever you want to print from Odoo.

**To run in background permanently:**
```bash
# Create a launchd service (runs automatically on boot)
# Or use a simple approach: run it in a Terminal window and keep it open
```

**Or use `screen` or `tmux` to keep it running:**
```bash
screen -S zpl_server
./start_print_server.sh
# Press Ctrl+A then D to detach
# Reattach later with: screen -r zpl_server
```

---

### Option 2: Use Windows PC as Print Server

Since you have a Windows PC that already prints tickets:

#### Step 1: Connect Printer to Windows PC
1. Connect the Zebra printer to your Windows PC via USB
2. Install Zebra printer drivers on Windows (if not already installed)
3. Test print from Windows to verify it works

#### Step 2: Share Printer on Network (Windows)
1. On Windows PC:
   - Go to **Settings → Devices → Printers & scanners**
   - Find your Zebra printer
   - Right-click → **Printer properties**
   - Go to **Sharing** tab
   - Check **"Share this printer"**
   - Share name: `Zebra_GK420d`
   - Click **OK**

#### Step 3: Find Windows PC IP Address
On Windows PC, open Command Prompt and run:
```cmd
ipconfig
```
Look for **IPv4 Address** (e.g., `192.168.110.50`)

#### Step 4: Test Connection from Mac
On your Mac, test if you can reach the Windows PC:
```bash
ping 192.168.110.50
telnet 192.168.110.50 9100
```

#### Step 5: Configure in Odoo
1. Go to: **Settings → Administration → Printing → Labels 5x2.5 (ZPL)**
2. **Zebra printer IP/Host**: Enter Windows PC IP (e.g., `192.168.110.50`)
3. **Port**: `9100`
4. **DPI**: `203` (or `300` if your printer supports it)
5. Click **Save**

---

### Option 2: Create Simple Print Server on Windows (Alternative)

If sharing doesn't work, create a simple Python print server on Windows:

#### On Windows PC:
1. Install Python (if not installed)
2. Create file `zpl_server.py`:
```python
import socket
import sys

def forward_to_printer(zpl_data, printer_name="Zebra_Technologies_ZTC_GK420d"):
    """Forward ZPL data to local USB printer via CUPS/lp"""
    import subprocess
    try:
        # Use lp command to send ZPL to printer
        proc = subprocess.Popen(
            ['lp', '-d', printer_name, '-o', 'raw'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        proc.communicate(input=zpl_data)
        return proc.returncode == 0
    except Exception as e:
        print(f"Print error: {e}")
        return False

def main():
    HOST = '0.0.0.0'  # Listen on all interfaces
    PORT = 9100
    
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen(1)
        print(f"ZPL Print Server listening on port {PORT}")
        print(f"Configure Odoo to use: {socket.gethostbyname(socket.gethostname())}:{PORT}")
        
        while True:
            conn, addr = s.accept()
            print(f"Connection from {addr}")
            data = b''
            try:
                while True:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                if data:
                    success = forward_to_printer(data)
                    print(f"Print {'successful' if success else 'failed'}")
            except Exception as e:
                print(f"Error: {e}")
            finally:
                conn.close()

if __name__ == '__main__':
    main()
```

3. Run: `python zpl_server.py`
4. Note the IP address shown
5. Configure Odoo with that IP and port 9100

---

### Option 3: Connect Printer to Network (If Printer Has Ethernet)

If your Zebra GK420d has an Ethernet port:

1. Connect printer to network via Ethernet cable
2. Print configuration label from printer (usually hold feed button while powering on)
3. Look for IP address on the label
4. Or access printer web interface (usually `http://[printer-ip]`)
5. Configure static IP if needed
6. Test: `telnet [printer-ip] 9100`
7. Configure in Odoo with printer's IP

---

## Testing Connection

### From Mac Terminal:
```bash
# Test if port 9100 is open
nc -zv [IP_ADDRESS] 9100

# Send test ZPL (if connection works)
echo "^XA^FO50,50^A0N,50,50^FDTest Print^FS^XZ" | nc [IP_ADDRESS] 9100
```

### From Odoo:
1. Configure printer IP in Settings
2. Try printing a label
3. If it fails, check error message for details

---

## Troubleshooting

### "Connection refused"
- Windows firewall blocking port 9100
- Solution: Allow port 9100 in Windows Firewall

### "Connection timeout"
- Wrong IP address
- Printer/PC not on same network
- Solution: Verify IP with `ipconfig` (Windows) or `ifconfig` (Mac)

### "Printer not responding"
- Printer not powered on
- USB cable disconnected
- Solution: Check physical connections

---

## Quick Commands Reference

### Find Windows PC IP:
```cmd
ipconfig
```

### Find Mac IP:
```bash
ifconfig | grep "inet "
```

### Test port 9100:
```bash
nc -zv [IP] 9100
```

### List printers (Mac):
```bash
lpstat -p
```

### Print test file (Mac):
```bash
echo "^XA^FO50,50^A0N,50,50^FDTest^FS^XZ" > test.zpl
lp -d Zebra_Technologies_ZTC_GK420d -o raw test.zpl
```
