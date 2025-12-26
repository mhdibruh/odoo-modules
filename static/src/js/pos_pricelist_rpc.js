/** @odoo-module **/

/**
 * Get RPC service from order
 * @param {Object} order - Order object
 * @returns {Object|null} RPC service or null
 */
export function getRpcService(order) {
    // Method 1: Try this.pos.env.services.rpc
    if (order.pos && order.pos.env && order.pos.env.services && order.pos.env.services.rpc) {
        return order.pos.env.services.rpc;
    }
    // Method 2: Try this.env.services.rpc
    if (order.env && order.env.services && order.env.services.rpc) {
        return order.env.services.rpc;
    }
    // Method 3: Try this.pos.connection.rpc (if available)
    if (order.pos && order.pos.connection && order.pos.connection.rpc) {
        return order.pos.connection.rpc.bind(order.pos.connection);
    }
    
    return null;
}

/**
 * Get session ID from order
 * @param {Object} order - Order object
 * @returns {Number|null} Session ID or null
 */
export function getSessionId(order) {
    // Method 1: Try this.pos_session_id (Order model property)
    if (order.pos_session_id) {
        return order.pos_session_id;
    }
    // Method 2: Try this.pos.pos_session.id
    if (order.pos && order.pos.pos_session && order.pos.pos_session.id) {
        return order.pos.pos_session.id;
    }
    // Method 3: Try global odoo.pos_session_id
    if (typeof odoo !== 'undefined' && odoo.pos_session_id) {
        return odoo.pos_session_id;
    }
    
    return null;
}

/**
 * Load pricelist via RPC
 * @param {Object} order - Order object
 * @param {Number} pricelistId - Pricelist ID to load
 * @param {Function} onSuccess - Success callback (pricelistData)
 * @param {Function} onError - Error callback (error)
 */
export function loadPricelistViaRpc(order, pricelistId, onSuccess, onError) {
    const rpcService = getRpcService(order);
    const sessionId = getSessionId(order);
    
    if (!rpcService || !sessionId) {
        if (onError) {
            onError(new Error('RPC service or session ID not available'));
        }
        return;
    }
    
    // RPC call: first arg is list of record IDs [sessionId], second is pricelist_id
    rpcService({
        model: 'pos.session',
        method: 'get_pricelist_by_id',
        args: [[sessionId], pricelistId],
    }).then(function(pricelistData) {
        if (pricelistData && onSuccess) {
            onSuccess(pricelistData);
        } else if (onError) {
            onError(new Error('Pricelist data not returned'));
        }
    }).catch(function(error) {
        console.error('[PRICELIST] Error loading pricelist via RPC:', error);
        if (onError) {
            onError(error);
        }
    });
}

