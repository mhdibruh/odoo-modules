/** @odoo-module **/

import { Component, onMounted, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";
import { DashboardControls } from "./dashboard_controls";

export class ProductsDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            dateRange: null,
            productsAnalytics: {
                totalProducts: 0,
                activeProducts: 0,
                archivedProducts: 0,
                totalStockQty: 0,
                avgSalePrice: 0,
                avgCostPrice: 0,
            },
            productsData: [],
            bestSellingProducts: [],
            lowStockProducts: [],
            // New features
            chartData: {
                categoryDistribution: null,
                priceRangeDistribution: null,
                stockTrends: null,
                profitabilityAnalysis: null,
            },
            fastMovers: [],
            slowMovers: [],
            deadStock: [],
            searchTerm: '',
            filterCategory: 'all',
            filterPriceRange: 'all',
            filterStockLevel: 'all',
            categories: [],
        });

        // Chart refs
        this.categoryChartRef = useRef("categoryChart");
        this.priceRangeChartRef = useRef("priceRangeChart");
        this.stockTrendsChartRef = useRef("stockTrendsChart");
        this.profitabilityChartRef = useRef("profitabilityChart");
        
        this.categoryChart = null;
        this.priceRangeChart = null;
        this.stockTrendsChart = null;
        this.profitabilityChart = null;

        onMounted(() => {
            this.loadProductsData();
        });
    }

    async loadProductsData() {
        try {
            this.state.loading = true;
            await this.loadProductsAnalytics();
            await this.loadProductsList();
            await this.loadProductsInsights();
            await this.loadCategories();
            await this.loadChartData();
            await this.loadProductAnalytics();
        } catch (error) {
            console.error("❌ Error loading products data:", error);
        } finally {
            this.state.loading = false;
            // Render charts after data is loaded
            setTimeout(() => {
                this.renderCharts();
            }, 100);
        }
    }

    async loadProductsAnalytics() {
        try {
            console.log("🔵 Loading products analytics...");

            const totalProducts = await this.orm.searchCount("product.product", []);
            const activeProducts = await this.orm.searchCount("product.product", [["active", "=", true]]);
            const archivedProducts = totalProducts - activeProducts;

            // Get basic price & stock info for analytics (optimized limit for performance)
            // Use sample-based calculation for large datasets
            const sampleSize = Math.min(100, activeProducts); // Sample max 100 products
            const products = await this.orm.searchRead(
                "product.product",
                [["active", "=", true]],
                ["list_price", "standard_price", "qty_available"],
                { limit: sampleSize, order: "id" } // Order by ID for consistent sampling
            );

            let totalStockQty = 0;
            let totalSalePrice = 0;
            let totalCostPrice = 0;
            let pricedCount = 0;

            for (const p of products) {
                const qty = p.qty_available || 0;
                const sale = p.list_price || 0;
                const cost = p.standard_price || 0;
                totalStockQty += qty;
                totalSalePrice += sale;
                totalCostPrice += cost;
                pricedCount += 1;
            }

            // Scale up averages if we sampled (for large datasets)
            const scaleFactor = activeProducts > sampleSize ? activeProducts / sampleSize : 1;
            const avgSalePrice = pricedCount > 0 ? totalSalePrice / pricedCount : 0;
            const avgCostPrice = pricedCount > 0 ? totalCostPrice / pricedCount : 0;
            // Scale total stock quantity estimate
            const estimatedTotalStock = totalStockQty * scaleFactor;

            this.state.productsAnalytics = {
                totalProducts,
                activeProducts,
                archivedProducts,
                totalStockQty: estimatedTotalStock,
                avgSalePrice,
                avgCostPrice,
            };

            console.log("✅ Products analytics loaded:", this.state.productsAnalytics);
        } catch (error) {
            console.error("❌ Error loading products analytics:", error);
        }
    }

    async loadProductsList() {
        try {
            console.log("🔵 Loading products list...");
            const products = await this.orm.searchRead(
                "product.product",
                [], // include both active and archived
                ["name", "default_code", "categ_id", "type", "list_price", "standard_price", "qty_available", "active"],
                { limit: 15, order: "name" }
            );

            this.state.productsData = products.map(p => {
                // Extract just the category name (last part after /)
                let categoryName = "Uncategorized";
                if (p.categ_id && p.categ_id[1]) {
                    const fullPath = p.categ_id[1];
                    const parts = fullPath.split('/');
                    categoryName = parts[parts.length - 1].trim() || fullPath;
                }
                
                return {
                    id: p.id,
                    name: p.name || "N/A",
                    sku: p.default_code || "",
                    category: categoryName,
                    categoryFull: p.categ_id ? p.categ_id[1] : "Uncategorized",
                    type: p.type || "product",
                    listPrice: p.list_price || 0,
                    costPrice: p.standard_price || 0,
                    qtyAvailable: Math.max(0, p.qty_available || 0), // Ensure non-negative
                    active: !!p.active,
                };
            });

            console.log("✅ Products list loaded:", this.state.productsData.length, "products");
        } catch (error) {
            console.error("❌ Error loading products list:", error);
            this.state.productsData = [];
        }
    }

    async loadProductsInsights() {
        try {
            console.log("🔵 Chargement des insights produits (meilleures ventes, stocks bas)...");

            // Build domain with date range if available
            let orderLinesDomain = [["order_id.state", "in", ["sale", "done"]]];
            if (this.state.dateRange && this.state.dateRange.startDate && this.state.dateRange.endDate) {
                // Filter by order date through order_id
                orderLinesDomain.push(['order_id.date_order', '>=', this.state.dateRange.startDate]);
                orderLinesDomain.push(['order_id.date_order', '<=', this.state.dateRange.endDate + ' 23:59:59']);
            }

            // 1) Meilleures ventes (basé sur les lignes de devis/commandes confirmées)
            const orderLines = await this.orm.searchRead(
                "sale.order.line",
                orderLinesDomain,
                ["product_id", "product_uom_qty", "price_subtotal"],
                { limit: 5000 }  // limite pour préserver les performances
            );

            const bestSellingMap = {};
            for (const line of orderLines) {
                if (!line.product_id || line.product_id.length < 2) {
                    continue;
                }
                const productId = line.product_id[0];
                const productName = line.product_id[1];
                if (!bestSellingMap[productId]) {
                    bestSellingMap[productId] = {
                        id: productId,
                        name: productName,
                        qty: 0,
                        revenue: 0,
                    };
                }
                bestSellingMap[productId].qty += line.product_uom_qty || 0;
                bestSellingMap[productId].revenue += line.price_subtotal || 0;
            }

            const bestSellingProducts = Object.values(bestSellingMap)
                .sort((a, b) => b.revenue - a.revenue)
                .slice(0, 10);

            // 2) Produits bientôt en rupture (stock disponible < seuil)
            const lowStockProductsRaw = await this.orm.searchRead(
                "product.product",
                [["active", "=", true], ["qty_available", ">", 0], ["qty_available", "<", 5]],
                ["name", "default_code", "categ_id", "qty_available"],
                { limit: 5, order: "qty_available asc" }
            );

            const lowStockProducts = lowStockProductsRaw.map(p => {
                // Extract just the category name
                let categoryName = "Sans catégorie";
                if (p.categ_id && p.categ_id[1]) {
                    const fullPath = p.categ_id[1];
                    const parts = fullPath.split('/');
                    categoryName = parts[parts.length - 1].trim() || fullPath;
                }
                
                return {
                    id: p.id,
                    name: p.name || "N/A",
                    sku: p.default_code || "",
                    category: categoryName,
                    qtyAvailable: Math.max(0, p.qty_available || 0), // Ensure non-negative
                };
            });

            this.state.bestSellingProducts = bestSellingProducts;
            this.state.lowStockProducts = lowStockProducts;

            console.log("✅ Insights produits chargés :", {
                bestSelling: bestSellingProducts.length,
                lowStock: lowStockProducts.length,
            });
        } catch (error) {
            console.error("❌ Erreur lors du chargement des insights produits :", error);
            this.state.bestSellingProducts = [];
            this.state.lowStockProducts = [];
        }
    }

    async refreshData() {
        await this.loadProductsData();
    }

    async createProduct() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "New Product",
            res_model: "product.template",
            views: [[false, "form"]],
            target: "current",
        });
    }

    async openProductForm(productId) {
        // product.product -> open related template form
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "Product",
            res_model: "product.product",
            res_id: productId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async openAllProducts() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "Produits",
            res_model: "product.product",
            views: [[false, "tree"], [false, "form"]],
            target: "current",
        });
    }

    async editProduct(productId) {
        await this.openProductForm(productId);
    }

    async toggleActive(product, active) {
        try {
            await this.orm.write("product.product", [product.id], { active });
            product.active = !!active;
            // update analytics counts quickly
            await this.loadProductsAnalytics();
        } catch (error) {
            console.error("❌ Error toggling product active flag:", error);
            alert("Error updating product status: " + (error.message || "Unknown error"));
        }
    }

    async openProductsList() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: "Products",
            res_model: "product.template",
            views: [[false, "tree"], [false, "form"]],
            target: "current",
        });
    }

    /**
     * Handle date range change
     */
    onDateRangeChange(dateRange) {
        this.state.dateRange = dateRange;
        // Reload data with new date range
        this.loadProductsData();
    }

    /**
     * Export dashboard data
     */
    async onExport(format) {
        // Export products data table
        const exportData = this.state.productsData.map(product => ({
            'Name': product.name,
            'SKU': product.sku,
            'Category': product.category,
            'Type': product.type,
            'List Price': product.listPrice,
            'Cost Price': product.costPrice,
            'Qty Available': product.qtyAvailable,
            'Active': product.active ? 'Yes' : 'No',
        }));
        return exportData;
    }

    /**
     * Load categories for filtering
     */
    async loadCategories() {
        try {
            const categories = await this.orm.searchRead(
                "product.category",
                [],
                ["name"],
                { limit: 100, order: "name" }
            );
            this.state.categories = categories.map(c => ({
                id: c.id,
                name: c.name || "Uncategorized",
            }));
        } catch (error) {
            console.warn("⚠️ Could not load categories:", error);
            this.state.categories = [];
        }
    }

    /**
     * Load chart data for visualizations
     */
    async loadChartData() {
        try {
            // 1. Category Distribution
            try {
                const categoryCounts = {};
                this.state.productsData.forEach(product => {
                    const category = product.category || "Uncategorized";
                    categoryCounts[category] = (categoryCounts[category] || 0) + 1;
                });

                const labels = Object.keys(categoryCounts);
                const data = Object.values(categoryCounts);

                this.state.chartData.categoryDistribution = {
                    labels: labels.length > 0 ? labels : ["Uncategorized"],
                    data: data.length > 0 ? data : [0],
                };
            } catch (e) {
                console.warn("⚠️ Could not load category distribution:", e);
                this.state.chartData.categoryDistribution = {
                    labels: ["Uncategorized"],
                    data: [0],
                };
            }

            // 2. Price Range Distribution
            try {
                const priceRanges = {
                    "0-50": 0,
                    "50-100": 0,
                    "100-500": 0,
                    "500-1000": 0,
                    "1000+": 0,
                };

                this.state.productsData.forEach(product => {
                    const price = product.listPrice || 0;
                    if (price === 0) priceRanges["0-50"]++;
                    else if (price < 50) priceRanges["0-50"]++;
                    else if (price < 100) priceRanges["50-100"]++;
                    else if (price < 500) priceRanges["100-500"]++;
                    else if (price < 1000) priceRanges["500-1000"]++;
                    else priceRanges["1000+"]++;
                });

                this.state.chartData.priceRangeDistribution = {
                    labels: Object.keys(priceRanges),
                    data: Object.values(priceRanges),
                };
            } catch (e) {
                console.warn("⚠️ Could not load price range distribution:", e);
                this.state.chartData.priceRangeDistribution = {
                    labels: ["0-50", "50-100", "100-500", "500-1000", "1000+"],
                    data: [0, 0, 0, 0, 0],
                };
            }

            // 3. Stock Trends (Last 12 months - based on product creation)
            try {
                const now = new Date();
                const months = [];
                const stockData = [];

                // Get products with creation dates
                const productsWithDates = await this.orm.searchRead(
                    "product.product",
                    [["active", "=", true]],
                    ["create_date", "qty_available"],
                    { limit: 1000 }
                );

                // Group by month
                const monthlyStock = {};
                for (let i = 11; i >= 0; i--) {
                    const date = new Date(now.getFullYear(), now.getMonth() - i, 1);
                    const monthKey = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
                    months.push(date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' }));
                    monthlyStock[monthKey] = 0;
                }

                // Calculate stock per month (simplified - based on current stock of products created in that month)
                productsWithDates.forEach(product => {
                    if (product.create_date) {
                        try {
                            const createDate = new Date(product.create_date);
                            const monthKey = `${createDate.getFullYear()}-${String(createDate.getMonth() + 1).padStart(2, '0')}`;
                            if (monthlyStock.hasOwnProperty(monthKey)) {
                                monthlyStock[monthKey] += product.qty_available || 0;
                            }
                        } catch (e) {
                            // Skip invalid dates
                        }
                    }
                });

                for (let i = 11; i >= 0; i--) {
                    const date = new Date(now.getFullYear(), now.getMonth() - i, 1);
                    const monthKey = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
                    stockData.push(monthlyStock[monthKey] || 0);
                }

                this.state.chartData.stockTrends = {
                    labels: months,
                    data: stockData,
                };
            } catch (e) {
                console.warn("⚠️ Could not load stock trends:", e);
                const months = [];
                for (let i = 11; i >= 0; i--) {
                    const date = new Date(new Date().getFullYear(), new Date().getMonth() - i, 1);
                    months.push(date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' }));
                }
                this.state.chartData.stockTrends = {
                    labels: months,
                    data: new Array(12).fill(0),
                };
            }

            // 4. Profitability Analysis (Margin by Product)
            try {
                const profitabilityData = this.state.productsData
                    .filter(p => p.listPrice > 0 && p.costPrice > 0)
                    .map(p => ({
                        name: p.name,
                        margin: ((p.listPrice - p.costPrice) / p.listPrice) * 100,
                        profit: p.listPrice - p.costPrice,
                    }))
                    .sort((a, b) => b.margin - a.margin)
                    .slice(0, 10);

                this.state.chartData.profitabilityAnalysis = {
                    labels: profitabilityData.map(p => p.name.length > 20 ? p.name.substring(0, 20) + '...' : p.name),
                    margins: profitabilityData.map(p => Math.round(p.margin * 100) / 100),
                    profits: profitabilityData.map(p => p.profit),
                };
            } catch (e) {
                console.warn("⚠️ Could not load profitability analysis:", e);
                this.state.chartData.profitabilityAnalysis = {
                    labels: [],
                    margins: [],
                    profits: [],
                };
            }
        } catch (error) {
            console.error("❌ Error loading chart data:", error);
            this.state.chartData = {
                categoryDistribution: { labels: ["Uncategorized"], data: [0] },
                priceRangeDistribution: { labels: [], data: [] },
                stockTrends: { labels: [], data: [] },
                profitabilityAnalysis: { labels: [], margins: [], profits: [] },
            };
        }
    }

    /**
     * Load product analytics (fast/slow movers, dead stock)
     */
    async loadProductAnalytics() {
        try {
            // Fast Movers (products with high sales in date range)
            // Lower threshold to 5 units or top 10 by revenue if date range has sales
            if (this.state.bestSellingProducts.length > 0) {
                // Get top products by quantity (at least 1 unit) or by revenue
                this.state.fastMovers = this.state.bestSellingProducts
                    .filter(p => p.qty > 0) // At least 1 unit sold
                    .sort((a, b) => {
                        // Sort by quantity first, then by revenue
                        if (b.qty !== a.qty) return b.qty - a.qty;
                        return b.revenue - a.revenue;
                    })
                    .slice(0, 10);
            } else {
                // If no sales in date range, show products with highest stock (potential fast movers)
                this.state.fastMovers = this.state.productsData
                    .filter(p => p.active && p.qtyAvailable > 0)
                    .sort((a, b) => b.qtyAvailable - a.qtyAvailable)
                    .slice(0, 5)
                    .map(p => ({
                        id: p.id,
                        name: p.name,
                        qty: 0,
                        revenue: 0,
                    }));
            }

            // Slow Movers (products with low or no sales)
            try {
                const allProductIds = new Set(this.state.productsData.map(p => p.id));
                const sellingProductIds = new Set(this.state.bestSellingProducts.map(p => p.id));
                
                this.state.slowMovers = this.state.productsData
                    .filter(p => {
                        // Products that are active and either:
                        // 1. Not in best selling list (no sales), OR
                        // 2. In best selling but with very low quantity (qty < 2)
                        if (!p.active) return false;
                        if (!sellingProductIds.has(p.id)) return true;
                        const sellingProduct = this.state.bestSellingProducts.find(sp => sp.id === p.id);
                        return sellingProduct && sellingProduct.qty < 2;
                    })
                    .slice(0, 10);
            } catch (e) {
                console.warn("⚠️ Could not calculate slow movers:", e);
                this.state.slowMovers = [];
            }

            // Dead Stock (products with no sales and high stock)
            try {
                const sellingProductIds = new Set(this.state.bestSellingProducts.map(p => p.id));
                this.state.deadStock = this.state.productsData
                    .filter(p => {
                        // No sales AND stock >= 5 (lowered threshold from 10)
                        return !sellingProductIds.has(p.id) && 
                               p.qtyAvailable >= 5 && 
                               p.active &&
                               p.type === 'product'; // Only physical products
                    })
                    .sort((a, b) => b.qtyAvailable - a.qtyAvailable)
                    .slice(0, 10);
            } catch (e) {
                console.warn("⚠️ Could not calculate dead stock:", e);
                this.state.deadStock = [];
            }
        } catch (error) {
            console.error("❌ Error loading product analytics:", error);
            this.state.fastMovers = [];
            this.state.slowMovers = [];
            this.state.deadStock = [];
        }
    }

    /**
     * Render all charts
     */
    renderCharts() {
        if (!window.Chart) {
            console.warn("Chart.js not available");
            setTimeout(() => this.renderCharts(), 100);
            return;
        }

        // 1. Category Distribution Pie Chart
        if (this.state.chartData.categoryDistribution && this.categoryChartRef.el) {
            const ctx = this.categoryChartRef.el.getContext('2d');
            if (this.categoryChart) this.categoryChart.destroy();
            
            this.categoryChart = new window.Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: this.state.chartData.categoryDistribution.labels,
                    datasets: [{
                        data: this.state.chartData.categoryDistribution.data,
                        backgroundColor: [
                            '#667eea', '#f093fb', '#4facfe', '#43e97b',
                            '#fa709a', '#fee140', '#30cfd0', '#330867',
                        ],
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'right' },
                    },
                },
            });
        }

        // 2. Price Range Distribution Bar Chart
        if (this.state.chartData.priceRangeDistribution && this.priceRangeChartRef.el) {
            const ctx = this.priceRangeChartRef.el.getContext('2d');
            if (this.priceRangeChart) this.priceRangeChart.destroy();
            
            this.priceRangeChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.chartData.priceRangeDistribution.labels,
                    datasets: [{
                        label: 'Products',
                        data: this.state.chartData.priceRangeDistribution.data,
                        backgroundColor: 'rgba(102, 126, 234, 0.8)',
                        borderColor: '#667eea',
                        borderWidth: 1,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'top' },
                    },
                    scales: {
                        y: { beginAtZero: true },
                    },
                },
            });
        }

        // 3. Stock Trends Line Chart
        if (this.state.chartData.stockTrends && this.stockTrendsChartRef.el) {
            const ctx = this.stockTrendsChartRef.el.getContext('2d');
            if (this.stockTrendsChart) this.stockTrendsChart.destroy();
            
            this.stockTrendsChart = new window.Chart(ctx, {
                type: 'line',
                data: {
                    labels: this.state.chartData.stockTrends.labels,
                    datasets: [{
                        label: 'Stock Quantity',
                        data: this.state.chartData.stockTrends.data,
                        borderColor: '#43e97b',
                        backgroundColor: 'rgba(67, 233, 123, 0.1)',
                        tension: 0.4,
                        fill: true,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'top' },
                    },
                    scales: {
                        y: { beginAtZero: true },
                    },
                },
            });
        }

        // 4. Profitability Analysis Bar Chart
        if (this.state.chartData.profitabilityAnalysis && this.profitabilityChartRef.el && this.state.chartData.profitabilityAnalysis.labels.length > 0) {
            const ctx = this.profitabilityChartRef.el.getContext('2d');
            if (this.profitabilityChart) this.profitabilityChart.destroy();
            
            this.profitabilityChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.chartData.profitabilityAnalysis.labels,
                    datasets: [{
                        label: 'Margin %',
                        data: this.state.chartData.profitabilityAnalysis.margins,
                        backgroundColor: 'rgba(250, 112, 154, 0.8)',
                        borderColor: '#fa709a',
                        borderWidth: 1,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true, position: 'top' },
                    },
                    scales: {
                        y: { 
                            beginAtZero: true,
                            ticks: {
                                callback: function(value) {
                                    return value + '%';
                                }
                            }
                        },
                    },
                },
            });
        }
    }

    /**
     * Filter products based on search and filters
     */
    get filteredProductsData() {
        let filtered = [...this.state.productsData];
        
        // Search filter
        if (this.state.searchTerm) {
            const term = this.state.searchTerm.toLowerCase();
            filtered = filtered.filter(product => 
                product.name.toLowerCase().includes(term) ||
                (product.sku && product.sku.toLowerCase().includes(term)) ||
                product.category.toLowerCase().includes(term)
            );
        }
        
        // Category filter
        if (this.state.filterCategory !== 'all') {
            filtered = filtered.filter(product => {
                if (this.state.filterCategory === 'uncategorized') {
                    return !product.category || product.category === "Uncategorized";
                }
                return product.category === this.state.filterCategory;
            });
        }
        
        // Price range filter
        if (this.state.filterPriceRange !== 'all') {
            filtered = filtered.filter(product => {
                const price = product.listPrice || 0;
                if (this.state.filterPriceRange === '0-50') return price >= 0 && price < 50;
                if (this.state.filterPriceRange === '50-100') return price >= 50 && price < 100;
                if (this.state.filterPriceRange === '100-500') return price >= 100 && price < 500;
                if (this.state.filterPriceRange === '500-1000') return price >= 500 && price < 1000;
                if (this.state.filterPriceRange === '1000+') return price >= 1000;
                return true;
            });
        }
        
        // Stock level filter
        if (this.state.filterStockLevel !== 'all') {
            filtered = filtered.filter(product => {
                const qty = product.qtyAvailable || 0;
                if (this.state.filterStockLevel === 'out') return qty === 0;
                if (this.state.filterStockLevel === 'low') return qty > 0 && qty < 5;
                if (this.state.filterStockLevel === 'medium') return qty >= 5 && qty < 50;
                if (this.state.filterStockLevel === 'high') return qty >= 50;
                return true;
            });
        }
        
        return filtered;
    }

    /**
     * Handle search input
     */
    onSearchInput(ev) {
        this.state.searchTerm = ev.target.value;
    }

    /**
     * Handle filter changes
     */
    onFilterChange(filterType, value) {
        if (filterType === 'category') {
            this.state.filterCategory = value;
        } else if (filterType === 'priceRange') {
            this.state.filterPriceRange = value;
        } else if (filterType === 'stockLevel') {
            this.state.filterStockLevel = value;
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

ProductsDashboard.components = { DashboardControls };

ProductsDashboard.template = xml`
    <div class="ult_users_dashboard_container">
        <div class="ult_users_dashboard_header">
            <h1>Tableau de bord Produits</h1>
            <div class="ult_users_dashboard_actions">
                <button class="btn btn-primary" t-on-click="refreshData">Actualiser</button>
                <button class="btn btn-success" t-on-click="createProduct">Ajouter un produit</button>
                <button class="btn btn-info" t-on-click="openProductsList">Ouvrir la liste complète</button>
            </div>
        </div>

        <!-- Dashboard Controls (Date Filter, Export, Theme) -->
        <DashboardControls 
            onDateRangeChange="(dateRange) => this.onDateRangeChange(dateRange)"
            onExport="(format) => this.onExport(format)"
            exportFilename="products_dashboard"/>

        <div class="ult_users_dashboard_content" t-if="!state.loading">
            <!-- Produits - Indicateurs globaux -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Analytique Produits</h2>
                <div class="ult_users_analytics_grid">
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon total">
                            <i class="fa fa-boxes"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Produits au total</div>
                            <div class="ult_users_analytics_value" t-esc="state.productsAnalytics.totalProducts"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon active">
                            <i class="fa fa-check-circle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Produits actifs</div>
                            <div class="ult_users_analytics_value" t-esc="state.productsAnalytics.activeProducts"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon inactive">
                            <i class="fa fa-archive"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Produits archivés</div>
                            <div class="ult_users_analytics_value" t-esc="state.productsAnalytics.archivedProducts"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon admin">
                            <i class="fa fa-layer-group"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Stock total (Qté)</div>
                            <div class="ult_users_analytics_value" t-esc="DashboardUtils.formatNumber(state.productsAnalytics.totalStockQty, 2)"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon portal">
                            <i class="fa fa-tag"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Prix de vente moyen</div>
                            <div class="ult_users_analytics_value" t-esc="DashboardUtils.formatCurrency(state.productsAnalytics.avgSalePrice)"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon internal">
                            <i class="fa fa-balance-scale"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Coût moyen</div>
                            <div class="ult_users_analytics_value" t-esc="DashboardUtils.formatCurrency(state.productsAnalytics.avgCostPrice)"/>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Charts Section -->
            <div class="ult_users_charts_grid">
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">Category Distribution</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="categoryChart"></canvas>
                    </div>
                </div>
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">Price Range Distribution</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="priceRangeChart"></canvas>
                    </div>
                </div>
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">Stock Trends (Last 12 Months)</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="stockTrendsChart"></canvas>
                    </div>
                </div>
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">Top 10 Products by Profitability Margin</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="profitabilityChart"></canvas>
                    </div>
                </div>
            </div>

            <!-- Product Analytics: Fast/Slow Movers, Dead Stock -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Product Analytics</h2>
                <div class="ult_users_analytics_grid" style="grid-template-columns: repeat(3, 1fr);">
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon active">
                            <i class="fa fa-rocket"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Fast Movers</div>
                            <div class="ult_users_analytics_value" t-esc="state.fastMovers.length"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon inactive">
                            <i class="fa fa-turtle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Slow Movers</div>
                            <div class="ult_users_analytics_value" t-esc="state.slowMovers.length"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon admin">
                            <i class="fa fa-skull"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Dead Stock</div>
                            <div class="ult_users_analytics_value" t-esc="state.deadStock.length"/>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Fast Movers -->
            <div class="ult_users_section" t-if="state.fastMovers.length > 0">
                <h2 class="ult_users_section_title">Fast Movers (High Sales)</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Quantity Sold</th>
                                <th>Revenue</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.fastMovers" t-as="fm" t-key="fm.id">
                                <tr>
                                    <td t-esc="fm.name"/>
                                    <td t-esc="DashboardUtils.formatNumber(fm.qty, 2)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(fm.revenue)"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Slow Movers -->
            <div class="ult_users_section" t-if="state.slowMovers.length > 0">
                <h2 class="ult_users_section_title">Slow Movers (Low/No Sales)</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Category</th>
                                <th>Stock Available</th>
                                <th>List Price</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.slowMovers" t-as="sm" t-key="sm.id">
                                <tr>
                                    <td t-esc="sm.name"/>
                                    <td t-esc="sm.category"/>
                                    <td t-esc="DashboardUtils.formatNumber(sm.qtyAvailable, 2)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(sm.listPrice)"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Dead Stock -->
            <div class="ult_users_section" t-if="state.deadStock.length > 0">
                <h2 class="ult_users_section_title">Dead Stock (No Sales, High Stock)</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Category</th>
                                <th>Stock Available</th>
                                <th>List Price</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.deadStock" t-as="ds" t-key="ds.id">
                                <tr class="ult_failed_login_row">
                                    <td t-esc="ds.name"/>
                                    <td t-esc="ds.category"/>
                                    <td t-esc="DashboardUtils.formatNumber(ds.qtyAvailable, 2)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(ds.listPrice)"/>
                                    <td>
                                        <button class="btn btn-xs btn-info" t-on-click="() => this.openProductForm(ds.id)">
                                            <i class="fa fa-eye"></i> View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Liste des produits (CRUD) -->
            <div class="ult_users_section">
                <div class="ult_users_section_header">
                    <h2 class="ult_users_section_title">Liste des produits (CRUD)</h2>
                    <div class="ult_users_section_actions">
                        <button class="btn btn-sm btn-primary" t-on-click="openAllProducts">
                            <i class="fa fa-list"></i> Voir tout
                        </button>
                    </div>
                </div>
                
                <!-- Advanced Filters -->
                <div class="ult_users_filters">
                    <div class="ult_filter_group">
                        <label>Search:</label>
                        <input type="text" 
                               class="form-control ult_search_input" 
                               placeholder="Search by name, SKU, or category..."
                               t-att-value="state.searchTerm"
                               t-on-input="(ev) => this.onSearchInput(ev)"/>
                    </div>
                    <div class="ult_filter_group">
                        <label>Category:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterCategory"
                                t-on-change="(ev) => this.onFilterChange('category', ev.target.value)">
                            <option value="all">All Categories</option>
                            <option value="uncategorized">Uncategorized</option>
                            <t t-foreach="state.categories" t-as="cat" t-key="cat.id">
                                <option t-att-value="cat.name" t-esc="cat.name"/>
                            </t>
                        </select>
                    </div>
                    <div class="ult_filter_group">
                        <label>Price Range:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterPriceRange"
                                t-on-change="(ev) => this.onFilterChange('priceRange', ev.target.value)">
                            <option value="all">All Prices</option>
                            <option value="0-50">0 - 50</option>
                            <option value="50-100">50 - 100</option>
                            <option value="100-500">100 - 500</option>
                            <option value="500-1000">500 - 1000</option>
                            <option value="1000+">1000+</option>
                        </select>
                    </div>
                    <div class="ult_filter_group">
                        <label>Stock Level:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterStockLevel"
                                t-on-change="(ev) => this.onFilterChange('stockLevel', ev.target.value)">
                            <option value="all">All Levels</option>
                            <option value="out">Out of Stock</option>
                            <option value="low">Low (1-4)</option>
                            <option value="medium">Medium (5-49)</option>
                            <option value="high">High (50+)</option>
                        </select>
                    </div>
                </div>

                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Nom</th>
                                <th>Référence</th>
                                <th>Catégorie</th>
                                <th>Type</th>
                                <th>Prix de vente</th>
                                <th>Coût</th>
                                <th>Stock dispo.</th>
                                <th>Actif</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="filteredProductsData" t-as="product" t-key="product.id">
                                <tr>
                                    <td t-esc="product.name"/>
                                    <td t-esc="product.sku"/>
                                    <td t-esc="product.category"/>
                                    <td t-esc="product.type"/>
                                    <td t-esc="DashboardUtils.formatCurrency(product.listPrice)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(product.costPrice)"/>
                                    <td t-esc="DashboardUtils.formatNumber(product.qtyAvailable, 2)"/>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="product.active"
                                               t-on-change="(ev) => this.toggleActive(product, ev.target.checked)"/>
                                    </td>
                                    <td>
                                        <div class="ult_users_action_buttons">
                                            <button class="btn btn-xs btn-primary"
                                                    t-on-click="() => this.editProduct(product.id)"
                                                    title="Edit Product">
                                                <i class="fa fa-edit"></i> Modifier
                                            </button>
                                            <button class="btn btn-xs btn-info"
                                                    t-on-click="() => this.openProductForm(product.id)"
                                                    title="View Product">
                                                <i class="fa fa-eye"></i> Voir
                                            </button>
                                        </div>
                                    </td>
                                </tr>
                            </t>
                            <tr t-if="filteredProductsData.length === 0">
                                <td colspan="9" class="ult_users_empty">Aucun produit trouvé</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Meilleures ventes -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Meilleurs produits vendus</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Produit</th>
                                <th>Qté vendue</th>
                                <th>Chiffre d'affaires</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.bestSellingProducts" t-as="bp" t-key="bp.id">
                                <tr>
                                    <td t-esc="bp.name"/>
                                    <td t-esc="DashboardUtils.formatNumber(bp.qty, 2)"/>
                                    <td t-esc="DashboardUtils.formatCurrency(bp.revenue)"/>
                                </tr>
                            </t>
                            <tr t-if="state.bestSellingProducts.length === 0">
                                <td colspan="3" class="ult_users_empty">Aucune vente récente</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Produits bientôt en rupture -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Produits bientôt en rupture</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Produit</th>
                                <th>Référence</th>
                                <th>Catégorie</th>
                                <th>Stock disponible</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.lowStockProducts" t-as="lp" t-key="lp.id">
                                <tr>
                                    <td t-esc="lp.name"/>
                                    <td t-esc="lp.sku"/>
                                    <td t-esc="lp.category"/>
                                    <td t-esc="DashboardUtils.formatNumber(lp.qtyAvailable, 2)"/>
                                </tr>
                            </t>
                            <tr t-if="state.lowStockProducts.length === 0">
                                <td colspan="4" class="ult_users_empty">Aucun produit proche de la rupture</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <div class="ult_users_dashboard_loading" t-if="state.loading">
            <div class="ult_users_loading_spinner"></div>
            <p>Loading products data...</p>
        </div>
    </div>
`;


