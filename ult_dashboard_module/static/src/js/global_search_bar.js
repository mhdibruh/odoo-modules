/** @odoo-module **/

import { Component, useState, useRef, onMounted, onWillUnmount } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { xml } from "@odoo/owl";
import { DashboardUtils } from "./dashboard_utils";

/**
 * Global Search Bar Component
 * Provides unified search across products, users, orders, sessions
 */
export class GlobalSearchBar extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.orm = useService("orm");
        this.action = useService("action");
        this.searchInputRef = useRef("globalSearchInput");
        this.previewRef = useRef("previewContainer");
        
        this.state = useState({
            searchTerm: '',
            selectedCategory: null, // 'product', 'user', 'order', 'session'
            showPreview: false,
            loading: false,
            previewResults: {
                products: [],
                users: [],
                orders: [],
                sessions: [],
            },
        });

        // Debounce timer
        this.searchDebounceTimer = null;
        
        onMounted(() => {
            // Close preview when clicking outside
            document.addEventListener('click', this.handleClickOutside.bind(this));
        });
        
        onWillUnmount(() => {
            if (this.searchDebounceTimer) {
                clearTimeout(this.searchDebounceTimer);
            }
            document.removeEventListener('click', this.handleClickOutside.bind(this));
        });
    }

    /**
     * Handle keydown event in search input
     */
    handleSearchKeydown(ev) {
        if (ev.key === 'Enter') {
            const trimmedTerm = this.state.searchTerm ? this.state.searchTerm.trim() : '';
            if (this.state.selectedCategory && trimmedTerm.length >= 2) {
                ev.preventDefault();
                this.performGlobalSearch();
            }
        }
    }

    /**
     * Handle search input with debouncing
     */
    onSearchInput(event) {
        const value = event.target.value;
        this.state.searchTerm = value;
        
        // Update placeholder based on category
        if (this.searchInputRef.el) {
            if (this.state.selectedCategory) {
                this.searchInputRef.el.placeholder = `Search ${this.getCategoryLabel(this.state.selectedCategory)}...`;
            } else {
                this.searchInputRef.el.placeholder = 'Select category: Products, Users, Orders, Sessions...';
            }
        }
        
        // Clear previous timer
        if (this.searchDebounceTimer) {
            clearTimeout(this.searchDebounceTimer);
        }
        
        // Show category selection if no category is selected
        if (!this.state.selectedCategory) {
            this.state.showPreview = value.length > 0;
            return;
        }
        
        if (value.length >= 2 && this.state.selectedCategory) {
            // Show preview after 300ms
            this.searchDebounceTimer = setTimeout(() => {
                this.performGlobalSearch();
            }, 300);
        } else {
            this.state.showPreview = false;
            this.state.previewResults = {
                products: [],
                users: [],
                orders: [],
                sessions: [],
            };
        }
    }

    /**
     * Handle input focus - show category selection
     */
    onInputFocus() {
        if (!this.state.selectedCategory && this.state.searchTerm.length > 0) {
            this.state.showPreview = true;
        }
    }

    /**
     * Select search category
     */
    selectCategory(category) {
        console.log('🔍 selectCategory called:', category);
        this.state.selectedCategory = category;
        this.state.showPreview = true;
        
        // Update placeholder
        if (this.searchInputRef.el) {
            this.searchInputRef.el.placeholder = `Search ${this.getCategoryLabel(category)}...`;
        }
        
        // If there's already a search term, perform search immediately
        const trimmedTerm = this.state.searchTerm ? this.state.searchTerm.trim() : '';
        if (trimmedTerm && trimmedTerm.length >= 2) {
            console.log('🔍 Auto-triggering search after category selection');
            setTimeout(() => this.performGlobalSearch(), 100);
        }
    }

    /**
     * Perform global search in selected category
     */
    async performGlobalSearch() {
        console.log('🔍 performGlobalSearch called');
        const trimmedTerm = this.state.searchTerm ? this.state.searchTerm.trim() : '';
        console.log('🔍 Search term:', trimmedTerm, 'Category:', this.state.selectedCategory);
        
        if (!trimmedTerm || trimmedTerm.length < 2 || !this.state.selectedCategory) {
            console.log('❌ Search conditions not met');
            this.state.showPreview = false;
            this.state.previewResults = {
                products: [],
                users: [],
                orders: [],
                sessions: [],
            };
            return;
        }

        try {
            this.state.loading = true;
            this.state.showPreview = true;
            console.log('🔍 Starting search...');

            const searchTerm = trimmedTerm;
            let results = [];

            // Search only in selected category
            switch (this.state.selectedCategory) {
                case 'product':
                    results = await this.searchProducts(searchTerm);
                    this.state.previewResults = {
                        products: results || [],
                        users: [],
                        orders: [],
                        sessions: [],
                    };
                    break;
                case 'user':
                    results = await this.searchUsers(searchTerm);
                    this.state.previewResults = {
                        products: [],
                        users: results || [],
                        orders: [],
                        sessions: [],
                    };
                    break;
                case 'order':
                    results = await this.searchOrders(searchTerm);
                    this.state.previewResults = {
                        products: [],
                        users: [],
                        orders: results || [],
                        sessions: [],
                    };
                    break;
                case 'session':
                    results = await this.searchSessions(searchTerm);
                    this.state.previewResults = {
                        products: [],
                        users: [],
                        orders: [],
                        sessions: results || [],
                    };
                    break;
            }
        } catch (error) {
            console.error("Error in global search:", error);
            this.state.previewResults = {
                products: [],
                users: [],
                orders: [],
                sessions: [],
            };
        } finally {
            this.state.loading = false;
        }
    }

    /**
     * Search products
     */
    async searchProducts(term) {
        try {
            console.log('🔍 searchProducts called with term:', term);
            
            // Search by name, code, barcode, and lot/serial number separately, then combine and deduplicate
            const searchPromises = [
                // Search by product name
                this.orm.searchRead(
                    "product.product",
                    [['name', 'ilike', term]],
                    ["id", "name", "default_code", "barcode"],
                    { limit: 10 }
                ).catch(e => {
                    console.warn('⚠️ Search by name failed:', e);
                    return [];
                }),
                // Search by product default code
                this.orm.searchRead(
                    "product.product",
                    [['default_code', 'ilike', term]],
                    ["id", "name", "default_code", "barcode"],
                    { limit: 10 }
                ).catch(e => {
                    console.warn('⚠️ Search by code failed:', e);
                    return [];
                }),
                // Search by product barcode (product.product)
                this.orm.searchRead(
                    "product.product",
                    [['barcode', 'ilike', term]],
                    ["id", "name", "default_code", "barcode"],
                    { limit: 10 }
                ).catch(e => {
                    console.warn('⚠️ Search by barcode (product.product) failed:', e);
                    return [];
                }),
                // Search by product template barcode (product.template)
                this.orm.searchRead(
                    "product.template",
                    [['barcode', 'ilike', term]],
                    ["id", "name", "default_code", "barcode"],
                    { limit: 10 }
                ).then(templates => {
                    // Get product.product IDs from templates
                    if (templates.length === 0) return [];
                    const templateIds = templates.map(t => t.id);
                    return this.orm.searchRead(
                        "product.product",
                        [['product_tmpl_id', 'in', templateIds]],
                        ["id", "name", "default_code", "barcode"],
                        { limit: 10 }
                    );
                }).catch(e => {
                    console.warn('⚠️ Search by barcode (product.template) failed:', e);
                    return [];
                }),
                // Search by lot/serial number - find lots first, then get products
                this.searchProductsByLotSerial(term).catch(e => {
                    console.warn('⚠️ Search by lot/serial failed:', e);
                    return [];
                })
            ];
            
            const [byName, byCode, byBarcodeProduct, byBarcodeTemplate, byLotSerial] = await Promise.all(searchPromises);
            
            // Combine and deduplicate by ID
            const productMap = new Map();
            [...byName, ...byCode, ...byBarcodeProduct, ...byBarcodeTemplate, ...byLotSerial].forEach(p => {
                if (!productMap.has(p.id)) {
                    productMap.set(p.id, p);
                }
            });
            
            const products = Array.from(productMap.values()).slice(0, 10);
            
            console.log('🔍 Found products:', products.length);
            return products.map(p => ({
                id: p.id,
                name: p.name,
                code: p.default_code || '',
                barcode: p.barcode || '',
                lotSerial: p.lotSerial || '',
                type: 'product',
            }));
        } catch (e) {
            console.error('❌ Error searching products:', e);
            console.error('❌ Error message:', e.message);
            console.error('❌ Error data:', e.data);
            console.error('❌ Full error:', e);
            return [];
        }
    }

    /**
     * Search products by lot/serial number
     */
    async searchProductsByLotSerial(term) {
        try {
            console.log('🔍 searchProductsByLotSerial called with term:', term);
            
            // Check if stock.lot model exists (for lot/serial numbers)
            let lotModelExists = false;
            try {
                lotModelExists = await this.orm.call("ir.model", "search_count", [[["model", "=", "stock.lot"]]]);
                console.log('🔍 stock.lot model exists:', lotModelExists);
            } catch (modelCheckError) {
                console.warn('⚠️ Error checking stock.lot model:', modelCheckError);
                return [];
            }
            
            if (!lotModelExists) {
                console.log('⚠️ stock.lot model does not exist, skipping lot/serial search');
                return [];
            }

            // Search for lots/serials matching the term (try both 'ilike' and exact match)
            let lots = [];
            try {
                // First try 'ilike' (case-insensitive partial match)
                lots = await this.orm.searchRead(
                    "stock.lot",
                    [['name', 'ilike', term]],
                    ["id", "name", "product_id", "ref"],
                    { limit: 20 }
                );
                console.log('🔍 Found lots with ilike:', lots.length);
                
                // If no results with ilike, try exact match
                if (lots.length === 0) {
                    lots = await this.orm.searchRead(
                        "stock.lot",
                        [['name', '=', term]],
                        ["id", "name", "product_id", "ref"],
                        { limit: 20 }
                    );
                    console.log('🔍 Found lots with exact match:', lots.length);
                }
            } catch (searchError) {
                console.error('❌ Error searching stock.lot:', searchError);
                console.error('❌ Error details:', searchError.message, searchError.data);
                return [];
            }

            if (lots.length === 0) {
                console.log('⚠️ No lots found for term:', term);
                return [];
            }

            console.log('🔍 Lots found:', lots.map(l => ({ id: l.id, name: l.name, product_id: l.product_id })));

            // Get unique product IDs from the lots
            const productIds = [...new Set(lots.map(lot => {
                if (lot.product_id) {
                    // product_id can be [id, name] tuple or just id
                    return Array.isArray(lot.product_id) ? lot.product_id[0] : lot.product_id;
                }
                return null;
            }).filter(id => id !== null))];
            
            console.log('🔍 Product IDs from lots:', productIds);
            
            if (productIds.length === 0) {
                console.log('⚠️ No product IDs found in lots');
                return [];
            }

            // Get products by their IDs
            let products = [];
            try {
                products = await this.orm.searchRead(
                    "product.product",
                    [['id', 'in', productIds]],
                    ["id", "name", "default_code", "barcode"],
                    { limit: 10 }
                );
                console.log('🔍 Products found from lot IDs:', products.length);
            } catch (productError) {
                console.error('❌ Error fetching products:', productError);
                return [];
            }

            // Map lot/serial info to products
            const lotMap = new Map();
            lots.forEach(lot => {
                const productId = lot.product_id ? (Array.isArray(lot.product_id) ? lot.product_id[0] : lot.product_id) : null;
                if (productId) {
                    if (!lotMap.has(productId)) {
                        lotMap.set(productId, []);
                    }
                    lotMap.get(productId).push(lot.name || lot.ref || '');
                }
            });

            const result = products.map(p => ({
                id: p.id,
                name: p.name,
                code: p.default_code || '',
                barcode: p.barcode || '',
                lotSerial: lotMap.get(p.id) ? lotMap.get(p.id).join(', ') : '',
                type: 'product',
            }));
            
            console.log('🔍 Final lot/serial search results:', result);
            return result;
        } catch (e) {
            console.error('❌ Error searching by lot/serial:', e);
            console.error('❌ Error message:', e.message);
            console.error('❌ Error data:', e.data);
            return [];
        }
    }

    /**
     * Search users
     */
    async searchUsers(term) {
        try {
            console.log('🔍 searchUsers called with term:', term);
            const users = await this.orm.searchRead(
                "res.users",
                [
                    '|',
                    ('name', 'ilike', term),
                    ('login', 'ilike', term)
                ],
                ["id", "name", "login"],
                { limit: 10 }
            );
            console.log('🔍 Found users:', users.length);
            return users.map(u => ({
                id: u.id,
                name: u.name,
                login: u.login || '',
                type: 'user',
            }));
        } catch (e) {
            console.error('❌ Error searching users:', e);
            console.error('❌ Error details:', e.message, e.data);
            return [];
        }
    }

    /**
     * Search orders
     */
    async searchOrders(term) {
        try {
            console.log('🔍 searchOrders called with term:', term);
            // Try searching by name first, then by partner name
            const orders = await this.orm.searchRead(
                "sale.order",
                [
                    '|',
                    ('name', 'ilike', term),
                    ('partner_id.name', 'ilike', term)
                ],
                ["id", "name", "partner_id", "amount_total", "date_order"],
                { limit: 10 }
            );
            console.log('🔍 Found orders:', orders.length);
            return orders.map(o => ({
                id: o.id,
                name: o.name,
                partner: o.partner_id ? o.partner_id[1] : '',
                amount: o.amount_total || 0,
                date: o.date_order || '',
                type: 'order',
            }));
        } catch (e) {
            console.error('❌ Error searching orders:', e);
            console.error('❌ Error details:', e.message, e.data);
            return [];
        }
    }

    /**
     * Search POS sessions
     */
    async searchSessions(term) {
        try {
            console.log('🔍 searchSessions called with term:', term);
            // Check if POS module is installed
            const posModelExists = await this.orm.call("ir.model", "search_count", [[["model", "=", "pos.session"]]]);
            if (!posModelExists) {
                console.log('🔍 POS module not installed');
                return [];
            }

            const result = await this.rpc("/dashboard/search_pos_sessions", {
                search_term: term,
                limit: 10,
                offset: 0,
            });

            if (result && result.success && result.data) {
                console.log('🔍 Found sessions:', result.data.length);
                return result.data.map(s => ({
                    id: s.id,
                    name: s.name,
                    user: s.user_name,
                    config: s.config_name,
                    type: 'session',
                }));
            }
            return [];
        } catch (e) {
            console.error('❌ Error searching POS sessions:', e);
            console.error('❌ Error details:', e.message, e.data);
            return [];
        }
    }

    /**
     * Handle click outside to close preview
     */
    handleClickOutside(event) {
        if (this.previewRef.el && !this.previewRef.el.contains(event.target) &&
            this.searchInputRef.el && !this.searchInputRef.el.contains(event.target)) {
            this.state.showPreview = false;
        }
    }

    /**
     * Clear search
     */
    clearSearch() {
        this.state.searchTerm = '';
        this.state.selectedCategory = null;
        this.state.showPreview = false;
        this.state.previewResults = {
            products: [],
            users: [],
            orders: [],
            sessions: [],
        };
        if (this.searchInputRef.el) {
            this.searchInputRef.el.value = '';
        }
        if (this.searchDebounceTimer) {
            clearTimeout(this.searchDebounceTimer);
        }
    }

    /**
     * Get category label
     */
    getCategoryLabel(category) {
        const labels = {
            'product': 'Products',
            'user': 'Users',
            'order': 'Orders',
            'session': 'POS Sessions',
        };
        return labels[category] || category;
    }

    /**
     * Get category icon
     */
    getCategoryIcon(category) {
        const icons = {
            'product': 'fa-box',
            'user': 'fa-user',
            'order': 'fa-file-invoice-dollar',
            'session': 'fa-shopping-cart',
        };
        return icons[category] || 'fa-search';
    }

    /**
     * Handle result click
     */
    async handleResultClick(result) {
        this.state.showPreview = false;
        
        let action = null;
        switch (result.type) {
            case 'product':
                action = {
                    type: 'ir.actions.act_window',
                    name: 'Product',
                    res_model: 'product.product',
                    res_id: result.id,
                    views: [[false, 'form']],
                    target: 'current',
                };
                break;
            case 'user':
                action = {
                    type: 'ir.actions.act_window',
                    name: 'User',
                    res_model: 'res.users',
                    res_id: result.id,
                    views: [[false, 'form']],
                    target: 'current',
                };
                break;
            case 'order':
                action = {
                    type: 'ir.actions.act_window',
                    name: 'Sale Order',
                    res_model: 'sale.order',
                    res_id: result.id,
                    views: [[false, 'form']],
                    target: 'current',
                };
                break;
            case 'session':
                action = {
                    type: 'ir.actions.act_window',
                    name: 'POS Session',
                    res_model: 'pos.session',
                    res_id: result.id,
                    views: [[false, 'form']],
                    target: 'current',
                };
                break;
        }

        if (action) {
            await this.action.doAction(action);
        }
    }

    /**
     * Get total preview results count
     */
    get totalPreviewResults() {
        return this.state.previewResults.products.length +
               this.state.previewResults.users.length +
               this.state.previewResults.orders.length +
               this.state.previewResults.sessions.length;
    }
}

GlobalSearchBar.template = xml`
    <div class="ult_global_search_container">
        <div class="ult_global_search_input_container">
            <i class="fa fa-search ult_global_search_icon"></i>
            <input 
                type="text"
                class="ult_global_search_input"
                t-ref="globalSearchInput"
                placeholder="Select category: Products, Users, Orders, Sessions..."
                t-on-input="onSearchInput"
                t-on-focus="onInputFocus"
                t-on-keydown="(ev) => this.handleSearchKeydown(ev)"
                t-att-value="state.searchTerm"
            />
            <div class="ult_global_search_category_badge" t-if="state.selectedCategory">
                <i t-att-class="'fa ' + getCategoryIcon(state.selectedCategory)"></i>
                <span t-esc="getCategoryLabel(state.selectedCategory)"/>
                <button class="ult_global_search_category_remove" t-on-click.stop="() => { this.state.selectedCategory = null; this.clearSearch(); }" title="Change category">
                    <i class="fa fa-times"></i>
                </button>
            </div>
            <button 
                class="ult_global_search_api_btn"
                t-if="state.searchTerm and state.selectedCategory"
                t-on-click.stop="() => this.performGlobalSearch()"
                title="Search via API">
                <i class="fa fa-search"></i>
            </button>
            <button 
                class="ult_global_search_clear"
                t-if="state.searchTerm"
                t-on-click.stop="clearSearch"
                title="Clear search">
                <i class="fa fa-times"></i>
            </button>
        </div>
        
        <!-- Preview Dropdown -->
        <div class="ult_global_search_preview" t-ref="previewContainer" t-if="state.showPreview">
            <!-- Category Selection -->
            <div class="ult_global_search_category_selection" t-if="!state.selectedCategory">
                <div class="ult_global_search_category_title">
                    <i class="fa fa-filter"></i> What are you searching for?
                </div>
                <div class="ult_global_search_category_buttons">
                    <button class="ult_global_search_category_btn" t-on-click.stop="() => this.selectCategory('product')">
                        <i class="fa fa-box"></i>
                        <span>Products</span>
                    </button>
                    <button class="ult_global_search_category_btn" t-on-click.stop="() => this.selectCategory('user')">
                        <i class="fa fa-user"></i>
                        <span>Users</span>
                    </button>
                    <button class="ult_global_search_category_btn" t-on-click.stop="() => this.selectCategory('order')">
                        <i class="fa fa-file-invoice-dollar"></i>
                        <span>Orders</span>
                    </button>
                    <button class="ult_global_search_category_btn" t-on-click.stop="() => this.selectCategory('session')">
                        <i class="fa fa-shopping-cart"></i>
                        <span>POS Sessions</span>
                    </button>
                </div>
            </div>
            
            <!-- Loading State -->
            <div class="ult_global_search_preview_loading" t-if="state.loading">
                <div class="ult_loading_spinner_small"></div>
                <span>Searching <t t-esc="getCategoryLabel(state.selectedCategory)"/>...</span>
            </div>
            
            <!-- Search Results -->
            <div class="ult_global_search_preview_content" t-if="!state.loading and state.selectedCategory">
                <!-- Products -->
                <div class="ult_global_search_preview_section" t-if="state.previewResults.products.length > 0">
                    <div class="ult_global_search_preview_section_title">
                        <i class="fa fa-box"></i> Products
                    </div>
                    <div class="ult_global_search_preview_items">
                        <t t-foreach="state.previewResults.products" t-as="item" t-key="item.id">
                            <div class="ult_global_search_preview_item" t-on-click.stop="() => this.handleResultClick(item)">
                                <div class="ult_global_search_preview_item_name" t-esc="item.name"/>
                                <div class="ult_global_search_preview_item_meta" t-if="item.code or item.barcode or item.lotSerial">
                                    <span t-if="item.code">Code: <t t-esc="item.code"/></span>
                                    <span t-if="item.code and (item.barcode or item.lotSerial)"> | </span>
                                    <span t-if="item.barcode">Barcode: <t t-esc="item.barcode"/></span>
                                    <span t-if="item.barcode and item.lotSerial"> | </span>
                                    <span t-if="item.lotSerial">Lot/Serial: <t t-esc="item.lotSerial"/></span>
                                </div>
                            </div>
                        </t>
                    </div>
                </div>
                
                <!-- Users -->
                <div class="ult_global_search_preview_section" t-if="state.previewResults.users.length > 0">
                    <div class="ult_global_search_preview_section_title">
                        <i class="fa fa-user"></i> Users
                    </div>
                    <div class="ult_global_search_preview_items">
                        <t t-foreach="state.previewResults.users" t-as="item" t-key="item.id">
                            <div class="ult_global_search_preview_item" t-on-click="() => this.handleResultClick(item)">
                                <div class="ult_global_search_preview_item_name" t-esc="item.name"/>
                                <div class="ult_global_search_preview_item_meta" t-if="item.login" t-esc="item.login"/>
                            </div>
                        </t>
                    </div>
                </div>
                
                <!-- Orders -->
                <div class="ult_global_search_preview_section" t-if="state.previewResults.orders.length > 0">
                    <div class="ult_global_search_preview_section_title">
                        <i class="fa fa-file-invoice-dollar"></i> Orders
                    </div>
                    <div class="ult_global_search_preview_items">
                        <t t-foreach="state.previewResults.orders" t-as="item" t-key="item.id">
                            <div class="ult_global_search_preview_item" t-on-click="() => this.handleResultClick(item)">
                                <div class="ult_global_search_preview_item_name" t-esc="item.name"/>
                                <div class="ult_global_search_preview_item_meta">
                                    <span t-if="item.partner" t-esc="item.partner"/>
                                    <span t-if="item.partner and item.amount"> | </span>
                                    <span t-if="item.amount">Amount: <t t-esc="DashboardUtils.formatCurrency(item.amount)"/></span>
                                </div>
                            </div>
                        </t>
                    </div>
                </div>
                
                <!-- Sessions -->
                <div class="ult_global_search_preview_section" t-if="state.previewResults.sessions.length > 0">
                    <div class="ult_global_search_preview_section_title">
                        <i class="fa fa-shopping-cart"></i> POS Sessions
                    </div>
                    <div class="ult_global_search_preview_items">
                        <t t-foreach="state.previewResults.sessions" t-as="item" t-key="item.id">
                            <div class="ult_global_search_preview_item" t-on-click="() => this.handleResultClick(item)">
                                <div class="ult_global_search_preview_item_name" t-esc="item.name"/>
                                <div class="ult_global_search_preview_item_meta" t-esc="item.user + ' - ' + item.config"/>
                            </div>
                        </t>
                    </div>
                </div>
                
                <!-- Empty State -->
                <div class="ult_global_search_preview_empty" t-if="totalPreviewResults === 0">
                    <i class="fa fa-search"></i>
                    <p>No <t t-esc="getCategoryLabel(state.selectedCategory)"/> found</p>
                    <p class="ult_global_search_preview_empty_hint">Try a different search term</p>
                </div>
            </div>
        </div>
    </div>
`;

