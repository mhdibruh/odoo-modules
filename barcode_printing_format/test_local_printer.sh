#!/bin/bash
# Test local ZPL print server connection

echo "Testing ZPL Print Server Connection..."
echo ""

# Test if server is running
if nc -zv 127.0.0.1 9100 2>&1 | grep -q "succeeded"; then
    echo "✓ Print server is running on port 9100"
    echo ""
    echo "Sending test ZPL..."
    TEST_ZPL="^XA^FO50,50^A0N,50,50^FDTest Print^FS^XZ"
    echo "$TEST_ZPL" | nc -w 2 127.0.0.1 9100
    
    if [ $? -eq 0 ]; then
        echo "✓ Test ZPL sent successfully!"
        echo "  Check your printer - it should print a test label."
    else
        echo "✗ Failed to send ZPL"
    fi
else
    echo "✗ Print server is NOT running on port 9100"
    echo ""
    echo "To start the server, run:"
    echo "  ./start_print_server.sh"
    echo ""
    echo "Or in background:"
    echo "  nohup ./start_print_server.sh > print_server.log 2>&1 &"
fi
