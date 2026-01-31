#!/bin/bash
# Start ZPL Print Server for Mac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/zpl_print_server.py"

echo "Starting ZPL Print Server..."
echo ""

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "✗ Error: python3 not found. Please install Python 3."
    exit 1
fi

# Check if printer is connected
if ! lpstat -p 2>/dev/null | grep -i zebra > /dev/null; then
    echo "⚠️  Warning: No Zebra printer found."
    echo "   Make sure your printer is connected and powered on."
    echo ""
    echo "Available printers:"
    lpstat -p 2>/dev/null || echo "   (No printers found)"
    echo ""
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Run the Python server
cd "$SCRIPT_DIR"
python3 "$PYTHON_SCRIPT"
