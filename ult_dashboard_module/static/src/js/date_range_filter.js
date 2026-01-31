/** @odoo-module **/

import { Component, useState, useRef, onMounted } from "@odoo/owl";
import { xml } from "@odoo/owl";

/**
 * Date Range Filter Component
 * Provides global date filtering with presets and custom range
 */
export class DateRangeFilter extends Component {
    setup() {
        this.state = useState({
            selectedPeriod: 'last30days', // Default to 30 days
            customStartDate: null,
            customEndDate: null,
            showCustomPicker: false,
        });

        // Initialize dates after component is mounted
        onMounted(() => {
            // Only call updateDates if props are available
            if (this.props && this.props.onDateRangeChange) {
                this.updateDates();
            }
        });
    }

    /**
     * Update dates based on selected period
     */
    updateDates() {
        const today = new Date();
        let startDate, endDate;

        switch (this.state.selectedPeriod) {
            case 'today':
                startDate = new Date(today);
                endDate = new Date(today);
                break;
            case 'yesterday':
                startDate = new Date(today);
                startDate.setDate(startDate.getDate() - 1);
                endDate = new Date(startDate);
                break;
            case 'last7days':
                startDate = new Date(today);
                startDate.setDate(startDate.getDate() - 7);
                endDate = new Date(today);
                break;
            case 'last30days':
                startDate = new Date(today);
                startDate.setDate(startDate.getDate() - 30);
                endDate = new Date(today);
                break;
            case 'thisMonth':
                startDate = new Date(today.getFullYear(), today.getMonth(), 1);
                endDate = new Date(today);
                break;
            case 'lastMonth':
                startDate = new Date(today.getFullYear(), today.getMonth() - 1, 1);
                endDate = new Date(today.getFullYear(), today.getMonth(), 0);
                break;
            case 'thisYear':
                startDate = new Date(today.getFullYear(), 0, 1);
                endDate = new Date(today);
                break;
            case 'lastYear':
                startDate = new Date(today.getFullYear() - 1, 0, 1);
                endDate = new Date(today.getFullYear() - 1, 11, 31);
                break;
            case 'allTime':
                // All time - set to a very early date and today
                startDate = new Date(2000, 0, 1); // January 1, 2000
                endDate = new Date(today);
                break;
            case 'custom':
                startDate = this.state.customStartDate || new Date(today);
                endDate = this.state.customEndDate || new Date(today);
                this.state.showCustomPicker = true;
                break;
            default:
                startDate = new Date(today);
                endDate = new Date(today);
        }

        // Format dates for display
        const formatDate = (date) => {
            return date.toISOString().split('T')[0];
        };

        // Emit date range change event
        if (this.props && this.props.onDateRangeChange) {
            try {
                this.props.onDateRangeChange({
                    period: this.state.selectedPeriod,
                    startDate: formatDate(startDate),
                    endDate: formatDate(endDate),
                    startDateObj: startDate,
                    endDateObj: endDate,
                });
            } catch (error) {
                console.warn("Error calling onDateRangeChange:", error);
            }
        }
    }

    /**
     * Handle period selection
     */
    onPeriodChange(period) {
        this.state.selectedPeriod = period;
        if (period !== 'custom') {
            this.state.showCustomPicker = false;
        }
        this.updateDates();
    }

    /**
     * Handle custom date changes
     */
    onCustomDateChange(type, value) {
        if (type === 'start') {
            this.state.customStartDate = new Date(value);
        } else {
            this.state.customEndDate = new Date(value);
        }
        this.updateDates();
    }

    /**
     * Format date for display
     */
    formatDateDisplay(date) {
        if (!date) return '';
        return date.toLocaleDateString('fr-MA', { 
            year: 'numeric', 
            month: 'short', 
            day: 'numeric' 
        });
    }

    /**
     * Get period label
     */
    getPeriodLabel(period) {
        const labels = {
            'today': 'Aujourd\'hui',
            'yesterday': 'Hier',
            'last7days': '7 derniers jours',
            'last30days': '30 derniers jours',
            'thisMonth': 'Ce mois',
            'lastMonth': 'Mois dernier',
            'thisYear': 'Cette année',
            'lastYear': 'Année dernière',
            'allTime': 'Tout le temps',
            'custom': 'Personnalisé',
        };
        return labels[period] || period;
    }
}

DateRangeFilter.template = xml`
    <div class="ult_date_range_filter">
        <div class="ult_date_range_presets">
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'today' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('today')">
                Aujourd'hui
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'yesterday' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('yesterday')">
                Hier
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'last7days' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('last7days')">
                7j
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'last30days' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('last30days')">
                30j
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'thisMonth' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('thisMonth')">
                Ce mois
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'lastMonth' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('lastMonth')">
                Mois dernier
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'thisYear' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('thisYear')">
                Cette année
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'allTime' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('allTime')">
                Tout le temps
            </button>
            <button 
                t-attf-class="ult_date_preset_btn #{state.selectedPeriod === 'custom' ? 'active' : ''}"
                t-on-click="() => this.onPeriodChange('custom')">
                <i class="fa fa-calendar"></i> Personnalisé
            </button>
        </div>
        
        <div class="ult_date_range_custom" t-if="state.showCustomPicker">
            <div class="ult_date_custom_inputs">
                <div class="ult_date_input_group">
                    <label>Du:</label>
                    <input 
                        type="date"
                        class="form-control"
                        t-on-change="(ev) => this.onCustomDateChange('start', ev.target.value)"
                        t-att-value="state.customStartDate ? state.customStartDate.toISOString().split('T')[0] : ''"
                    />
                </div>
                <div class="ult_date_input_group">
                    <label>Au:</label>
                    <input 
                        type="date"
                        class="form-control"
                        t-on-change="(ev) => this.onCustomDateChange('end', ev.target.value)"
                        t-att-value="state.customEndDate ? state.customEndDate.toISOString().split('T')[0] : ''"
                    />
                </div>
            </div>
        </div>
    </div>
`;

DateRangeFilter.props = {
    onDateRangeChange: { type: Function, optional: true },
};

