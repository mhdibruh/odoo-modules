/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, onMounted, onWillUnmount, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Chart component using Chart.js
 * Supports multiple chart types as per PDF template
 */
export class DashboardChart extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.canvasRef = useRef("canvas");
        this.chartInstance = null;
        this.chartColors = DashboardUtils.getColorPalette(10);
        
        onMounted(() => {
            this.loadChartData();
        });
        
        onWillUnmount(() => {
            if (this.chartInstance) {
                this.chartInstance.destroy();
            }
        });
    }

    async loadChartData() {
        try {
            console.log("📊 [CHART] Loading chart data for:", this.props.widget.name);
            console.log("📊 [CHART] Widget data:", this.props.widget);
            
            // Check if widget has sample data (for demo purposes)
            if (this.props.widget.sampleData) {
                console.log("📊 [CHART] Using sampleData:", this.props.widget.sampleData);
                this.renderChart(this.props.widget.sampleData);
                return;
            }

            const result = await this.rpc("/dashboard/get_chart_data", {
                widget_id: this.props.widget.id,
            });

            if (result.success && result.data) {
                console.log("📊 [CHART] RPC data received:", result.data);
                this.renderChart(result.data);
            } else {
                console.warn("📊 [CHART] No RPC data, rendering empty chart");
                this.renderEmptyChart();
            }
        } catch (error) {
            console.error("❌ [CHART] Error loading chart data:", error);
            this.renderEmptyChart();
        }
    }

    renderChart(data) {
        const canvas = this.canvasRef.el;
        if (!canvas) {
            console.error("❌ [CHART] Canvas element not found!");
            return;
        }

        console.log("📊 [CHART] Rendering chart with data:", data);
        console.log("📊 [CHART] Chart type:", this.props.widget.chart_type);

        // Check if we have valid data structure
        const hasDataStructure = data && data.labels && data.labels.length > 0 && 
                                data.datasets && data.datasets.length > 0 &&
                                data.datasets[0].data && data.datasets[0].data.length > 0;
        
        // Check if data has actual values (not all zeros)
        const hasActualData = hasDataStructure && 
                             data.datasets[0].data.some(val => val > 0);
        
        // If no data structure or only "No Data" placeholder, show empty
        if (!hasDataStructure || (data.labels.length === 1 && data.labels[0] === "No Data" && !hasActualData)) {
            console.warn("📊 [CHART] No valid data, rendering empty chart");
            this.renderEmptyChart();
            return;
        }
        
        // If we have structure but all zeros, still render the chart (it will show zeros)
        // This allows charts to render even with no sales data yet

        // Ensure canvas has dimensions
        if (canvas.width === 0 || canvas.height === 0) {
            canvas.width = canvas.offsetWidth || 400;
            canvas.height = canvas.offsetHeight || 300;
        }

        const ctx = canvas.getContext('2d');
        const chartType = this.getChartJsType(this.props.widget.chart_type);
        
        const config = this.getChartConfig(chartType, data);
        console.log("📊 [CHART] Chart config:", config);
        
        // Load Chart.js via script tag (more reliable for CDN)
        this.loadChartViaScript(ctx, config);
    }

    loadChartViaScript(ctx, config) {
        // Check if Chart.js is already loaded globally
        if (window.Chart && typeof window.Chart === 'function') {
            console.log("✅ [CHART] Chart.js found in window, using it");
            if (this.chartInstance) {
                this.chartInstance.destroy();
            }
            try {
                this.chartInstance = new window.Chart(ctx, config);
                console.log("✅ [CHART] Chart rendered successfully");
            } catch (err) {
                console.error("❌ [CHART] Error creating chart:", err);
                this.renderEmptyChart();
            }
            return;
        }

        // Check if script is already being loaded
        if (document.querySelector('script[src*="chart.js"]')) {
            console.log("📊 [CHART] Chart.js script already loading, waiting...");
            // Wait for Chart.js to load
            const checkInterval = setInterval(() => {
                if (window.Chart && typeof window.Chart === 'function') {
                    clearInterval(checkInterval);
                    if (this.chartInstance) {
                        this.chartInstance.destroy();
                    }
                    this.chartInstance = new window.Chart(ctx, config);
                    console.log("✅ [CHART] Chart rendered successfully");
                }
            }, 100);
            
            // Timeout after 10 seconds
            setTimeout(() => {
                clearInterval(checkInterval);
                if (!window.Chart) {
                    console.error("❌ [CHART] Chart.js loading timeout");
                    this.renderEmptyChart();
                }
            }, 10000);
            return;
        }

        // Load Chart.js via script tag
        console.log("📊 [CHART] Loading Chart.js via script tag...");
        const script = document.createElement('script');
        script.src = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js';
        script.async = true;
        script.onload = () => {
            console.log("✅ [CHART] Chart.js loaded via script tag");
            if (window.Chart && typeof window.Chart === 'function') {
                if (this.chartInstance) {
                    this.chartInstance.destroy();
                }
                try {
                    this.chartInstance = new window.Chart(ctx, config);
                    console.log("✅ [CHART] Chart rendered successfully");
                } catch (err) {
                    console.error("❌ [CHART] Error creating chart:", err);
                    this.renderEmptyChart();
                }
            } else {
                console.error("❌ [CHART] Chart.js loaded but Chart constructor not found");
                this.renderEmptyChart();
            }
        };
        script.onerror = () => {
            console.error("❌ [CHART] Failed to load Chart.js via script tag");
            this.renderEmptyChart();
        };
        document.head.appendChild(script);
    }

    renderEmptyChart() {
        const canvas = this.canvasRef.el;
        if (!canvas) return;

        // Ensure canvas has dimensions
        if (canvas.width === 0 || canvas.height === 0) {
            canvas.width = canvas.offsetWidth || 400;
            canvas.height = canvas.offsetHeight || 300;
        }

        const ctx = canvas.getContext('2d');
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = '#999';
        ctx.font = '14px Arial';
        ctx.textAlign = 'center';
        ctx.fillText('No data available', canvas.width / 2, canvas.height / 2);
        console.log("📊 [CHART] Empty chart rendered");
    }

    getChartJsType(chartType) {
        const typeMap = {
            'bar': 'bar',
            'line': 'line',
            'pie': 'pie',
            'doughnut': 'doughnut',
            'area': 'line',
            'polar': 'polarArea',
            'horizontal_bar': 'bar',
            'horizontal_bar_subgroup': 'bar',
            'funnel': 'bar',
            'semi_circle_pie': 'doughnut',
        };
        return typeMap[chartType] || 'bar';
    }

    getChartConfig(chartType, data) {
        const isHorizontal = ['horizontal_bar', 'horizontal_bar_subgroup'].includes(this.props.widget.chart_type);
        const isArea = this.props.widget.chart_type === 'area';
        const isSemiCircle = this.props.widget.chart_type === 'semi_circle_pie';
        const isFunnel = this.props.widget.chart_type === 'funnel';

        let datasets = data.datasets || [];
        if (datasets.length === 0) {
            datasets = [{
                label: this.props.widget.name,
                data: [],
                backgroundColor: this.chartColors,
            }];
        }

        // Configure for area chart
        if (isArea) {
            datasets = datasets.map(ds => ({
                ...ds,
                fill: true,
                tension: 0.4,
            }));
        }

        // Configure for funnel chart
        if (isFunnel) {
            datasets = datasets.map(ds => ({
                ...ds,
                barThickness: 'flex',
            }));
        }

        const config = {
            type: chartType,
            data: {
                labels: data.labels || [],
                datasets: datasets,
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: chartType !== 'pie' && chartType !== 'doughnut' && chartType !== 'polarArea',
                        position: 'top',
                        labels: {
                            usePointStyle: true,
                            padding: 15,
                            font: {
                                size: 12,
                                weight: '600',
                                family: "'Inter', 'Segoe UI', sans-serif"
                            },
                            color: '#1a1a1a'
                        }
                    },
                    tooltip: {
                        enabled: true,
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        padding: 12,
                        titleFont: {
                            size: 13,
                            weight: '600'
                        },
                        bodyFont: {
                            size: 12,
                            weight: '500'
                        },
                        borderColor: 'rgba(255, 255, 255, 0.1)',
                        borderWidth: 1,
                        cornerRadius: 8,
                        displayColors: true
                    },
                },
                scales: chartType !== 'pie' && chartType !== 'doughnut' && chartType !== 'polarArea' ? {
                    x: {
                        display: true,
                        reverse: isHorizontal,
                        grid: {
                            display: true,
                            color: 'rgba(0, 0, 0, 0.05)',
                            drawBorder: false
                        },
                        ticks: {
                            font: {
                                size: 11,
                                weight: '500'
                            },
                            color: '#6b7280'
                        }
                    },
                    y: {
                        display: true,
                        beginAtZero: true,
                        reverse: !isHorizontal,
                        grid: {
                            display: true,
                            color: 'rgba(0, 0, 0, 0.05)',
                            drawBorder: false
                        },
                        ticks: {
                            font: {
                                size: 11,
                                weight: '500'
                            },
                            color: '#6b7280'
                        }
                    },
                } : {},
                indexAxis: isHorizontal ? 'y' : 'x',
            },
        };

        // Semi-circle pie chart configuration
        if (isSemiCircle) {
            config.options.circumference = 180;
            config.options.rotation = -90;
        }

        return config;
    }
}

DashboardChart.template = xml`
    <div class="ult_chart_container">
        <div class="ult_chart_header">
            <span class="ult_chart_title" t-esc="props.widget.name"/>
        </div>
        <div class="ult_chart_content">
            <canvas class="ult_chart_canvas" t-ref="canvas"></canvas>
        </div>
    </div>
`;
DashboardChart.props = {
    widget: { type: Object },
};
