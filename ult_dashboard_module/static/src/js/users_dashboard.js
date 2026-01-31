/** @odoo-module **/

import { Component, onMounted, useState, useRef, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";
import { SessionLogsSearch } from "./session_logs_search";
import { PosSessionsSearch } from "./pos_sessions_search";
import { DashboardControls } from "./dashboard_controls";

export class UsersDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        this.state = useState({
            loading: true,
            dateRange: null,
            usersAnalytics: {
                totalUsers: 0,
                activeUsers: 0,
                inactiveUsers: 0,
                adminUsers: 0,
                portalUsers: 0,
                internalUsers: 0,
            },
            accessData: [],
            posSessions: [],
            sessionLogs: [],
            // New features
            chartData: {
                userTypeDistribution: null,
                userCreationTrend: null,
                loginActivityTimeline: null,
                activeVsInactive: null,
            },
            mostActiveUsers: [],
            recentActivity: [],
            failedLogins: [],
            searchTerm: '',
            filterGroup: 'all',
            filterLastLogin: 'all',

            // Real access rights (ir.model.access) viewer (paged)
            accessRights: {
                userId: null,
                userName: '',
                loading: false,
                viewMode: 'summary', // 'summary' | 'details'
                search: '',
                modelFilter: 'all',
                groupFilter: 'all',
                offset: 0,
                limit: 50,
                total: 0,
                rows: [],
                summaryRows: [],
                error: null,
                saving: {}, // { [accessId]: true }
            },
        });

        // Chart refs
        this.userTypeChartRef = useRef("userTypeChart");
        this.userCreationChartRef = useRef("userCreationChart");
        this.loginActivityChartRef = useRef("loginActivityChart");
        this.activeVsInactiveChartRef = useRef("activeVsInactiveChart");
        
        this.userTypeChart = null;
        this.userCreationChart = null;
        this.loginActivityChart = null;
        this.activeVsInactiveChart = null;

        onMounted(() => {
            this.loadUsersData();
        });
    }

    async loadUsersData() {
        try {
            console.log("🔵 Starting to load users data...");
            this.state.loading = true;
            
            // Load users analytics
            await this.loadUsersAnalytics();
            
            // Load access data
            await this.loadAccessData();
            
            // Load POS sessions
            await this.loadPosSessions();
            
            // Load session logs
            await this.loadSessionLogs();
            
            // Load new features
            await this.loadChartData();
            await this.loadMostActiveUsers();
            await this.loadRecentActivity();
            await this.loadFailedLogins();
            
            console.log("✅ All users data loaded successfully");
        } catch (error) {
            console.error("❌ Error loading users data:", error);
        } finally {
            this.state.loading = false;
            // Render charts after data is loaded
            setTimeout(() => {
                this.renderCharts();
            }, 100);
        }
    }

    /**
     * Handle date range change
     */
    onDateRangeChange(dateRange) {
        this.state.dateRange = dateRange;
        // Reload data with new date range
        this.loadUsersData();
    }

    /**
     * Export dashboard data
     */
    async onExport(format) {
        // Export access data table
        const exportData = this.state.accessData.map(user => ({
            'Name': user.name,
            'Login': user.login,
            'Groups': user.groups,
            'Admin': user.isAdmin ? 'Yes' : 'No',
            'Portal': user.isPortal ? 'Yes' : 'No',
            'Internal': user.isInternal ? 'Yes' : 'No',
            'Last Login': user.lastLogin,
            'Created Date': user.createdDate,
        }));
        return exportData;
    }

    async loadUsersAnalytics() {
        try {
            const totalUsers = await this.orm.searchCount("res.users", []);
            const activeUsers = await this.orm.searchCount("res.users", [["active", "=", true]]);
            const inactiveUsers = totalUsers - activeUsers;
            
            // Get group IDs
            const adminGroupId = await this.getAdminGroupId();
            const portalGroupId = await this.getPortalGroupId();
            const internalGroupId = await this.getInternalGroupId();
            
            // Get users by type
            let adminUsers = 0;
            let portalUsers = 0;
            let internalUsers = 0;
            
            if (adminGroupId) {
                adminUsers = await this.orm.searchCount("res.users", [
                    ["active", "=", true],
                    ["groups_id", "in", [adminGroupId]]
                ]);
            }
            
            if (portalGroupId) {
                portalUsers = await this.orm.searchCount("res.users", [
                    ["active", "=", true],
                    ["groups_id", "in", [portalGroupId]]
                ]);
            }
            
            if (internalGroupId) {
                internalUsers = await this.orm.searchCount("res.users", [
                    ["active", "=", true],
                    ["groups_id", "in", [internalGroupId]]
                ]);
            }

            this.state.usersAnalytics = {
                totalUsers,
                activeUsers,
                inactiveUsers,
                adminUsers,
                portalUsers,
                internalUsers,
            };
            
            console.log("✅ Users analytics loaded:", this.state.usersAnalytics);
        } catch (error) {
            console.error("❌ Error loading users analytics:", error);
        }
    }

    async getAdminGroupId() {
        try {
            const groups = await this.orm.searchRead(
                "res.groups",
                [["name", "=", "Administration / Settings"]],
                ["id"],
                { limit: 1 }
            );
            return groups.length > 0 ? groups[0].id : false;
        } catch (e) {
            return false;
        }
    }

    async getPortalGroupId() {
        try {
            const groups = await this.orm.searchRead(
                "res.groups",
                [["name", "=", "Portal"]],
                ["id"],
                { limit: 1 }
            );
            return groups.length > 0 ? groups[0].id : false;
        } catch (e) {
            return false;
        }
    }

    async getInternalGroupId() {
        try {
            const groups = await this.orm.searchRead(
                "res.groups",
                [["name", "=", "Internal User"]],
                ["id"],
                { limit: 1 }
            );
            return groups.length > 0 ? groups[0].id : false;
        } catch (e) {
            return false;
        }
    }

    async loadAccessData() {
        try {
            console.log("🔵 Loading access data (users)...");
            
            // First try with all fields
            let users = [];
            try {
                users = await this.orm.searchRead(
                    "res.users",
                    [["active", "=", true]],
                    ["name", "login", "groups_id", "last_login", "create_date"],
                    { limit: 15, order: "name" }
                );
                console.log("🔵 Found users (full fields):", users.length);
            } catch (fieldError) {
                console.warn("⚠️ Error with full fields, trying basic fields:", fieldError);
                // Fallback: try with basic fields only
                try {
                    users = await this.orm.searchRead(
                        "res.users",
                        [["active", "=", true]],
                        ["name", "login"],
                        { limit: 15, order: "name" }
                    );
                    console.log("🔵 Found users (basic fields):", users.length);
                } catch (basicError) {
                    console.error("❌ Error loading users even with basic fields:", basicError);
                    // Last resort: try without any field restrictions
                    users = await this.orm.searchRead(
                        "res.users",
                        [["active", "=", true]],
                        [],
                        { limit: 15, order: "name" }
                    );
                    console.log("🔵 Found users (no fields specified):", users.length);
                }
            }

            console.log("🔵 Raw users data:", users);
            
            if (users && Array.isArray(users) && users.length > 0) {
                // Resolve group ids for access flags
                const adminGroupId = await this.getAdminGroupId();
                const portalGroupId = await this.getPortalGroupId();
                const internalGroupId = await this.getInternalGroupId();

                const mappedUsers = users.map(user => {
                    // Safely handle groups_id - it might be a many2many field or list of ids
                    let groupsText = "No Groups";
                    let groupIds = [];
                    try {
                        if (user.groups_id) {
                            if (Array.isArray(user.groups_id)) {
                                // Could be [id1, id2, ...] or [[id, name], ...]
                                const names = [];
                                user.groups_id.forEach(g => {
                                    if (Array.isArray(g) && g.length >= 2) {
                                        groupIds.push(g[0]);
                                        names.push(g[1]);
                                    } else if (typeof g === "number") {
                                        groupIds.push(g);
                                    } else if (typeof g === "string") {
                                        names.push(g);
                                    } else if (g && typeof g === "object" && g.id) {
                                        groupIds.push(g.id);
                                        if (g.name) {
                                            names.push(g.name);
                                        }
                                    }
                                });
                                if (names.length) {
                                    groupsText = names.join(", ");
                                }
                            }
                        }
                    } catch (e) {
                        console.warn("Error processing groups for user:", user.id, e);
                    }

                    const hasGroup = (gid) => {
                        if (!gid) {
                            return false;
                        }
                        return groupIds.includes(gid);
                    };

                    const isAdmin = hasGroup(adminGroupId);
                    const isPortal = hasGroup(portalGroupId);
                    const isInternal = hasGroup(internalGroupId);

                    return {
                        id: user.id,
                        name: user.name || user.display_name || "N/A",
                        login: user.login || "N/A",
                        groups: groupsText,
                        lastLogin: user.last_login ? new Date(user.last_login).toLocaleString() : "Never",
                        createdDate: user.create_date ? new Date(user.create_date).toLocaleDateString() : "N/A",
                        isAdmin,
                        isPortal,
                        isInternal,
                    };
                });
                
                // Update state with mapped users
                this.state.accessData = mappedUsers;
                
                console.log("✅ Access data loaded:", this.state.accessData.length, "users");
                if (this.state.accessData.length > 0) {
                    console.log("✅ Sample user data:", this.state.accessData[0]);
                }
            } else {
                console.warn("⚠️ No users returned from query. Users array:", users);
                // Try to get users without active filter as fallback
                try {
                    console.log("🔵 Trying fallback: loading all users (including inactive)...");
                    const allUsers = await this.orm.searchRead(
                        "res.users",
                        [],
                        ["name", "login", "active"],
                        { limit: 15, order: "name" }
                    );
                    if (allUsers && allUsers.length > 0) {
                        console.log("🔵 Found users (fallback):", allUsers.length);
                        this.state.accessData = allUsers.map(user => ({
                            id: user.id,
                            name: user.name || user.display_name || "N/A",
                            login: user.login || "N/A",
                            groups: "N/A",
                            lastLogin: "N/A",
                            createdDate: "N/A",
                        }));
                        console.log("✅ Fallback access data loaded:", this.state.accessData.length, "users");
                    } else {
                        this.state.accessData = [];
                    }
                } catch (fallbackError) {
                    console.error("❌ Fallback also failed:", fallbackError);
                    this.state.accessData = [];
                }
            }
        } catch (error) {
            console.error("❌ Error loading access data:", error);
            console.error("❌ Error details:", error.message, error.stack);
            this.state.accessData = [];
        }
    }

    async loadPosSessions() {
        try {
            // Check if POS module is installed
            const posModelExists = await this.orm.call("ir.model", "search_count", [[["model", "=", "pos.session"]]]);
            if (!posModelExists) {
                this.state.posSessions = [];
                return;
            }

            const sessions = await this.orm.searchRead(
                "pos.session",
                [],
                ["name", "user_id", "config_id", "state", "start_at", "stop_at", "cash_register_balance_end_real"],
                { limit: 15, order: "start_at desc" }
            );

            this.state.posSessions = sessions.map(session => ({
                id: session.id,
                name: session.name || "N/A",
                user: session.user_id ? session.user_id[1] : "Unknown",
                config: session.config_id ? session.config_id[1] : "Unknown",
                state: session.state ? session.state.charAt(0).toUpperCase() + session.state.slice(1) : "N/A",
                startAt: session.start_at ? new Date(session.start_at).toLocaleString() : "N/A",
                stopAt: session.stop_at ? new Date(session.stop_at).toLocaleString() : "N/A",
                balance: session.cash_register_balance_end_real || 0,
            }));
        } catch (error) {
            console.error("Error loading POS sessions:", error);
            this.state.posSessions = [];
        }
    }

    async loadSessionLogs() {
        try {
            console.log("🔵 Loading session logs...");
            // ir.logging is not accessible via ORM in Odoo 16
            // Try to get user sessions from res.users.log instead, or use mail.message for activity logs
            let logs = [];
            
            try {
                // Try to get recent mail messages as activity logs
                logs = await this.orm.searchRead(
                    "mail.message",
                    [["message_type", "!=", "notification"]],
                    ["subject", "body", "author_id", "date", "model", "res_id"],
                    { limit: 5, order: "date desc" }
                );
                
                this.state.sessionLogs = logs.map(log => ({
                    id: log.id,
                    name: log.author_id ? log.author_id[1] : "System",
                    func: log.model || "N/A",
                    message: log.subject || (log.body ? (log.body.length > 100 ? log.body.substring(0, 100) + "..." : log.body) : "N/A"),
                    date: log.date ? new Date(log.date).toLocaleString() : "N/A",
                    path: log.model ? `${log.model} (ID: ${log.res_id || 'N/A'})` : "N/A",
                }));
                
                console.log("✅ Session logs loaded:", this.state.sessionLogs.length, "entries");
            } catch (mailError) {
                console.warn("⚠️ Could not load mail messages, trying alternative...", mailError);
                // Alternative: Get recent user login history if available
                try {
                    const recentUsers = await this.orm.searchRead(
                        "res.users",
                        [["active", "=", true], ["last_login", "!=", false]],
                        ["name", "login", "last_login"],
                        { limit: 5, order: "last_login desc" }
                    );
                    
                    this.state.sessionLogs = recentUsers.map(user => ({
                        id: user.id,
                        name: user.name || "N/A",
                        func: "User Login",
                        message: `User ${user.login} logged in`,
                        date: user.last_login ? new Date(user.last_login).toLocaleString() : "N/A",
                        path: "res.users",
                    }));
                    
                    console.log("✅ User login history loaded:", this.state.sessionLogs.length, "entries");
                } catch (userError) {
                    console.warn("⚠️ Could not load user login history:", userError);
                    this.state.sessionLogs = [];
                }
            }
        } catch (error) {
            console.error("❌ Error loading session logs:", error);
            this.state.sessionLogs = [];
        }
    }

    async refreshData() {
        await this.loadUsersData();
    }

    async openUserForm(userId) {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'User',
            res_model: 'res.users',
            res_id: userId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    async createUser() {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'New User',
            res_model: 'res.users',
            views: [[false, 'form']],
            target: 'current',
        });
    }

    async editUser(userId) {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Edit User',
            res_model: 'res.users',
            res_id: userId,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    async deleteUser(userId, userName) {
        if (confirm(`Are you sure you want to delete user "${userName}"?`)) {
            try {
                await this.orm.unlink("res.users", [userId]);
                console.log("✅ User deleted successfully");
                await this.loadUsersData(); // Refresh the list
            } catch (error) {
                console.error("❌ Error deleting user:", error);
                alert("Error deleting user: " + (error.message || "Unknown error"));
            }
        }
    }

    async openUsersList() {
        await this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Users',
            res_model: 'res.users',
            views: [[false, 'tree'], [false, 'form']],
            target: 'current',
        });
    }

    async toggleUserAccess(user, groupType, enabled) {
        try {
            console.log("🔵 Toggling access", { userId: user.id, groupType, enabled });
            const result = await this.rpc("/dashboard/update_user_access", {
                user_id: user.id,
                group_type: groupType,
                enabled,
            });

            if (result && result.success) {
                console.log("✅ Access updated successfully");
                // Update local state for instant feedback
                const target = this.state.accessData.find(u => u.id === user.id);
                if (target) {
                    if (groupType === 'admin') {
                        target.isAdmin = !!enabled;
                    } else if (groupType === 'portal') {
                        target.isPortal = !!enabled;
                    } else if (groupType === 'internal') {
                        target.isInternal = !!enabled;
                    }
                }
                // Refresh analytics to reflect new counts
                await this.loadUsersAnalytics();
            } else {
                console.error("❌ Error updating access:", result?.error || "Unknown error");
                alert("Error updating access: " + (result?.error || "Unknown error"));
            }
        } catch (error) {
            console.error("❌ Error updating user access:", error);
            alert("Error updating access: " + (error.message || "Unknown error"));
        }
    }

    // ============================
    // Real Access Rights Viewer
    // ============================

    async openAccessRights(user) {
        this.state.accessRights.userId = user.id;
        this.state.accessRights.userName = user.name || '';
        this.state.accessRights.offset = 0;
        // default to simplified view
        this.state.accessRights.viewMode = 'summary';
        await this.loadAccessRightsSummary();
    }

    async loadAccessRightsSummary() {
        if (!this.state.accessRights.userId) return;
        this.state.accessRights.loading = true;
        this.state.accessRights.error = null;
        try {
            const res = await this.rpc("/dashboard/get_user_access_rights_summary", {
                user_id: this.state.accessRights.userId,
            });
            if (res && res.success) {
                this.state.accessRights.summaryRows = res.rows || [];
            } else {
                this.state.accessRights.summaryRows = [];
                this.state.accessRights.error = res?.error || "Failed to load access summary";
            }
        } catch (e) {
            this.state.accessRights.summaryRows = [];
            this.state.accessRights.error = e?.message || String(e);
        } finally {
            this.state.accessRights.loading = false;
        }
    }

    async loadAccessRights() {
        if (!this.state.accessRights.userId) return;
        this.state.accessRights.loading = true;
        this.state.accessRights.error = null;
        try {
            const res = await this.rpc("/dashboard/get_user_access_rights", {
                user_id: this.state.accessRights.userId,
                search: this._buildAccessRightsSearch(),
                offset: this.state.accessRights.offset,
                limit: this.state.accessRights.limit,
            });
            if (res && res.success) {
                this.state.accessRights.rows = res.rows || [];
                this.state.accessRights.total = res.total || 0;
            } else {
                this.state.accessRights.rows = [];
                this.state.accessRights.total = 0;
                this.state.accessRights.error = res?.error || "Failed to load access rights";
            }
        } catch (e) {
            this.state.accessRights.rows = [];
            this.state.accessRights.total = 0;
            this.state.accessRights.error = e?.message || String(e);
        } finally {
            this.state.accessRights.loading = false;
        }
    }

    async setAccessRightsViewMode(mode) {
        this.state.accessRights.viewMode = mode;
        if (mode === 'summary') {
            await this.loadAccessRightsSummary();
        } else {
            await this.loadAccessRights();
        }
    }

    _buildAccessRightsSearch() {
        const parts = [];
        const base = (this.state.accessRights.search || '').trim();
        if (base) parts.push(base);
        if (this.state.accessRights.modelFilter && this.state.accessRights.modelFilter !== 'all') {
            // server does a broad ILIKE match; include model technical name
            parts.push(this.state.accessRights.modelFilter);
        }
        if (this.state.accessRights.groupFilter && this.state.accessRights.groupFilter !== 'all') {
            // include group label filter
            parts.push(this.state.accessRights.groupFilter);
        }
        return parts.join(' ').trim();
    }

    onAccessRightsSearchInput(ev) {
        this.state.accessRights.search = ev.target.value || '';
        clearTimeout(this._accessRightsSearchTimer);
        this._accessRightsSearchTimer = setTimeout(() => {
            this.state.accessRights.offset = 0;
            this.loadAccessRights();
        }, 250);
    }

    onAccessRightsFilterChange(filterType, value) {
        if (filterType === 'model') {
            this.state.accessRights.modelFilter = value;
        } else if (filterType === 'group') {
            this.state.accessRights.groupFilter = value;
        } else if (filterType === 'limit') {
            const n = parseInt(value, 10);
            this.state.accessRights.limit = Number.isFinite(n) ? n : 50;
        }
        this.state.accessRights.offset = 0;
        this.loadAccessRights();
    }

    async toggleAccessRulePerm(accessId, fieldName, checked) {
        // optimistic update
        const row = this.state.accessRights.rows.find(r => r.id === accessId);
        if (!row) return;

        const prev = row[fieldName];
        row[fieldName] = !!checked;
        this.state.accessRights.saving[accessId] = true;
        try {
            const payload = { access_id: accessId };
            payload[fieldName] = !!checked;
            const res = await this.rpc("/dashboard/update_model_access_rule", payload);
            if (!res || !res.success) {
                row[fieldName] = prev;
                alert(res?.error || "Failed to update access rule");
            }
        } catch (e) {
            row[fieldName] = prev;
            alert(e?.message || String(e));
        } finally {
            delete this.state.accessRights.saving[accessId];
        }
    }

    async accessRightsNextPage() {
        const nextOffset = (this.state.accessRights.offset || 0) + (this.state.accessRights.limit || 80);
        if (nextOffset >= (this.state.accessRights.total || 0)) return;
        this.state.accessRights.offset = nextOffset;
        await this.loadAccessRights();
    }

    async accessRightsPrevPage() {
        const prevOffset = Math.max(0, (this.state.accessRights.offset || 0) - (this.state.accessRights.limit || 80));
        if (prevOffset === this.state.accessRights.offset) return;
        this.state.accessRights.offset = prevOffset;
        await this.loadAccessRights();
    }

    /**
     * Load chart data for visualizations
     */
    async loadChartData() {
        try {
            // 1. User Type Distribution (Pie Chart)
            try {
                this.state.chartData.userTypeDistribution = {
                    labels: ['Admin', 'Portal', 'Internal', 'Other'],
                    data: [
                        this.state.usersAnalytics.adminUsers || 0,
                        this.state.usersAnalytics.portalUsers || 0,
                        this.state.usersAnalytics.internalUsers || 0,
                        Math.max(0, (this.state.usersAnalytics.activeUsers || 0) - 
                        ((this.state.usersAnalytics.adminUsers || 0) + 
                         (this.state.usersAnalytics.portalUsers || 0) + 
                         (this.state.usersAnalytics.internalUsers || 0)))
                    ],
                };
            } catch (e) {
                console.warn("⚠️ Could not load user type distribution:", e);
                this.state.chartData.userTypeDistribution = {
                    labels: ['Admin', 'Portal', 'Internal', 'Other'],
                    data: [0, 0, 0, 0],
                };
            }

            // 2. User Creation Trend (Last 12 months)
            const now = new Date();
            const months = [];
            const creationCounts = [];
            
            // Get all users with create_date to calculate in memory (more efficient)
            try {
                const allUsers = await this.orm.searchRead(
                    "res.users",
                    [],
                    ['create_date'],
                    { limit: 10000 }
                );
                
                // Group by month
                const monthlyCounts = {};
                for (let i = 11; i >= 0; i--) {
                    const date = new Date(now.getFullYear(), now.getMonth() - i, 1);
                    const monthKey = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
                    months.push(date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' }));
                    monthlyCounts[monthKey] = 0;
                }
                
                // Count users per month
                allUsers.forEach(user => {
                    if (user.create_date) {
                        const createDate = new Date(user.create_date);
                        const monthKey = `${createDate.getFullYear()}-${String(createDate.getMonth() + 1).padStart(2, '0')}`;
                        if (monthlyCounts.hasOwnProperty(monthKey)) {
                            monthlyCounts[monthKey]++;
                        }
                    }
                });
                
                // Build data array in correct order
                for (let i = 11; i >= 0; i--) {
                    const date = new Date(now.getFullYear(), now.getMonth() - i, 1);
                    const monthKey = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
                    creationCounts.push(monthlyCounts[monthKey] || 0);
                }
            } catch (e) {
                console.warn("⚠️ Could not load user creation trend, using empty data:", e);
                for (let i = 11; i >= 0; i--) {
                    const date = new Date(now.getFullYear(), now.getMonth() - i, 1);
                    months.push(date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' }));
                    creationCounts.push(0);
                }
            }
            
            try {
                this.state.chartData.userCreationTrend = {
                    labels: months,
                    data: creationCounts,
                };
            } catch (e) {
                console.warn("⚠️ Could not set user creation trend:", e);
                this.state.chartData.userCreationTrend = {
                    labels: months,
                    data: new Array(12).fill(0),
                };
            }

            // 3. Login Activity Timeline (Last 30 days)
            const loginDays = [];
            const loginData = {};
            
            // Initialize all days
            for (let i = 29; i >= 0; i--) {
                const date = new Date(now);
                date.setDate(date.getDate() - i);
                const dateStr = date.toISOString().split('T')[0];
                loginDays.push(dateStr);
                loginData[dateStr] = 0;
            }
            
            // Get users with last_login dates
            try {
                const usersWithLogin = await this.orm.searchRead(
                    "res.users",
                    [['last_login', '!=', false]],
                    ['last_login'],
                    { limit: 1000 }
                );
                
                usersWithLogin.forEach(user => {
                    if (user.last_login) {
                        try {
                            // Handle both datetime and date strings
                            const loginDateStr = user.last_login.split(' ')[0];
                            if (loginData.hasOwnProperty(loginDateStr)) {
                                loginData[loginDateStr]++;
                            }
                        } catch (e) {
                            // Skip invalid dates
                        }
                    }
                });
            } catch (e) {
                console.warn("⚠️ Could not load login activity, using empty data:", e);
            }
            
            try {
                this.state.chartData.loginActivityTimeline = {
                    labels: loginDays.map(d => new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })),
                    data: loginDays.map(d => loginData[d] || 0),
                };
            } catch (e) {
                console.warn("⚠️ Could not set login activity timeline:", e);
                this.state.chartData.loginActivityTimeline = {
                    labels: loginDays.map(d => new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })),
                    data: new Array(30).fill(0),
                };
            }

            // 4. Active vs Inactive Comparison
            try {
                this.state.chartData.activeVsInactive = {
                    labels: ['Active', 'Inactive'],
                    data: [
                        this.state.usersAnalytics.activeUsers || 0,
                        this.state.usersAnalytics.inactiveUsers || 0
                    ],
                };
            } catch (e) {
                console.warn("⚠️ Could not set active vs inactive data:", e);
                this.state.chartData.activeVsInactive = {
                    labels: ['Active', 'Inactive'],
                    data: [0, 0],
                };
            }
        } catch (error) {
            console.error("❌ Error loading chart data:", error);
            // Set default empty data for all charts
            this.state.chartData = {
                userTypeDistribution: { labels: ['Admin', 'Portal', 'Internal', 'Other'], data: [0, 0, 0, 0] },
                userCreationTrend: { labels: [], data: [] },
                loginActivityTimeline: { labels: [], data: [] },
                activeVsInactive: { labels: ['Active', 'Inactive'], data: [0, 0] },
            };
        }
    }

    /**
     * Load most active users ranking
     */
    async loadMostActiveUsers() {
        try {
            // Get users with recent activity (based on last_login and create_date)
            // Try with all fields first, fallback to basic fields if needed
            let activeUsers = [];
            try {
                activeUsers = await this.orm.searchRead(
                    "res.users",
                    [['active', '=', true]],
                    ['name', 'login', 'last_login', 'create_date'],
                    { limit: 20, order: 'last_login desc' }
                );
            } catch (e) {
                // Fallback: try without last_login ordering
                try {
                    activeUsers = await this.orm.searchRead(
                        "res.users",
                        [['active', '=', true]],
                        ['name', 'login', 'last_login'],
                        { limit: 20 }
                    );
                } catch (e2) {
                    // Final fallback: basic fields only
                    activeUsers = await this.orm.searchRead(
                        "res.users",
                        [['active', '=', true]],
                        ['name', 'login'],
                        { limit: 20 }
                    );
                }
            }

            // Calculate activity score (based on recency of login)
            const now = new Date();
            this.state.mostActiveUsers = activeUsers
                .map(user => {
                    let activityScore = 0;
                    if (user.last_login) {
                        try {
                            const lastLogin = new Date(user.last_login);
                            const daysSinceLogin = (now - lastLogin) / (1000 * 60 * 60 * 24);
                            // More recent = higher score
                            activityScore = Math.max(0, 100 - daysSinceLogin);
                        } catch (e) {
                            activityScore = 0;
                        }
                    }
                    return {
                        id: user.id,
                        name: user.name || user.login || 'Unknown',
                        login: user.login || 'N/A',
                        lastLogin: user.last_login ? new Date(user.last_login).toLocaleString() : 'Never',
                        activityScore: Math.round(activityScore),
                    };
                })
                .sort((a, b) => b.activityScore - a.activityScore)
                .slice(0, 10);
        } catch (error) {
            console.error("❌ Error loading most active users:", error);
            this.state.mostActiveUsers = [];
        }
    }

    /**
     * Load recent activity feed
     */
    async loadRecentActivity() {
        try {
            // Get recent mail messages as activity logs
            const messages = await this.orm.searchRead(
                "mail.message",
                [["message_type", "!=", "notification"]],
                ["subject", "author_id", "date", "model", "res_id"],
                { limit: 20, order: "date desc" }
            );

            this.state.recentActivity = messages.map(msg => ({
                id: msg.id,
                user: msg.author_id ? msg.author_id[1] : "System",
                action: msg.subject || `${msg.model || 'Unknown'} Activity`,
                model: msg.model || 'Unknown',
                date: msg.date ? new Date(msg.date).toLocaleString() : 'N/A',
            }));
        } catch (error) {
            console.error("❌ Error loading recent activity:", error);
            this.state.recentActivity = [];
        }
    }

    /**
     * Load failed login attempts
     */
    async loadFailedLogins() {
        try {
            // Try to get audit log entries for failed logins
            // Note: This depends on Odoo's audit log module or custom implementation
            // For now, we'll use a placeholder structure
            this.state.failedLogins = [];
            
            // If audit log exists, query it
            try {
                const auditLogs = await this.orm.searchRead(
                    "auditlog.log",
                    [["method", "=", "authenticate"], ["result", "=", "fail"]],
                    ["name", "user_id", "http_request_id", "create_date"],
                    { limit: 10, order: "create_date desc" }
                );
                
                this.state.failedLogins = auditLogs.map(log => ({
                    id: log.id,
                    login: log.name || 'Unknown',
                    user: log.user_id ? log.user_id[1] : 'Unknown',
                    date: log.create_date ? new Date(log.create_date).toLocaleString() : 'N/A',
                }));
            } catch (e) {
                // Audit log module not available
                console.log("Audit log not available for failed login tracking");
            }
        } catch (error) {
            console.error("❌ Error loading failed logins:", error);
            this.state.failedLogins = [];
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

        // 1. User Type Distribution Pie Chart
        if (this.state.chartData.userTypeDistribution && this.userTypeChartRef.el) {
            const ctx = this.userTypeChartRef.el.getContext('2d');
            if (this.userTypeChart) this.userTypeChart.destroy();
            
            this.userTypeChart = new window.Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: this.state.chartData.userTypeDistribution.labels,
                    datasets: [{
                        data: this.state.chartData.userTypeDistribution.data,
                        backgroundColor: [
                            '#667eea',
                            '#f093fb',
                            '#4facfe',
                            '#43e97b',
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

        // 2. User Creation Trend Line Chart
        if (this.state.chartData.userCreationTrend && this.userCreationChartRef.el) {
            const ctx = this.userCreationChartRef.el.getContext('2d');
            if (this.userCreationChart) this.userCreationChart.destroy();
            
            this.userCreationChart = new window.Chart(ctx, {
                type: 'line',
                data: {
                    labels: this.state.chartData.userCreationTrend.labels,
                    datasets: [{
                        label: 'New Users',
                        data: this.state.chartData.userCreationTrend.data,
                        borderColor: '#667eea',
                        backgroundColor: 'rgba(102, 126, 234, 0.1)',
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

        // 3. Login Activity Timeline
        if (this.state.chartData.loginActivityTimeline && this.loginActivityChartRef.el) {
            const ctx = this.loginActivityChartRef.el.getContext('2d');
            if (this.loginActivityChart) this.loginActivityChart.destroy();
            
            this.loginActivityChart = new window.Chart(ctx, {
                type: 'bar',
                data: {
                    labels: this.state.chartData.loginActivityTimeline.labels,
                    datasets: [{
                        label: 'Logins',
                        data: this.state.chartData.loginActivityTimeline.data,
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

        // 4. Active vs Inactive Comparison
        if (this.state.chartData.activeVsInactive && this.activeVsInactiveChartRef.el) {
            const ctx = this.activeVsInactiveChartRef.el.getContext('2d');
            if (this.activeVsInactiveChart) this.activeVsInactiveChart.destroy();
            
            this.activeVsInactiveChart = new window.Chart(ctx, {
                type: 'pie',
                data: {
                    labels: this.state.chartData.activeVsInactive.labels,
                    datasets: [{
                        data: this.state.chartData.activeVsInactive.data,
                        backgroundColor: ['#28a745', '#dc3545'],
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
    }

    /**
     * Filter users based on search and filters
     */
    get filteredAccessData() {
        let filtered = [...this.state.accessData];
        
        // Search filter
        if (this.state.searchTerm) {
            const term = this.state.searchTerm.toLowerCase();
            filtered = filtered.filter(user => 
                user.name.toLowerCase().includes(term) ||
                user.login.toLowerCase().includes(term) ||
                user.groups.toLowerCase().includes(term)
            );
        }
        
        // Group filter
        if (this.state.filterGroup !== 'all') {
            filtered = filtered.filter(user => {
                if (this.state.filterGroup === 'admin') return user.isAdmin;
                if (this.state.filterGroup === 'portal') return user.isPortal;
                if (this.state.filterGroup === 'internal') return user.isInternal;
                return true;
            });
        }
        
        // Last login filter
        if (this.state.filterLastLogin !== 'all') {
            const now = new Date();
            filtered = filtered.filter(user => {
                if (user.lastLogin === 'Never') {
                    return this.state.filterLastLogin === 'never';
                }
                const lastLogin = new Date(user.lastLogin);
                const daysDiff = (now - lastLogin) / (1000 * 60 * 60 * 24);
                
                if (this.state.filterLastLogin === 'today') return daysDiff < 1;
                if (this.state.filterLastLogin === 'week') return daysDiff < 7;
                if (this.state.filterLastLogin === 'month') return daysDiff < 30;
                if (this.state.filterLastLogin === 'year') return daysDiff < 365;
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
        if (filterType === 'group') {
            this.state.filterGroup = value;
        } else if (filterType === 'lastLogin') {
            this.state.filterLastLogin = value;
        }
    }

    get DashboardUtils() {
        return DashboardUtils;
    }
}

UsersDashboard.components = { SessionLogsSearch, PosSessionsSearch, DashboardControls };

UsersDashboard.template = xml`
    <div class="ult_users_dashboard_container">
        <div class="ult_users_dashboard_header">
            <h1>Users Dashboard</h1>
            <div class="ult_users_dashboard_actions">
                <button class="btn btn-primary" t-on-click="refreshData">Refresh</button>
            </div>
        </div>

        <!-- Dashboard Controls (Date Filter, Export, Theme) -->
        <DashboardControls 
            onDateRangeChange="(dateRange) => this.onDateRangeChange(dateRange)"
            onExport="(format) => this.onExport(format)"
            exportFilename="users_dashboard"/>

        <div class="ult_users_dashboard_content" t-if="!state.loading">
            <!-- Users Analytics Section -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Users Analytics</h2>
                <div class="ult_users_analytics_grid">
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon total">
                            <i class="fa fa-users"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Total Users</div>
                            <div class="ult_users_analytics_value" t-esc="state.usersAnalytics.totalUsers"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon active">
                            <i class="fa fa-user-check"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Active Users</div>
                            <div class="ult_users_analytics_value" t-esc="state.usersAnalytics.activeUsers"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon inactive">
                            <i class="fa fa-user-times"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Inactive Users</div>
                            <div class="ult_users_analytics_value" t-esc="state.usersAnalytics.inactiveUsers"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon admin">
                            <i class="fa fa-user-shield"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Admin Users</div>
                            <div class="ult_users_analytics_value" t-esc="state.usersAnalytics.adminUsers"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon portal">
                            <i class="fa fa-user-circle"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Portal Users</div>
                            <div class="ult_users_analytics_value" t-esc="state.usersAnalytics.portalUsers"/>
                        </div>
                    </div>
                    <div class="ult_users_analytics_card">
                        <div class="ult_users_analytics_icon internal">
                            <i class="fa fa-user-tie"></i>
                        </div>
                        <div class="ult_users_analytics_content">
                            <div class="ult_users_analytics_label">Internal Users</div>
                            <div class="ult_users_analytics_value" t-esc="state.usersAnalytics.internalUsers"/>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Charts Section -->
            <div class="ult_users_charts_grid">
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">User Type Distribution</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="userTypeChart"></canvas>
                    </div>
                </div>
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">User Creation Trend (Last 12 Months)</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="userCreationChart"></canvas>
                    </div>
                </div>
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">Login Activity Timeline (Last 30 Days)</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="loginActivityChart"></canvas>
                    </div>
                </div>
                <div class="ult_users_chart_card">
                    <h3 class="ult_users_chart_title">Active vs Inactive Users</h3>
                    <div class="ult_users_chart_container">
                        <canvas t-ref="activeVsInactiveChart"></canvas>
                    </div>
                </div>
            </div>

            <!-- Most Active Users Section -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Most Active Users</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Rank</th>
                                <th>User</th>
                                <th>Login</th>
                                <th>Last Login</th>
                                <th>Activity Score</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.mostActiveUsers" t-as="user" t-key="user.id">
                                <tr>
                                    <td><span class="ult_rank_badge" t-esc="state.mostActiveUsers.indexOf(user) + 1"/></td>
                                    <td t-esc="user.name"/>
                                    <td t-esc="user.login"/>
                                    <td t-esc="user.lastLogin"/>
                                    <td>
                                        <div class="ult_activity_score">
                                            <div class="ult_activity_bar" t-att-style="'--bar-width: ' + user.activityScore + '%'"></div>
                                            <span t-esc="user.activityScore + '%'"/>
                                        </div>
                                    </td>
                                    <td>
                                        <button class="btn btn-xs btn-info" t-on-click="() => this.openUserForm(user.id)">
                                            <i class="fa fa-eye"></i> View
                                        </button>
                                    </td>
                                </tr>
                            </t>
                            <tr t-if="state.mostActiveUsers.length === 0">
                                <td colspan="6" class="ult_users_empty">No active users found</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Recent Activity Feed -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Recent Activity Feed</h2>
                <div class="ult_users_activity_feed">
                    <t t-foreach="state.recentActivity" t-as="activity" t-key="activity.id">
                        <div class="ult_activity_item">
                            <div class="ult_activity_icon">
                                <i class="fa fa-user"></i>
                            </div>
                            <div class="ult_activity_content">
                                <div class="ult_activity_header">
                                    <span class="ult_activity_user" t-esc="activity.user"/>
                                    <span class="ult_activity_date" t-esc="activity.date"/>
                                </div>
                                <div class="ult_activity_action" t-esc="activity.action"/>
                                <div class="ult_activity_model" t-esc="activity.model"/>
                            </div>
                        </div>
                    </t>
                    <div t-if="state.recentActivity.length === 0" class="ult_users_empty">No recent activity</div>
                </div>
            </div>

            <!-- Security: Failed Login Attempts -->
            <div class="ult_users_section" t-if="state.failedLogins.length > 0">
                <h2 class="ult_users_section_title">Security: Failed Login Attempts</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Login</th>
                                <th>User</th>
                                <th>Date</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.failedLogins" t-as="failed" t-key="failed.id">
                                <tr class="ult_failed_login_row">
                                    <td t-esc="failed.login"/>
                                    <td t-esc="failed.user"/>
                                    <td t-esc="failed.date"/>
                                </tr>
                            </t>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Access Information Section -->
            <div class="ult_users_section">
                <div class="ult_users_section_header">
                    <h2 class="ult_users_section_title">Users List (CRUD)</h2>
                    <div class="ult_users_section_actions">
                        <button class="btn btn-success btn-sm" t-on-click="createUser">
                            <i class="fa fa-plus"></i> Create User
                        </button>
                        <button class="btn btn-info btn-sm" t-on-click="openUsersList">
                            <i class="fa fa-list"></i> Open Full List
                        </button>
                    </div>
                </div>
                
                <!-- Advanced Filters -->
                <div class="ult_users_filters">
                    <div class="ult_filter_group">
                        <label>Search:</label>
                        <input type="text" 
                               class="form-control ult_search_input" 
                               placeholder="Search by name, login, or groups..."
                               t-att-value="state.searchTerm"
                               t-on-input="(ev) => this.onSearchInput(ev)"/>
                    </div>
                    <div class="ult_filter_group">
                        <label>Filter by Group:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterGroup"
                                t-on-change="(ev) => this.onFilterChange('group', ev.target.value)">
                            <option value="all">All Groups</option>
                            <option value="admin">Admin</option>
                            <option value="portal">Portal</option>
                            <option value="internal">Internal</option>
                        </select>
                    </div>
                    <div class="ult_filter_group">
                        <label>Last Login:</label>
                        <select class="form-control ult_filter_select" 
                                t-att-value="state.filterLastLogin"
                                t-on-change="(ev) => this.onFilterChange('lastLogin', ev.target.value)">
                            <option value="all">All</option>
                            <option value="today">Today</option>
                            <option value="week">Last 7 Days</option>
                            <option value="month">Last 30 Days</option>
                            <option value="year">Last Year</option>
                            <option value="never">Never</option>
                        </select>
                    </div>
                </div>

                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>Login</th>
                                <th>Groups</th>
                                <th>Admin</th>
                                <th>Portal</th>
                                <th>Internal</th>
                                <th>Last Login</th>
                                <th>Created Date</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="filteredAccessData" t-as="user" t-key="user.id">
                                <tr>
                                    <td t-esc="user.name"/>
                                    <td t-esc="user.login"/>
                                    <td>
                                        <span class="ult_users_badge" t-esc="user.groups"/>
                                    </td>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="user.isAdmin"
                                               t-on-change="(ev) => this.toggleUserAccess(user, 'admin', ev.target.checked)"/>
                                    </td>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="user.isPortal"
                                               t-on-change="(ev) => this.toggleUserAccess(user, 'portal', ev.target.checked)"/>
                                    </td>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="user.isInternal"
                                               t-on-change="(ev) => this.toggleUserAccess(user, 'internal', ev.target.checked)"/>
                                    </td>
                                    <td t-esc="user.lastLogin"/>
                                    <td t-esc="user.createdDate"/>
                                    <td>
                                        <div class="ult_users_action_buttons">
                                            <button class="btn btn-xs btn-secondary"
                                                    t-on-click="() => this.openAccessRights(user)"
                                                    title="View real access rights (ir.model.access)">
                                                <i class="fa fa-shield"></i> Access
                                            </button>
                                            <button class="btn btn-xs btn-primary" 
                                                    t-on-click="() => this.editUser(user.id)"
                                                    title="Edit User">
                                                <i class="fa fa-edit"></i> Edit
                                            </button>
                                            <button class="btn btn-xs btn-info" 
                                                    t-on-click="() => this.openUserForm(user.id)"
                                                    title="View User">
                                                <i class="fa fa-eye"></i> View
                                            </button>
                                            <button class="btn btn-xs btn-danger" 
                                                    t-on-click="() => this.deleteUser(user.id, user.name)"
                                                    title="Delete User">
                                                <i class="fa fa-trash"></i> Delete
                                            </button>
                                        </div>
                                    </td>
                                </tr>
                            </t>
                            <tr t-if="filteredAccessData.length === 0">
                                <td colspan="9" class="ult_users_empty">No users found</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Real Access Rights (ir.model.access) -->
            <div class="ult_users_section" t-if="state.accessRights.userId">
                <div class="ult_users_section_header">
                    <h2 class="ult_users_section_title">
                        Access Rights (ir.model.access) — <t t-esc="state.accessRights.userName"/>
                    </h2>
                    <div class="ult_users_section_actions">
                        <div class="ult_filter_group">
                            <label>View:</label>
                            <select class="form-control ult_filter_select"
                                    t-att-value="state.accessRights.viewMode"
                                    t-on-change="(ev) => this.setAccessRightsViewMode(ev.target.value)">
                                <option value="summary">Simplified (by App)</option>
                                <option value="details">Detailed (by Rule)</option>
                            </select>
                        </div>
                        <div class="ult_filter_group">
                            <label>Search:</label>
                            <input type="text"
                                   class="form-control ult_search_input"
                                   placeholder="Search model, group, or rule name..."
                                   t-att-value="state.accessRights.search"
                                   t-on-input="(ev) => this.onAccessRightsSearchInput(ev)"/>
                        </div>
                        <div class="ult_filter_group">
                            <label>Page size:</label>
                            <select class="form-control ult_filter_select"
                                    t-att-value="'' + state.accessRights.limit"
                                    t-on-change="(ev) => this.onAccessRightsFilterChange('limit', ev.target.value)">
                                <option value="25">25</option>
                                <option value="50">50</option>
                                <option value="80">80</option>
                                <option value="100">100</option>
                            </select>
                        </div>
                        <button class="btn btn-sm btn-outline-secondary"
                                t-on-click="accessRightsPrevPage"
                                t-att-disabled="state.accessRights.offset === 0">
                            Prev
                        </button>
                        <button class="btn btn-sm btn-outline-secondary"
                                t-on-click="accessRightsNextPage"
                                t-att-disabled="(state.accessRights.offset + state.accessRights.limit) >= state.accessRights.total">
                            Next
                        </button>
                        <span class="ult_users_pager">
                            <t t-esc="state.accessRights.offset + 1"/>-
                            <t t-esc="Math.min(state.accessRights.offset + state.accessRights.limit, state.accessRights.total)"/> /
                            <t t-esc="state.accessRights.total"/>
                        </span>
                    </div>
                </div>

                <div class="ult_users_table_container ult_access_table_container">
                    <div class="ult_users_empty" t-if="state.accessRights.loading">Loading access rights...</div>
                    <div class="ult_users_empty ult_users_error" t-if="!state.accessRights.loading and state.accessRights.error">
                        <t t-esc="state.accessRights.error"/>
                    </div>
                    <!-- Simplified (by app) -->
                    <table class="ult_users_table ult_access_table" t-if="!state.accessRights.loading and !state.accessRights.error and state.accessRights.viewMode === 'summary'">
                        <thead>
                            <tr>
                                <th>App</th>
                                <th>Models</th>
                                <th>View</th>
                                <th>Create</th>
                                <th>Modify</th>
                                <th>Delete</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.accessRights.summaryRows" t-as="s" t-key="s.app">
                                <tr>
                                    <td t-esc="s.app"/>
                                    <td t-esc="s.models_count"/>
                                    <td><input type="checkbox" disabled="1" t-att-checked="s.view"/></td>
                                    <td><input type="checkbox" disabled="1" t-att-checked="s.create"/></td>
                                    <td><input type="checkbox" disabled="1" t-att-checked="s.modify"/></td>
                                    <td><input type="checkbox" disabled="1" t-att-checked="s.delete"/></td>
                                </tr>
                            </t>
                            <tr t-if="state.accessRights.summaryRows.length === 0">
                                <td colspan="6" class="ult_users_empty">No access summary found</td>
                            </tr>
                        </tbody>
                    </table>

                    <!-- Detailed (by rule) -->
                    <table class="ult_users_table ult_access_table" t-if="!state.accessRights.loading and !state.accessRights.error and state.accessRights.viewMode === 'details'">
                        <thead>
                            <tr>
                                <th>Rule</th>
                                <th>Model</th>
                                <th>Model Name</th>
                                <th>Group</th>
                                <th>Read</th>
                                <th>Create</th>
                                <th>Write</th>
                                <th>Delete</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.accessRights.rows" t-as="r" t-key="r.id">
                                <tr>
                                    <td t-esc="r.access_name || ''"/>
                                    <td t-esc="r.model"/>
                                    <td t-esc="r.model_name"/>
                                    <td t-esc="r.group_name"/>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="r.perm_read"
                                               t-att-disabled="!!state.accessRights.saving[r.id]"
                                               t-on-change="(ev) => this.toggleAccessRulePerm(r.id, 'perm_read', ev.target.checked)"/>
                                    </td>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="r.perm_create"
                                               t-att-disabled="!!state.accessRights.saving[r.id]"
                                               t-on-change="(ev) => this.toggleAccessRulePerm(r.id, 'perm_create', ev.target.checked)"/>
                                    </td>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="r.perm_write"
                                               t-att-disabled="!!state.accessRights.saving[r.id]"
                                               t-on-change="(ev) => this.toggleAccessRulePerm(r.id, 'perm_write', ev.target.checked)"/>
                                    </td>
                                    <td>
                                        <input type="checkbox"
                                               t-att-checked="r.perm_unlink"
                                               t-att-disabled="!!state.accessRights.saving[r.id]"
                                               t-on-change="(ev) => this.toggleAccessRulePerm(r.id, 'perm_unlink', ev.target.checked)"/>
                                    </td>
                                </tr>
                            </t>
                            <tr t-if="state.accessRights.rows.length === 0">
                                <td colspan="8" class="ult_users_empty">No access rules found</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- POS Sessions Section with Advanced Search -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">POS Sessions (Advanced Search)</h2>
                <PosSessionsSearch/>
            </div>

            <!-- Session Logs Section with Advanced Search -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Session Logs (Advanced Search)</h2>
                <SessionLogsSearch/>
            </div>
        </div>

        <div class="ult_users_dashboard_loading" t-if="state.loading">
            <div class="ult_users_loading_spinner"></div>
            <p>Loading users data...</p>
        </div>
    </div>
`;

