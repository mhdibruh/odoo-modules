/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

export class ProductsDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        this.state = useState({
            loading: true,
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
        });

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
        } catch (error) {
            console.error("❌ Error loading products data:", error);
        } finally {
            this.state.loading = false;
        }
    }

    async loadProductsAnalytics() {
        try {
            console.log("🔵 Loading products analytics...");

            const totalProducts = await this.orm.searchCount("product.product", []);
            const activeProducts = await this.orm.searchCount("product.product", [["active", "=", true]]);
            const archivedProducts = totalProducts - activeProducts;

            // Get basic price & stock info for analytics (limited for performance)
            const products = await this.orm.searchRead(
                "product.product",
                [["active", "=", true]],
                ["list_price", "standard_price", "qty_available"],
                { limit: 500 }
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

            const avgSalePrice = pricedCount > 0 ? totalSalePrice / pricedCount : 0;
            const avgCostPrice = pricedCount > 0 ? totalCostPrice / pricedCount : 0;

            this.state.productsAnalytics = {
                totalProducts,
                activeProducts,
                archivedProducts,
                totalStockQty,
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

            this.state.productsData = products.map(p => ({
                id: p.id,
                name: p.name || "N/A",
                sku: p.default_code || "",
                category: p.categ_id ? p.categ_id[1] : "Uncategorized",
                type: p.type || "product",
                listPrice: p.list_price || 0,
                costPrice: p.standard_price || 0,
                qtyAvailable: p.qty_available || 0,
                active: !!p.active,
            }));

            console.log("✅ Products list loaded:", this.state.productsData.length, "products");
        } catch (error) {
            console.error("❌ Error loading products list:", error);
            this.state.productsData = [];
        }
    }

    async loadProductsInsights() {
        try {
            console.log("🔵 Chargement des insights produits (meilleures ventes, stocks bas)...");

            // 1) Meilleures ventes - Use optimized backend endpoint (read_group)
            try {
                const result = await this.rpc("/dashboard/get_top_products", {
                    limit: 10,
                    days: 30
                });

                if (result && result.success && result.data) {
                    const bestSellingProducts = result.data.map(g => ({
                        id: g.product_id ? g.product_id[0] : null,
                        name: g.product_id ? g.product_id[1] : "Unknown",
                        qty: g.product_uom_qty || 0,
                        revenue: g.price_subtotal || 0,
                    })).filter(p => p.id !== null);

                    this.state.bestSellingProducts = bestSellingProducts;
                } else {
                    console.warn("⚠️ Top products endpoint returned no data, using fallback");
                    this.state.bestSellingProducts = [];
                }
            } catch (rpcError) {
                console.warn("⚠️ Error calling optimized endpoint, using fallback:", rpcError);
                // Fallback: use limited query
                const orderLines = await this.orm.searchRead(
                    "sale.order.line",
                    [["order_id.state", "in", ["sale", "done"]]],
                    ["product_id", "product_uom_qty", "price_subtotal"],
                    { limit: 1000 }  // Reduced from 5000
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

                this.state.bestSellingProducts = Object.values(bestSellingMap)
                    .sort((a, b) => b.revenue - a.revenue)
                    .slice(0, 10);
            }

            // 2) Produits bientôt en rupture (stock disponible < seuil) - Already optimized
            const lowStockProductsRaw = await this.orm.searchRead(
                "product.product",
                [["active", "=", true], ["qty_available", ">", 0], ["qty_available", "<", 5]],
                ["name", "default_code", "categ_id", "qty_available"],
                { limit: 5, order: "qty_available asc" }
            );

            const lowStockProducts = lowStockProductsRaw.map(p => ({
                id: p.id,
                name: p.name || "N/A",
                sku: p.default_code || "",
                category: p.categ_id ? p.categ_id[1] : "Sans catégorie",
                qtyAvailable: p.qty_available || 0,
            }));

            this.state.lowStockProducts = lowStockProducts;

            console.log("✅ Insights produits chargés :", {
                bestSelling: this.state.bestSellingProducts.length,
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

    get DashboardUtils() {
        return DashboardUtils;
    }
}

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

            <!-- Liste des produits (CRUD) -->
            <div class="ult_users_section">
                <div class="ult_users_section_header">
                    <h2 class="ult_users_section_title">Liste des produits (CRUD)</h2>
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
                            <t t-foreach="state.productsData" t-as="product" t-key="product.id">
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
                            <tr t-if="state.productsData.length === 0">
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


