/** @odoo-module **/

import { Component, onMounted, useState, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { DashboardUtils } from "./dashboard_utils";

export class UsersDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.rpc = useService("rpc");
        this.state = useState({
            loading: true,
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
        });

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
            
            console.log("✅ All users data loaded successfully");
        } catch (error) {
            console.error("❌ Error loading users data:", error);
        } finally {
            this.state.loading = false;
        }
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

    get DashboardUtils() {
        return DashboardUtils;
    }
}

UsersDashboard.template = xml`
    <div class="ult_users_dashboard_container">
        <div class="ult_users_dashboard_header">
            <h1>Users Dashboard</h1>
            <div class="ult_users_dashboard_actions">
                <button class="btn btn-primary" t-on-click="refreshData">Refresh</button>
            </div>
        </div>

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
                            <t t-foreach="state.accessData" t-as="user" t-key="user.id">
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
                            <tr t-if="state.accessData.length === 0">
                                <td colspan="9" class="ult_users_empty">No users found</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- POS Sessions Section -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">POS Sessions</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Session Name</th>
                                <th>User</th>
                                <th>Config</th>
                                <th>State</th>
                                <th>Start At</th>
                                <th>Stop At</th>
                                <th>Balance</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.posSessions" t-as="session" t-key="session.id">
                                <tr>
                                    <td t-esc="session.name"/>
                                    <td t-esc="session.user"/>
                                    <td t-esc="session.config"/>
                                    <td>
                                        <span class="ult_users_status" t-att-class="'ult_users_status_' + session.state.toLowerCase()" t-esc="session.state"/>
                                    </td>
                                    <td t-esc="session.startAt"/>
                                    <td t-esc="session.stopAt"/>
                                    <td t-esc="DashboardUtils.formatCurrency(session.balance)"/>
                                </tr>
                            </t>
                            <tr t-if="state.posSessions.length === 0">
                                <td colspan="7" class="ult_users_empty">No POS sessions found</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Session Logs Section -->
            <div class="ult_users_section">
                <h2 class="ult_users_section_title">Session Logs</h2>
                <div class="ult_users_table_container">
                    <table class="ult_users_table">
                        <thead>
                            <tr>
                                <th>Date</th>
                                <th>Name</th>
                                <th>Function</th>
                                <th>Message</th>
                                <th>Path</th>
                            </tr>
                        </thead>
                        <tbody>
                            <t t-foreach="state.sessionLogs" t-as="log" t-key="log.id">
                                <tr>
                                    <td t-esc="log.date"/>
                                    <td t-esc="log.name"/>
                                    <td t-esc="log.func"/>
                                    <td class="ult_users_log_message" t-esc="log.message"/>
                                    <td class="ult_users_log_path" t-esc="log.path"/>
                                </tr>
                            </t>
                            <tr t-if="state.sessionLogs.length === 0">
                                <td colspan="5" class="ult_users_empty">No session logs found</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <div class="ult_users_dashboard_loading" t-if="state.loading">
            <div class="ult_users_loading_spinner"></div>
            <p>Loading users data...</p>
        </div>
    </div>
`;

