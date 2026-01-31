/** @odoo-module **/

import { Component, useState, useRef, onMounted, onWillUnmount, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

/**
 * Notifications & Alerts Center Component
 * Displays real-time notifications and alerts with severity levels
 */
export class NotificationsCenter extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.notificationRef = useRef("notificationCenter");
        
        this.state = useState({
            notifications: [],
            alerts: [],
            unreadCount: 0,
            isOpen: false,
            loading: false,
        });

        this.refreshTimer = null;
        
        onMounted(() => {
            this.loadNotifications();
            this.startAutoRefresh();
            // Close dropdown when clicking outside
            document.addEventListener('click', this.handleClickOutside.bind(this));
        });
        
        onWillUnmount(() => {
            this.stopAutoRefresh();
            document.removeEventListener('click', this.handleClickOutside.bind(this));
        });
    }

    async loadNotifications() {
        try {
            this.state.loading = true;
            const result = await this.rpc("/dashboard/get_notifications", {});
            
            if (result && result.success) {
                // Backend returns alerts and notifications with same structure
                this.state.alerts = result.alerts || [];
                // Filter out alerts from notifications to avoid duplicates
                const alertIds = new Set((result.alerts || []).map(a => a.id));
                this.state.notifications = (result.notifications || []).filter(n => !alertIds.has(n.id));
                
                // Calculate unread count (alerts are always unread until resolved)
                const unreadAlerts = this.state.alerts.length;
                const unreadNotifications = (this.state.notifications || []).filter(n => !n.read).length;
                this.state.unreadCount = unreadAlerts + unreadNotifications;
            } else {
                console.warn("⚠️ Failed to load notifications:", result?.error);
                this.state.notifications = [];
                this.state.alerts = [];
                this.state.unreadCount = 0;
            }
        } catch (error) {
            console.error("❌ Error loading notifications:", error);
            this.state.notifications = [];
            this.state.alerts = [];
            this.state.unreadCount = 0;
        } finally {
            this.state.loading = false;
        }
    }

    startAutoRefresh() {
        // Refresh every 60 seconds
        this.refreshTimer = setInterval(() => {
            this.loadNotifications();
        }, 60000);
    }

    stopAutoRefresh() {
        if (this.refreshTimer) {
            clearInterval(this.refreshTimer);
            this.refreshTimer = null;
        }
    }

    toggleNotifications(ev) {
        if (ev) {
            ev.stopPropagation();
        }
        this.state.isOpen = !this.state.isOpen;
        // Don't auto-mark as read when opening - let user decide
    }

    async markAsRead(notificationId) {
        try {
            await this.rpc("/dashboard/mark_notification_read", {
                notification_id: notificationId,
            });
            
            // Check if it's an alert
            const alert = this.state.alerts.find(a => a.id === notificationId);
            if (alert) {
                // Remove alert from list (it's now resolved)
                this.state.alerts = this.state.alerts.filter(a => a.id !== notificationId);
                this.state.unreadCount = Math.max(0, this.state.unreadCount - 1);
            } else {
                // It's a regular notification
                const notification = this.state.notifications.find(n => n.id === notificationId);
                if (notification) {
                    notification.read = true;
                    this.state.unreadCount = Math.max(0, this.state.unreadCount - 1);
                }
            }
        } catch (error) {
            console.error("Error marking notification as read:", error);
        }
    }

    async markAllAsRead() {
        try {
            await this.rpc("/dashboard/mark_all_notifications_read", {});
            // Clear all alerts (they're now resolved)
            this.state.alerts = [];
            // Mark all notifications as read
            this.state.notifications.forEach(n => n.read = true);
            this.state.unreadCount = 0;
        } catch (error) {
            console.error("Error marking all notifications as read:", error);
        }
    }

    async handleNotificationClick(notification) {
        await this.markAsRead(notification.id);
        
        if (notification.action) {
            await this.action.doAction(notification.action);
        }
    }

    getSeverityIcon(severity) {
        const icons = {
            'critical': '🔴',
            'warning': '🟡',
            'info': '🔵',
            'success': '🟢',
        };
        return icons[severity] || '🔵';
    }

    getSeverityClass(severity) {
        return `ult_notification_${severity}`;
    }

    formatTime(dateString) {
        if (!dateString) return '';
        try {
            const date = new Date(dateString);
            const now = new Date();
            const diffMs = now - date;
            const diffMins = Math.floor(diffMs / 60000);
            
            if (diffMins < 1) return 'Just now';
            if (diffMins < 60) return `${diffMins}m ago`;
            const diffHours = Math.floor(diffMins / 60);
            if (diffHours < 24) return `${diffHours}h ago`;
            const diffDays = Math.floor(diffHours / 24);
            return `${diffDays}d ago`;
        } catch (e) {
            return '';
        }
    }

    handleClickOutside(event) {
        if (this.notificationRef.el && !this.notificationRef.el.contains(event.target)) {
            this.state.isOpen = false;
        }
    }
}

NotificationsCenter.template = xml`
    <div class="ult_notifications_center" t-ref="notificationCenter">
        <button 
            class="ult_notifications_toggle"
            t-on-click.stop="(ev) => this.toggleNotifications(ev)"
            t-att-class="state.isOpen ? 'active' : ''">
            <i class="fa fa-bell"></i>
            <span class="ult_notifications_badge" t-if="state.unreadCount > 0" t-esc="state.unreadCount"/>
        </button>
        
        <div class="ult_notifications_dropdown" t-if="state.isOpen" t-on-click.stop="">
            <div class="ult_notifications_header">
                <h3>Notifications</h3>
                <button class="btn btn-xs btn-link" t-on-click="markAllAsRead" t-if="state.unreadCount > 0">
                    Mark all as read
                </button>
            </div>
            
            <div class="ult_notifications_list">
                <t t-if="state.loading">
                    <div class="ult_notifications_loading">Loading...</div>
                </t>
                <t t-elif="state.notifications.length === 0 and state.alerts.length === 0">
                    <div class="ult_notifications_empty">No notifications</div>
                </t>
                <t t-else="">
                    <!-- Alerts First -->
                    <t t-foreach="state.alerts" t-as="alert" t-key="alert.id">
                        <div 
                            class="ult_notification_item ult_notification_alert"
                            t-att-class="getSeverityClass(alert.severity)"
                            t-on-click="() => this.handleNotificationClick(alert)">
                            <div class="ult_notification_icon" t-esc="getSeverityIcon(alert.severity)"/>
                            <div class="ult_notification_content">
                                <div class="ult_notification_title" t-esc="alert.name"/>
                                <div class="ult_notification_message" t-esc="alert.message"/>
                                <div class="ult_notification_time" t-esc="formatTime(alert.create_date)"/>
                            </div>
                            <div class="ult_notification_actions">
                                <button 
                                    class="btn btn-xs btn-link"
                                    t-on-click.stop="() => this.markAsRead(alert.id)">
                                    <i class="fa fa-check"></i>
                                </button>
                            </div>
                        </div>
                    </t>
                    
                    <!-- Regular Notifications -->
                    <t t-foreach="state.notifications" t-as="notification" t-key="notification.id">
                        <div 
                            class="ult_notification_item"
                            t-att-class="notification.read ? 'read' : 'unread'"
                            t-on-click="() => this.handleNotificationClick(notification)">
                            <div class="ult_notification_icon" t-esc="getSeverityIcon(notification.severity || 'info')"/>
                            <div class="ult_notification_content">
                                <div class="ult_notification_title" t-esc="notification.name || notification.title || 'Notification'"/>
                                <div class="ult_notification_message" t-esc="notification.message || ''"/>
                                <div class="ult_notification_time" t-esc="formatTime(notification.create_date)"/>
                            </div>
                            <div class="ult_notification_actions" t-if="!notification.read">
                                <button 
                                    class="btn btn-xs btn-link"
                                    t-on-click.stop="() => this.markAsRead(notification.id)">
                                    <i class="fa fa-check"></i>
                                </button>
                            </div>
                        </div>
                    </t>
                </t>
            </div>
        </div>
    </div>
`;

NotificationsCenter.props = {};

