# BON Matching Module for Odoo 16

## Overview
This module creates a new app in Odoo that allows you to:
- Manage BONs (groups of sales orders)
- Import Excel files with external references
- Auto-match sales orders with imported data based on external references
- View matched data in a split-screen layout

## Features
- ✅ New dedicated app in Odoo menu
- ✅ BON management with list view
- ✅ Split-screen view: Sales orders on left, imported data on right
- ✅ Excel import functionality with auto-matching
- ✅ Uses Odoo's default functions and best practices
- ✅ Optimized with proper indexing and computed fields

## Installation

### 1. Install Python dependencies
```bash
pip install openpyxl
```

### 2. Add module to Odoo
```bash
# Copy the bon_matching folder to your Odoo addons directory
cp -r bon_matching /path/to/odoo/addons/
```

### 3. Update Apps List
- Go to Apps menu in Odoo
- Click "Update Apps List"
- Search for "BON Matching"
- Click Install

## Usage

### 1. Create a BON
- Open the "BON Matching" app from the main menu
- Click "Create"
- Enter a BON reference name
- Save

### 2. Add Sales Orders
- In the BON form, go to "Sales Orders" tab
- Add existing sales orders or create new ones
- Make sure to fill in the "External Reference" field on each sales order

### 3. Import Excel File
- Click "Import Excel File" button
- Upload your Excel file (.xlsx)
- The file should have external references in the first column
- Click "Import"

### 4. View Matched Data
- Go to "Matching View" tab
- Left side: Sales orders belonging to this BON
- Right side: Imported lines from Excel
- Rows are automatically matched by external reference

## Excel File Format

Your Excel file should be structured as follows:

| External Ref | Column 1 | Column 2 | Column 3 | Column 4 | Column 5 |
|--------------|----------|----------|----------|----------|----------|
| REF001       | Data1    | Data2    | Data3    | Data4    | Data5    |
| REF002       | Data1    | Data2    | Data3    | Data4    | Data5    |

- First row: Headers (will be skipped)
- First column: External reference (must match sale order external reference)
- Remaining columns: Your data

## Customization

### Adding More Columns
Edit `/models/bon_matching.py` and add fields to `BonImportedLine` model:
```python
column_6 = fields.Char(string='Column 6')
column_7 = fields.Char(string='Column 7')
```

Update `/models/bon_import_wizard.py` in the `action_import` method:
```python
'column_6': str(row[6]) if len(row) > 6 and row[6] else '',
```

Update the view in `/views/bon_matching_views.xml` to display new fields.

## Technical Details

### Models
- `bon.matching`: Main BON model
- `bon.imported.line`: Imported data lines
- `bon.import.wizard`: Transient model for import wizard
- `sale.order`: Extended with bon_id and external_reference fields

### Best Practices Used
- ✅ Proper model inheritance
- ✅ Indexed fields for performance
- ✅ Computed fields with store=True
- ✅ Transient model for wizard
- ✅ One2many relationships
- ✅ Proper security (ir.model.access.csv)
- ✅ Clean code structure
- ✅ Using Odoo's built-in functions

### Performance Optimizations
- Database indexes on foreign keys and search fields
- Stored computed fields
- Efficient domain searches
- Batch operations in import

## Support
For issues or customization requests, contact your Odoo administrator.

## License
LGPL-3
