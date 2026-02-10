# Barcode Printing Format (Odoo 16) — ZPL 50x25 Custom

This module adds a new format **"5x2.5cm Personnalisé (ZPL)"** to the existing Odoo label printing wizard (`product.label.layout`), and prints **directly to a Zebra printer over TCP (port 9100)**.

## Admin (one-time setup)

1. Install the module.
2. Enable/assign the group **"Label Printing Config Admin"** to your admin user.
3. Go to:
   - **Settings → Technical → Printing → Labels 5x2.5 (ZPL)**
4. Configure:
   - **Width/Height** (default: 50×25 mm)
   - Content toggles (barcode/price/reference/name/date)
   - Printer **IP/Host** and **port** (default: 9100)
   - Copies per label

Only users in **Label Printing Config Admin** can edit/create/delete configuration. All users will use the active config for their company.

## User workflow

1. Select products (list view) or open a product.
2. Action → **Print Labels**
3. Choose format:
   - **"5x2.5cm Personnalisé (ZPL)"** → ZPL output (direct printer or `.zpl.txt` download)
   - **"5x2.5cm Personnalisé (PDF)"** → PDF output (ZPL converted to PDF, requires `zebrafy` library)
4. Click **Print**

### PDF Output

The PDF option converts the ZPL code to PDF using the **Labelary API** (free online ZPL renderer), preserving the exact ZPL layout including barcodes, text, and positioning.

**Requirements:**
- Internet connection (Labelary API is an online service)
- No additional Python packages needed (uses standard `urllib`)

The PDF will have the exact same appearance as what your Zebra printer would produce.

### Massive mode (> 1000)

If the selection is **> 1000**, the wizard automatically switches to a background job:

- A **Mass Label Printing** job form opens.
- A cron runs every minute and sends labels in **batches of 500** to the printer.
- You can **Pause / Resume / Cancel** from the job screen.

## Performance notes

- Uses cursor-based batching (`id > last_id`) to avoid heavy offsets.
- Reads only required fields (`barcode`, `default_code`, `display_name`, `list_price`) for stable memory usage.
- Sends ZPL in large TCP payloads per batch to reduce overhead.

## Technical notes / limitations (current)

- Price printed is **`list_price`** (company currency). If you need pricelist-based prices, we can extend it using `pricelist_id` from context.
- Printing is implemented for **network Zebra (9100)**. USB printing typically requires **Odoo IoT Box**.
