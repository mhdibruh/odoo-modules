#!/usr/bin/env python3
"""
Test script for Labelary API ZPL to PDF conversion.
This helps debug the correct API endpoint format.
"""

import urllib.request
import urllib.error

# Sample ZPL code (one label from your module)
test_zpl = """^XA
^CI28
^PW400
^LL200
^LH0,0
^FO20,16^A0N,18,18^FB360,1,0,L^FD[3218479302] i7 9700^FS
^FO20,38^A0N,14,14^FDEAN:^FS
^FO55,54^BY2,2,28^BCN,28,Y,N,N^FD3218479302^FS
^FO20,100^A0N,14,14^FDSN:^FS
^FO121,116^BY2,2,44^BCN,44,Y,N,N^FD1234^FS
^XZ"""

def test_labelary_api():
    """Test different Labelary API endpoint formats."""
    
    # Test parameters
    dpi = 203
    dpmm = int(round(dpi / 25.4))  # 8 dpmm for 203 dpi
    width_mm = 50
    height_mm = 25
    width_inches = round(width_mm / 25.4, 2)  # ~1.97 inches
    height_inches = round(height_mm / 25.4, 2)  # ~0.98 inches
    
    print(f"Test parameters:")
    print(f"  DPI: {dpi}")
    print(f"  Dots per mm: {dpmm}")
    print(f"  Label size: {width_mm}mm x {height_mm}mm ({width_inches}\" x {height_inches}\")")
    print(f"  ZPL length: {len(test_zpl)} bytes\n")
    
    # Correct format from Labelary API documentation:
    # http://api.labelary.com/v1/printers/{dpmm}/labels/{width}x{height}/{index}/
    # dpmm must include unit: 8dpmm, 12dpmm, etc.
    # width/height in inches
    # index is optional for PDF (omit to get all labels), required for PNG (use 0)
    
    dpmm_str = f"{dpmm}dpmm"  # Must include "dpmm" unit!
    
    # Test different URL formats
    test_urls = [
        # Format 1: PDF with index 0 (correct format)
        f"http://api.labelary.com/v1/printers/{dpmm_str}/labels/{width_inches}x{height_inches}/0/",
        # Format 2: PDF without index (gets all labels)
        f"http://api.labelary.com/v1/printers/{dpmm_str}/labels/{width_inches}x{height_inches}/",
        # Format 3: Rounded to 1 decimal
        f"http://api.labelary.com/v1/printers/{dpmm_str}/labels/{round(width_inches, 1)}x{round(height_inches, 1)}/0/",
        # Format 4: PNG format (to test if API works at all)
        f"http://api.labelary.com/v1/printers/{dpmm_str}/labels/{width_inches}x{height_inches}/0/",
    ]
    
    for i, url in enumerate(test_urls, 1):
        print(f"Test {i}: {url}")
        try:
            req = urllib.request.Request(url, data=test_zpl.encode('utf-8'), method='POST')
            req.add_header('Content-Type', 'application/x-www-form-urlencoded')
            
            # For PDF, add Accept header (except for test 4 which is PNG)
            if i < 4:
                req.add_header('Accept', 'application/pdf')
            
            with urllib.request.urlopen(req, timeout=10) as response:
                content_type = response.headers.get('Content-Type', '')
                result = response.read()
                print(f"  ✓ SUCCESS: Got {len(result)} bytes")
                print(f"  ✓ Content-Type: {content_type}")
                
                if len(result) > 100:
                    if 'pdf' in content_type.lower() or (i < 4 and result[:4] == b'%PDF'):
                        print(f"  ✓ Looks like valid PDF (starts with: {result[:20]})")
                        # Save first successful result
                        with open('test_labelary_output.pdf', 'wb') as f:
                            f.write(result)
                        print(f"  ✓ Saved to test_labelary_output.pdf")
                        return url  # Return the working URL
                    elif 'png' in content_type.lower() or (i == 4 and result[:8] == b'\x89PNG\r\n\x1a\n'):
                        print(f"  ✓ Looks like valid PNG")
                        with open('test_labelary_output.png', 'wb') as f:
                            f.write(result)
                        print(f"  ✓ Saved to test_labelary_output.png")
                        return url  # Return the working URL
                else:
                    print(f"  ✗ Response too small: {result[:50]}")
        except urllib.error.HTTPError as e:
            print(f"  ✗ HTTP Error {e.code}: {e.reason}")
            if e.code == 404:
                print(f"    (URL not found - wrong format)")
            elif e.code == 400:
                print(f"    (Bad request - check ZPL or parameters)")
        except urllib.error.URLError as e:
            print(f"  ✗ URL Error: {e.reason}")
        except Exception as e:
            print(f"  ✗ Error: {type(e).__name__}: {str(e)}")
        print()
    
    print("All tests failed. Check Labelary API documentation:")
    print("https://labelary.com/service.html")
    return None

if __name__ == "__main__":
    print("=" * 70)
    print("Labelary API Test Script")
    print("=" * 70)
    print()
    
    working_url = test_labelary_api()
    
    if working_url:
        print(f"\n✓ Working URL format: {working_url}")
    else:
        print("\n✗ No working URL format found. Check API documentation.")
