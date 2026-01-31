/** @odoo-module **/

/**
 * Export Utilities
 * Functions to export data to various formats
 */
export class ExportUtils {
    /**
     * Export data to CSV
     */
    static exportToCSV(data, filename = 'export.csv') {
        if (!data || data.length === 0) {
            console.warn('No data to export');
            return;
        }

        // Get headers from first row
        const headers = Object.keys(data[0]);
        
        // Create CSV content
        let csvContent = headers.join(',') + '\n';
        
        data.forEach(row => {
            const values = headers.map(header => {
                const value = row[header];
                // Handle values with commas or quotes
                if (value === null || value === undefined) return '';
                const stringValue = String(value).replace(/"/g, '""');
                return `"${stringValue}"`;
            });
            csvContent += values.join(',') + '\n';
        });

        // Create blob and download
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', filename);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }

    /**
     * Export data to Excel (XLSX format using simple HTML table)
     */
    static exportToExcel(data, filename = 'export.xlsx', sheetName = 'Sheet1') {
        if (!data || data.length === 0) {
            console.warn('No data to export');
            return;
        }

        // Get headers
        const headers = Object.keys(data[0]);
        
        // Create HTML table
        let html = '<table>';
        
        // Headers
        html += '<tr>';
        headers.forEach(header => {
            html += `<th>${this.escapeHtml(header)}</th>`;
        });
        html += '</tr>';
        
        // Rows
        data.forEach(row => {
            html += '<tr>';
            headers.forEach(header => {
                const value = row[header] || '';
                html += `<td>${this.escapeHtml(String(value))}</td>`;
            });
            html += '</tr>';
        });
        
        html += '</table>';

        // Create blob with Excel MIME type
        const blob = new Blob([this.getExcelXML(html, sheetName)], { 
            type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' 
        });
        
        const link = document.createElement('a');
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', filename);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }

    /**
     * Export table to PDF (using print functionality)
     */
    static exportToPDF(tableElement, filename = 'export.pdf') {
        if (!tableElement) {
            console.warn('No table element provided');
            return;
        }

        // Create a new window for printing
        const printWindow = window.open('', '_blank');
        printWindow.document.write(`
            <html>
                <head>
                    <title>${filename}</title>
                    <style>
                        body { font-family: Arial, sans-serif; margin: 20px; }
                        table { border-collapse: collapse; width: 100%; }
                        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
                        th { background-color: #667eea; color: white; }
                        tr:nth-child(even) { background-color: #f2f2f2; }
                    </style>
                </head>
                <body>
                    <h2>Export Report</h2>
                    ${tableElement.outerHTML}
                </body>
            </html>
        `);
        printWindow.document.close();
        
        // Wait for content to load, then print
        setTimeout(() => {
            printWindow.print();
        }, 250);
    }

    /**
     * Export dashboard widget data
     */
    static exportWidgetData(widget, format = 'csv') {
        let data = [];
        
        if (widget.widget_type === 'table' && widget.table_data) {
            data = widget.table_data;
        } else if (widget.widget_type === 'kpi') {
            // Convert KPI to exportable format
            data = [{
                'Widget Name': widget.name,
                'Value': widget.kpi_value || 0,
                'Target': widget.kpi_target || 0,
                'Count': widget.kpi_count || 0,
                'Sum': widget.kpi_sum || 0,
                'Average': widget.kpi_average || 0,
            }];
        } else if (widget.chart_data && widget.chart_data.datasets) {
            // Convert chart data to table format
            const labels = widget.chart_data.labels || [];
            const dataset = widget.chart_data.datasets[0] || {};
            const values = dataset.data || [];
            
            labels.forEach((label, index) => {
                data.push({
                    'Category': label,
                    'Value': values[index] || 0,
                });
            });
        }

        if (data.length === 0) {
            console.warn('No data to export from widget');
            return;
        }

        const filename = `${widget.name.replace(/[^a-z0-9]/gi, '_')}_${new Date().toISOString().split('T')[0]}`;

        switch (format) {
            case 'csv':
                this.exportToCSV(data, `${filename}.csv`);
                break;
            case 'excel':
                this.exportToExcel(data, `${filename}.xlsx`);
                break;
            default:
                this.exportToCSV(data, `${filename}.csv`);
        }
    }

    /**
     * Helper: Escape HTML
     */
    static escapeHtml(text) {
        const map = {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        };
        return String(text).replace(/[&<>"']/g, m => map[m]);
    }

    /**
     * Helper: Generate Excel XML
     */
    static getExcelXML(htmlTable, sheetName) {
        return `<?xml version="1.0"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:o="urn:schemas-microsoft-com:office:office"
 xmlns:x="urn:schemas-microsoft-com:office:excel"
 xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:html="http://www.w3.org/TR/REC-html40">
 <Worksheet ss:Name="${sheetName}">
  <Table>
${this.htmlTableToExcelRows(htmlTable)}
  </Table>
 </Worksheet>
</Workbook>`;
    }

    /**
     * Helper: Convert HTML table to Excel rows
     */
    static htmlTableToExcelRows(htmlTable) {
        // Simple conversion - extract rows from HTML
        const parser = new DOMParser();
        const doc = parser.parseFromString(htmlTable, 'text/html');
        const rows = doc.querySelectorAll('tr');
        let excelRows = '';
        
        rows.forEach(row => {
            excelRows += '   <Row>\n';
            const cells = row.querySelectorAll('th, td');
            cells.forEach(cell => {
                const value = cell.textContent || '';
                excelRows += `    <Cell><Data ss:Type="String">${this.escapeXml(value)}</Data></Cell>\n`;
            });
            excelRows += '   </Row>\n';
        });
        
        return excelRows;
    }

    /**
     * Helper: Escape XML
     */
    static escapeXml(text) {
        return String(text)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&apos;');
    }
}

