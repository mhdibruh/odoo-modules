# Quick Start Guide - Mac Print Server

## ✅ Setup Complete!

Your Mac is ready to use the Zebra printer with Odoo.

## 🚀 3 Simple Steps

### Step 1: Start the Print Server

Open Terminal and run:
```bash
cd /Users/macbook/Desktop/odoo/custom_modules/barcode_printing_format
./start_print_server.sh
```

**Keep this terminal window open!** The server must be running to print.

**To run in background instead:**
```bash
nohup ./start_print_server.sh > print_server.log 2>&1 &
```

### Step 2: Test the Connection

In a new Terminal window:
```bash
cd /Users/macbook/Desktop/odoo/custom_modules/barcode_printing_format
./test_local_printer.sh
```

You should see a test label print from your printer.

### Step 3: Configure Odoo

1. Open Odoo
2. Go to: **Settings → Administration → Printing → Labels 5x2.5 (ZPL)**
3. Enter:
   - **Zebra printer IP/Host**: `127.0.0.1`
   - **Port**: `9100`
   - **DPI**: `203`
4. Click **Save**

## 🖨️ Print from Odoo

Now when you print labels from Odoo, they will be sent to your Zebra printer!

## ⚠️ Important Notes

- **The print server must be running** whenever you want to print
- If you close the terminal, the server stops
- To keep it running, use `nohup` or `screen` (see PRINTER_SETUP.md)

## 🔧 Troubleshooting

### Server won't start?
- Check if port 9100 is in use: `lsof -i :9100`
- Make sure printer is connected: `lpstat -p`

### Printer not printing?
- Check if server is running: `./test_local_printer.sh`
- Check printer is powered on and has paper
- Check printer queue: `lpq`

### Need to stop the server?
- If running in foreground: Press `Ctrl+C`
- If running in background: `pkill -f zpl_print_server.py`

## 📝 Files Created

- `zpl_print_server.py` - The print server script
- `start_print_server.sh` - Easy launcher
- `test_local_printer.sh` - Connection tester
- `PRINTER_SETUP.md` - Detailed setup guide
