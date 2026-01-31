#!/usr/bin/env python3
"""
ZPL Print Server for Mac
Listens on port 9100 and forwards ZPL data to USB-connected Zebra printer
"""
import socket
import subprocess
import sys
import signal

# Printer name (get from: lpstat -p)
PRINTER_NAME = "Zebra_Technologies_ZTC_GK420d"
HOST = '127.0.0.1'  # localhost - only accessible from this Mac
PORT = 9100

def forward_to_printer(zpl_data):
    """Forward ZPL data to local USB printer via CUPS/lp command"""
    try:
        # Use lp command to send ZPL to printer
        # -d: destination printer
        # -o raw: send raw data (ZPL) without processing
        proc = subprocess.Popen(
            ['lp', '-d', PRINTER_NAME, '-o', 'raw'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        stdout, stderr = proc.communicate(input=zpl_data)
        
        if proc.returncode == 0:
            return True, "Print job sent successfully"
        else:
            error_msg = stderr.decode('utf-8', errors='ignore') if stderr else "Unknown error"
            return False, f"Print failed: {error_msg}"
    except FileNotFoundError:
        return False, "lp command not found. Make sure CUPS is installed."
    except Exception as e:
        return False, f"Error: {str(e)}"

def main():
    # Check if printer exists
    try:
        result = subprocess.run(
            ['lpstat', '-p', PRINTER_NAME],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print(f"⚠️  Warning: Printer '{PRINTER_NAME}' not found.")
            print(f"   Available printers:")
            subprocess.run(['lpstat', '-p'])
            print(f"\n   Please update PRINTER_NAME in the script or check printer connection.")
            sys.exit(1)
    except FileNotFoundError:
        print("⚠️  Warning: lpstat command not found. Continuing anyway...")

    # Create socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        s.bind((HOST, PORT))
        s.listen(5)
        print("=" * 60)
        print("ZPL Print Server for Mac")
        print("=" * 60)
        print(f"Printer: {PRINTER_NAME}")
        print(f"Listening on: {HOST}:{PORT}")
        print(f"\nConfigure Odoo with:")
        print(f"  IP/Host: {HOST} (or 'localhost')")
        print(f"  Port: {PORT}")
        print(f"\nPress Ctrl+C to stop the server")
        print("=" * 60)
        print("")
        
        while True:
            conn, addr = s.accept()
            print(f"📨 Connection from {addr[0]}:{addr[1]}")
            
            data = b''
            try:
                # Receive all data
                conn.settimeout(5)  # 5 second timeout per chunk
                while True:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                    # If we got less than 4096 bytes, likely end of transmission
                    if len(chunk) < 4096:
                        break
                
                if data:
                    print(f"   Received {len(data)} bytes of ZPL data")
                    success, message = forward_to_printer(data)
                    
                    if success:
                        print(f"   ✓ {message}")
                    else:
                        print(f"   ✗ {message}")
                else:
                    print("   ⚠️  No data received")
                    
            except socket.timeout:
                print("   ⚠️  Connection timeout")
            except Exception as e:
                print(f"   ✗ Error: {str(e)}")
            finally:
                conn.close()
                print("")
                
    except KeyboardInterrupt:
        print("\n\n🛑 Server stopped by user")
    except OSError as e:
        if e.errno == 48:  # Address already in use
            print(f"✗ Error: Port {PORT} is already in use.")
            print(f"  Another process might be using this port.")
            print(f"  Try: lsof -i :{PORT}")
        else:
            print(f"✗ Error: {str(e)}")
        sys.exit(1)
    finally:
        s.close()

if __name__ == '__main__':
    main()
