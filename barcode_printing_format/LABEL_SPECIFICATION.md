# Label Specification - 5x2.5cm ZPL Custom Format

## Physical Dimensions

- **Width**: 50 mm (default, configurable)
- **Height**: 25 mm (default, configurable)
- **DPI**: 203 dpi (default) or 300 dpi (configurable)
- **At 203 DPI**: 400 dots wide × 200 dots tall
- **At 300 DPI**: 591 dots wide × 295 dots tall

## Layout Structure

### Margins
- **Left/Right Margins**: 5% of label width (20 dots at 203 DPI)
- **Usable Width**: 90% of label width (360 dots at 203 DPI)

### Vertical Positioning (Relative to Label Height)

1. **Product Name** (Top Section)
   - **Y Position**: 8% from top (~16 dots at 203 DPI)
   - **Font**: A0N (default font)
   - **Font Size**: 18×18 dots
   - **Alignment**: Left-aligned
   - **Text Wrapping**: Enabled (FB command) - wraps to single line if too long
   - **Max Length**: 50 characters (truncated if longer)
   - **Content**: Product `display_name` (e.g., "Whiteboard", "[E-COM08] Boîte de rangement")

2. **EAN Label Text** (Middle Section - Label)
   - **Y Position**: 19% from top (~38 dots at 203 DPI)
   - **Font**: A0N
   - **Font Size**: 14×14 dots
   - **Text**: "EAN:" (static label)
   - **Alignment**: Left-aligned

3. **EAN Barcode** (Middle Section - Barcode)
   - **Y Position**: 27% from top (~54 dots at 203 DPI)
   - **Symbology**: 
     - **EAN-13** (`^BEN`) if product barcode is valid 13-digit EAN
     - **Code128** (`^BCN`) as fallback if not valid EAN-13
   - **Height**: 14% of label height (~28 dots at 203 DPI)
   - **Module Width** (`^BY`): 
     - Default: `^BY2` (2 dots per module)
     - Auto-reduced to `^BY1` if barcode would overflow label width
   - **Human Readable**: Yes (Y parameter)
   - **Positioning**: Centered horizontally within usable width
   - **Content**: Product `barcode` field (strictly, no fallback)
   - **Validation**: Must be 13 digits for EAN-13, otherwise uses Code128

4. **SN Label Text** (Bottom Section - Label)
   - **Y Position**: 50% from top (~100 dots at 203 DPI)
   - **Font**: A0N
   - **Font Size**: 14×14 dots
   - **Text**: "SN:" (static label)
   - **Alignment**: Left-aligned

5. **SN Barcode** (Bottom Section - Barcode)
   - **Y Position**: 58% from top (~116 dots at 203 DPI)
   - **Symbology**: **Code128** (`^BCN`) only
   - **Height**: 22% of label height (~44 dots at 203 DPI)
   - **Module Width** (`^BY`): 
     - Default: `^BY2,2` (2 dots per module, ratio 2)
     - **Auto-optimized for long serials**:
       - If SN length >= 10 characters: `^BY1,1` (narrower)
       - Left-shifted by 10 dots for safety when >= 10 characters
   - **Human Readable**: Yes (Y parameter)
   - **Positioning**: 
     - Centered horizontally (default)
     - Slightly left-shifted if SN >= 10 characters to prevent overflow
   - **Content**: Lot/Serial number (`lot_id.name` from `stock.move.line`, or empty if no lot)
   - **Dynamic Sizing**: Automatically adjusts width to fit long serial numbers

## Data Sources

### When Printing from `product.product`:
- **Product Name**: `product.display_name`
- **EAN**: `product.barcode` (strictly, no fallback)
- **SN**: Empty (no lot/serial for product-level printing)

### When Printing from `stock.picking` (via `stock.move.line`):
- **Product Name**: `product.display_name` (from related product)
- **EAN**: `product.barcode` (from related product, strictly)
- **SN**: `lot_id.name` or `lot_name` field (lot/serial number from move line)
- **Quantity**: One label per `qty_done` unit
- **Filtering**: Only prints move lines where `qty_done > 0` and `product_id` exists

## Barcode Specifications

### EAN Barcode
- **Primary**: EAN-13 (`^BEN`)
  - Requires exactly 13 digits
  - Fixed width: ~115 modules (including quiet zones)
  - Width at 203 DPI with `^BY2`: ~230 dots
- **Fallback**: Code128 (`^BCN`)
  - Used when barcode is not valid EAN-13
  - Width formula: `(11 × character_count + 35) × module_width`
  - Example: 10 chars with `^BY2` ≈ 270 dots

### SN Barcode
- **Always**: Code128 (`^BCN`)
- **Width Calculation**: `(11 × character_count + 35) × module_width`
- **Dynamic Sizing Examples**:
  - 5 characters, `^BY2`: ~135 dots
  - 10 characters, `^BY2`: ~270 dots
  - 10+ characters, `^BY1`: ~145 dots (narrower to fit)

## ZPL Commands Used

```
^XA                    Start label format
^CI28                  UTF-8 encoding
^PW{width}             Print width in dots
^LL{height}            Label length in dots
^LH0,0                 Label home position (top-left)
^FO{x},{y}             Field origin (position)
^A0N,{h},{w}           Font specification (A0N = default font)
^FB{width},1,0,L       Field block (text wrapping, left align)
^FD{data}^FS           Field data + field separator
^BY{w},{r},{h}         Barcode module width, ratio, height
^BEN,{h},Y,N           EAN-13 barcode (height, human readable, no check digit)
^BCN,{h},Y,N,N         Code128 barcode (height, human readable)
^XZ                    End label format
```

## Performance Optimizations

- **Batching**: Processes labels in configurable batches (default: 100)
- **Cursor-based Iteration**: Uses `id > last_id` for efficient pagination
- **Static Methods**: Barcode width estimation helpers are static to avoid overhead
- **Efficient Reads**: Uses `read()` with specific fields instead of full ORM access
- **read_group**: Uses SQL aggregation for total quantity calculation
- **Memory Management**: Commits after each batch in cron mode for large jobs

## Configuration Options

- **Width (mm)**: 1-200 mm (default: 50)
- **Height (mm)**: 1-200 mm (default: 25)
- **DPI**: 203 or 300 (default: 203)
- **Copies Per Label**: 1-20 (default: 1)
- **Zebra Printer IP/Host**: IP address or hostname (e.g., `127.0.0.1` for local)
- **Port**: TCP port (default: 9100)

## Example ZPL Output

```
^XA
^CI28
^PW400
^LL200
^LH0,0
^FO20,16^A0N,18,18^FB360,1,0,L^FD[E-COM08] Boîte de rangement^FS
^FO20,38^A0N,14,14^FDEAN:^FS
^FO112,54^BY2,2,28^BEN,28,Y,N^FD1234567890123^FS
^FO20,100^A0N,14,14^FDSN:^FS
^FO112,116^BY2,2,44^BCN,44,Y,N,N^FDLOT12345^FS
^XZ
```

## Edge Cases Handled

1. **Missing EAN**: Shows "EAN:" label but no barcode
2. **Invalid EAN-13**: Falls back to Code128 automatically
3. **Missing SN**: Shows "SN:" label but no barcode
4. **Long Product Name**: Truncated to 50 chars, wrapped with FB
5. **Long Serial Numbers**: Auto-shrinks barcode width and shifts left
6. **Very Long Barcodes**: Module width reduced from `^BY2` to `^BY1` to fit
7. **Empty Product Barcode**: EAN section shows label only, no barcode
8. **No Lot/Serial**: SN section shows label only, no barcode

## Character Encoding

- **ZPL Encoding**: UTF-8 (`^CI28`)
- **Special Characters**: Escaped using `_zpl_escape()` method
- **Supported**: All UTF-8 characters (product names, special chars)
