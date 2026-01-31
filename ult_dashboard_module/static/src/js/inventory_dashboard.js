/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Inventory Dashboard Component
 * Displays stock levels, reorder alerts, and stock movement tracking
 */
export class InventoryDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        
        this.state = useState({
            loading: true,
            inventorySummary: {
                totalProducts: 0,
                inStock: 0,
                outOfStock: 0,
                lowStock: 0,
                totalValue: 0,
            },
            lowStockProducts: [],
            stockMovements: [],
            topProducts: [],
            stockAlerts: [],
        });

        onMounted(() => {
            this.loadInventoryData();
        });
    }

    async loadInventoryData() {
        try {
            this.state.loading = true;
            await Promise.all([
                this.loadInventorySummary(),
                this.loadLowStockProducts(),
                this.loadStockMovements(),
                this.loadTopProducts(),
            ]);
        } catch (error) {
            // Silently fail - inventory might not be available
        } finally {
            this.state.loading = false;
        }
    }

    async loadInventorySummary() {
        try {
            // Check if stock.quant model exists
            const hasStock = await this.checkModelExists('stock.quant');
            if (!hasStock) {
                return;
            }

            const quants = await this.orm.searchRead(
                'stock.quant',
                [['quantity', '>', 0]],
                ['product_id', 'quantity', 'location_id'],
                { limit: 1000 }
            );

            const productMap = new Map();
            let totalValue = 0;
            let inStockCount = 0;
            let outOfStockCount = 0;
            let lowStockCount = 0;

            for (const quant of quants) {
                if (quant.product_id && quant.product_id.length >= 2) {
                    const productId = quant.product_id[0];
                    const productName = quant.product_id[1];
                    const qty = quant.quantity || 0;

                    if (!productMap.has(productId)) {
                        productMap.set(productId, {
                            id: productId,
                            name: productName,
                            totalQty: 0,
                            locations: [],
                        });
                    }

                    const product = productMap.get(productId);
                    product.totalQty += qty;
                    product.locations.push({
                        location: quant.location_id ? quant.location_id[1] : 'Unknown',
                        qty: qty,
                    });
                }
            }

            // Get product costs for valuation
            const productIds = Array.from(productMap.keys());
            if (productIds.length > 0) {
                const products = await this.orm.searchRead(
                    'product.product',
                    [['id', 'in', productIds]],
                    ['id', 'standard_price'],
                    { limit: 1000 }
                );

                const priceMap = new Map();
                products.forEach(p => {
                    priceMap.set(p.id, p.standard_price || 0);
                });

                productMap.forEach((product, productId) => {
                    const price = priceMap.get(productId) || 0;
                    totalValue += product.totalQty * price;

                    if (product.totalQty > 0) {
                        inStockCount++;
                        // Check if low stock (assuming threshold of 10)
                        if (product.totalQty < 10) {
                            lowStockCount++;
                        }
                    } else {
                        outOfStockCount++;
                    }
                });
            }

            this.state.inventorySummary = {
                totalProducts: productMap.size,
                inStock: inStockCount,
                outOfStock: outOfStockCount,
                lowStock: lowStockCount,
                totalValue: totalValue,
            };
        } catch (error) {
            // Silently fail
        }
    }

    async loadLowStockProducts() {
        try {
            const hasStock = await this.checkModelExists('stock.quant');
            if (!hasStock) {
                this.state.lowStockProducts = [];
                return;
            }

            const quants = await this.orm.searchRead(
                'stock.quant',
                [['quantity', '>', 0], ['quantity', '<', 10]],
                ['product_id', 'quantity', 'location_id'],
                { limit: 50, order: 'quantity asc' }
            );

            const productMap = new Map();
            quants.forEach(quant => {
                if (quant.product_id && quant.product_id.length >= 2) {
                    const productId = quant.product_id[0];
                    const productName = quant.product_id[1];
                    const qty = quant.quantity || 0;

                    if (!productMap.has(productId)) {
                        productMap.set(productId, {
                            id: productId,
                            name: productName,
                            totalQty: 0,
                        });
                    }

                    productMap.get(productId).totalQty += qty;
                }
            });

            this.state.lowStockProducts = Array.from(productMap.values())
                .sort((a, b) => a.totalQty - b.totalQty)
                .slice(0, 10);
        } catch (error) {
            this.state.lowStockProducts = [];
        }
    }

    async loadStockMovements() {
        try {
            const hasMovements = await this.checkModelExists('stock.move');
            if (!hasMovements) {
                this.state.stockMovements = [];
                return;
            }

            const moves = await this.orm.searchRead(
                'stock.move',
                [['state', '=', 'done']],
                ['product_id', 'product_uom_qty', 'location_id', 'location_dest_id', 'date', 'picking_id'],
                { limit: 20, order: 'date desc' }
            );

            this.state.stockMovements = moves.map(move => ({
                id: move.id,
                product: move.product_id ? move.product_id[1] : 'Unknown',
                quantity: move.product_uom_qty || 0,
                from: move.location_id ? move.location_id[1] : 'Unknown',
                to: move.location_dest_id ? move.location_dest_id[1] : 'Unknown',
                date: move.date ? move.date.split(' ')[0] : 'N/A',
                picking: move.picking_id ? move.picking_id[1] : 'N/A',
            }));
        } catch (error) {
            this.state.stockMovements = [];
        }
    }

    async loadTopProducts() {
        try {
            const hasStock = await this.checkModelExists('stock.quant');
            if (!hasStock) {
                this.state.topProducts = [];
                return;
            }

            const quants = await this.orm.searchRead(
                'stock.quant',
                [['quantity', '>', 0]],
                ['product_id', 'quantity'],
                { limit: 500 }
            );

            const productMap = new Map();
            quants.forEach(quant => {
                if (quant.product_id && quant.product_id.length >= 2) {
                    const productId = quant.product_id[0];
                    const productName = quant.product_id[1];
                    const qty = quant.quantity || 0;

                    if (!productMap.has(productId)) {
                        productMap.set(productId, {
                            id: productId,
                            name: productName,
                            totalQty: 0,
                        });
                    }

                    productMap.get(productId).totalQty += qty;
                }
            });

            this.state.topProducts = Array.from(productMap.values())
                .sort((a, b) => b.totalQty - a.totalQty)
                .slice(0, 10);
        } catch (error) {
            this.state.topProducts = [];
        }
    }

    async checkModelExists(modelName) {
        try {
            await this.orm.searchCount(modelName, [], { limit: 1 });
            return true;
        } catch (error) {
            return false;
        }
    }

    async openStockView() {
        try {
            await this.action.doAction({
                type: 'ir.actions.act_window',
                name: 'Inventaire',
                res_model: 'stock.quant',
                views: [[false, 'tree'], [false, 'form']],
                target: 'current',
            });
        } catch (error) {
            // Silently fail
        }
    }

    async openProduct(productId) {
        try {
            await this.action.doAction({
                type: 'ir.actions.act_window',
                name: 'Produit',
                res_model: 'product.product',
                res_id: productId,
                views: [[false, 'form']],
                target: 'current',
            });
        } catch (error) {
            // Silently fail
        }
    }

    getStockStatusClass(qty) {
        if (qty === 0) return 'ult_stock_out';
        if (qty < 10) return 'ult_stock_low';
        return 'ult_stock_ok';
    }

    getStockStatusLabel(qty) {
        if (qty === 0) return 'Rupture';
        if (qty < 10) return 'Stock faible';
        return 'En stock';
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

InventoryDashboard.template = xml`
    <div class="ult_inventory_dashboard">
        <div class="ult_dashboard_page_header">
            <h1><i class="fa fa-cubes"></i> Inventaire</h1>
            <button class="btn btn-primary" t-on-click="openStockView">
                <i class="fa fa-list"></i> Voir tout l'inventaire
            </button>
        </div>

        <div class="ult_inventory_content" t-if="!state.loading">
            <!-- Inventory Summary KPIs -->
            <div class="ult_inventory_kpis">
                <div class="ult_inventory_kpi_card">
                    <div class="ult_inventory_kpi_icon"><i class="fa fa-cubes"></i></div>
                    <div class="ult_inventory_kpi_content">
                        <div class="ult_inventory_kpi_label">Total Produits</div>
                        <div class="ult_inventory_kpi_value" t-esc="state.inventorySummary.totalProducts"/>
                    </div>
                </div>
                <div class="ult_inventory_kpi_card ult_inventory_kpi_success">
                    <div class="ult_inventory_kpi_icon"><i class="fa fa-check-circle"></i></div>
                    <div class="ult_inventory_kpi_content">
                        <div class="ult_inventory_kpi_label">En Stock</div>
                        <div class="ult_inventory_kpi_value" t-esc="state.inventorySummary.inStock"/>
                    </div>
                </div>
                <div class="ult_inventory_kpi_card ult_inventory_kpi_warning">
                    <div class="ult_inventory_kpi_icon"><i class="fa fa-exclamation-triangle"></i></div>
                    <div class="ult_inventory_kpi_content">
                        <div class="ult_inventory_kpi_label">Stock Faible</div>
                        <div class="ult_inventory_kpi_value" t-esc="state.inventorySummary.lowStock"/>
                    </div>
                </div>
                <div class="ult_inventory_kpi_card ult_inventory_kpi_danger">
                    <div class="ult_inventory_kpi_icon"><i class="fa fa-times-circle"></i></div>
                    <div class="ult_inventory_kpi_content">
                        <div class="ult_inventory_kpi_label">Rupture de Stock</div>
                        <div class="ult_inventory_kpi_value" t-esc="state.inventorySummary.outOfStock"/>
                    </div>
                </div>
                <div class="ult_inventory_kpi_card ult_inventory_kpi_info">
                    <div class="ult_inventory_kpi_icon"><i class="fa fa-money"></i></div>
                    <div class="ult_inventory_kpi_content">
                        <div class="ult_inventory_kpi_label">Valeur Totale</div>
                        <div class="ult_inventory_kpi_value" t-esc="this.DashboardUtils.formatCurrency(state.inventorySummary.totalValue)"/>
                    </div>
                </div>
            </div>

            <!-- Low Stock Products -->
            <div class="ult_inventory_section">
                <div class="ult_inventory_section_header">
                    <h2><i class="fa fa-exclamation-triangle"></i> Produits à Stock Faible</h2>
                </div>
                <div class="ult_inventory_table_container" t-if="state.lowStockProducts.length > 0">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Produit</th>
                                <th>Quantité</th>
                                <th>Statut</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.lowStockProducts" t-as="product" t-key="product.id">
                                <tr>
                                    <td t-esc="product.name"/>
                                    <td t-esc="this.DashboardUtils.formatNumber(product.totalQty, 0)"/>
                                    <td>
                                        <span class="ult_stock_badge" t-att-class="getStockStatusClass(product.totalQty)">
                                            <t t-esc="getStockStatusLabel(product.totalQty)"/>
                                        </span>
                                    </td>
                                    <td>
                                        <button class="btn btn-xs btn-link" t-on-click="() => this.openProduct(product.id)">
                                            Voir
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
                <div class="ult_dashboard_empty" t-if="state.lowStockProducts.length === 0">
                    Aucun produit en stock faible
                </div>
            </div>

            <!-- Top Products by Stock -->
            <div class="ult_inventory_section">
                <div class="ult_inventory_section_header">
                    <h2><i class="fa fa-bar-chart"></i> Top Produits par Stock</h2>
                </div>
                <div class="ult_inventory_table_container" t-if="state.topProducts.length > 0">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Produit</th>
                                <th>Quantité</th>
                                <th>Statut</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.topProducts" t-as="product" t-key="product.id">
                                <tr>
                                    <td t-esc="product.name"/>
                                    <td t-esc="this.DashboardUtils.formatNumber(product.totalQty, 0)"/>
                                    <td>
                                        <span class="ult_stock_badge" t-att-class="getStockStatusClass(product.totalQty)">
                                            <t t-esc="getStockStatusLabel(product.totalQty)"/>
                                        </span>
                                    </td>
                                    <td>
                                        <button class="btn btn-xs btn-link" t-on-click="() => this.openProduct(product.id)">
                                            Voir
                                        </button>
                                    </td>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
                <div class="ult_dashboard_empty" t-if="state.topProducts.length === 0">
                    Aucune donnée disponible
                </div>
            </div>

            <!-- Stock Movements -->
            <div class="ult_inventory_section">
                <div class="ult_inventory_section_header">
                    <h2><i class="fa fa-exchange"></i> Mouvements de Stock Récents</h2>
                </div>
                <div class="ult_inventory_table_container" t-if="state.stockMovements.length > 0">
                    <table class="ult_table">
                        <thead>
                            <tr>
                                <th>Produit</th>
                                <th>Quantité</th>
                                <th>De</th>
                                <th>Vers</th>
                                <th>Date</th>
                                <th>Bon de Transfert</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.stockMovements" t-as="movement" t-key="movement.id">
                                <tr>
                                    <td t-esc="movement.product"/>
                                    <td t-esc="this.DashboardUtils.formatNumber(movement.quantity, 2)"/>
                                    <td t-esc="movement.from"/>
                                    <td t-esc="movement.to"/>
                                    <td t-esc="movement.date"/>
                                    <td t-esc="movement.picking"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
                <div class="ult_dashboard_empty" t-if="state.stockMovements.length === 0">
                    Aucun mouvement de stock récent
                </div>
            </div>
        </div>

        <div class="ult_dashboard_loading" t-if="state.loading">
            Chargement des données d'inventaire...
        </div>
    </div>
`;

InventoryDashboard.props = {};

