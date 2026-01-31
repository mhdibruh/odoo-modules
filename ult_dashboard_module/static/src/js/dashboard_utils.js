/** @odoo-module **/

/**
 * Utility functions for dashboard
 */
export class DashboardUtils {
    /**
     * Format number with thousand separators
     * @param {number} value - The number to format
     * @param {number} decimals - Number of decimal places
     * @param {string} system - Number system: 'us', 'indian', 'european'
     */
    static formatNumber(value, decimals = 0, system = 'us') {
        if (value === null || value === undefined) return '0';
        
        const numValue = parseFloat(value);
        let formatted;
        
        switch (system) {
            case 'indian':
                // Indian numbering: 1,00,000 (lakhs and crores)
                formatted = this.formatIndianNumber(numValue, decimals);
                break;
            case 'european':
                // European: 1.000.000,00 (dots for thousands, comma for decimals)
                formatted = numValue.toLocaleString('de-DE', {
                    minimumFractionDigits: decimals,
                    maximumFractionDigits: decimals
                });
                break;
            case 'us':
            default:
                // US: 1,000,000.00 (commas for thousands, dot for decimals)
                formatted = numValue.toLocaleString('en-US', {
                    minimumFractionDigits: decimals,
                    maximumFractionDigits: decimals
                });
                break;
        }
        
        return formatted;
    }

    /**
     * Format number in Indian numbering system (lakhs/crores)
     */
    static formatIndianNumber(value, decimals = 0) {
        if (value === null || value === undefined) return '0';
        
        const numValue = parseFloat(value);
        
        // For Indian system: 1,00,000 format (after first 3 digits, comma every 2 digits)
        if (numValue < 1000) {
            return numValue.toFixed(decimals);
        }
        
        // Convert to string and format with Indian style
        const parts = numValue.toFixed(decimals).split('.');
        let integerPart = parts[0];
        const decimalPart = parts[1] || '';
        
        // Reverse and add commas every 2 digits after first 3 digits
        let reversed = integerPart.split('').reverse().join('');
        let formatted = '';
        
        for (let i = 0; i < reversed.length; i++) {
            if (i === 3) {
                formatted = reversed[i] + ',' + formatted;
            } else if (i > 3 && (i - 3) % 2 === 0) {
                formatted = reversed[i] + ',' + formatted;
            } else {
                formatted = reversed[i] + formatted;
            }
        }
        
        return formatted + (decimalPart ? '.' + decimalPart : '');
    }

    /**
     * Format currency value
     * Default currency: MAD (Moroccan Dirham)
     */
    static formatCurrency(value, currencySymbol = 'MAD ', decimals = 2) {
        if (value === null || value === undefined) {
            return currencySymbol + '0.00';
        }
        return currencySymbol + parseFloat(value).toLocaleString('fr-MA', {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals,
        });
    }

    /**
     * Calculate percentage change
     */
    static calculatePercentageChange(current, previous) {
        if (!previous || previous === 0) return 0;
        return ((current - previous) / previous) * 100;
    }

    /**
     * Generate color palette
     */
    static getColorPalette(count) {
        const colors = [
            'rgba(54, 162, 235, 0.8)',   // Blue
            'rgba(255, 99, 132, 0.8)',   // Red
            'rgba(75, 192, 192, 0.8)',   // Teal
            'rgba(255, 206, 86, 0.8)',   // Yellow
            'rgba(153, 102, 255, 0.8)',  // Purple
            'rgba(255, 159, 64, 0.8)',   // Orange
            'rgba(199, 199, 199, 0.8)',  // Gray
            'rgba(83, 102, 255, 0.8)',   // Indigo
            'rgba(255, 99, 255, 0.8)',   // Pink
            'rgba(99, 255, 132, 0.8)',   // Green
        ];
        const palette = [];
        for (let i = 0; i < count; i++) {
            palette.push(colors[i % colors.length]);
        }
        return palette;
    }

    /**
     * Debounce function
     */
    static debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }

    /**
     * Check if value is infinity
     */
    static isInfinity(value) {
        return value === Infinity || value === -Infinity || value === 'Infinity' || value === '-Infinity';
    }

    /**
     * Get trend indicator (up/down/neutral)
     */
    static getTrendIndicator(current, previous) {
        if (previous === null || previous === undefined || previous === 0) {
            return { direction: 'neutral', percentage: 0, icon: '→', color: '#6c757d' };
        }
        
        const change = ((current - previous) / previous) * 100;
        
        if (change > 0) {
            return { 
                direction: 'up', 
                percentage: Math.abs(change), 
                icon: '↑', 
                color: '#28a745' 
            };
        } else if (change < 0) {
            return { 
                direction: 'down', 
                percentage: Math.abs(change), 
                icon: '↓', 
                color: '#dc3545' 
            };
        } else {
            return { 
                direction: 'neutral', 
                percentage: 0, 
                icon: '→', 
                color: '#6c757d' 
            };
        }
    }

    /**
     * Format trend with indicator
     */
    static formatTrend(current, previous, showPercentage = true) {
        const trend = this.getTrendIndicator(current, previous);
        const percentage = showPercentage ? ` ${trend.percentage.toFixed(1)}%` : '';
        return {
            icon: trend.icon,
            color: trend.color,
            percentage: percentage,
            direction: trend.direction,
        };
    }
}
