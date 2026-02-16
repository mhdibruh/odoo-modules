/** @odoo-module **/

/**
 * Synchronize pagination between Sale and Sapress tables
 * When one table paginates, the other table paginates to the same page
 */
(function() {
    'use strict';

    function syncPagination() {
        const matchedTables = document.querySelector('.sapress-matched-tables');
        if (!matchedTables) {
            return;
        }

        const saleTable = matchedTables.querySelector('.sapress-sale-table');
        const sapressTable = matchedTables.querySelector('.sapress-sapress-table');
        
        if (!saleTable || !sapressTable) {
            return;
        }

        const salePager = saleTable.querySelector('.o_list_pager');
        const sapressPager = sapressTable.querySelector('.o_list_pager');
        
        // Only need sale pager - sapress pager is hidden but we still need to sync
        if (!salePager) {
            return;
        }
        
        // Hide sapress pager if it exists (CSS should handle this, but double-check)
        if (sapressPager) {
            sapressPager.style.display = 'none';
        }

        // Function to get current page from pager
        function getCurrentPage(pager) {
            const pageInput = pager.querySelector('input.o_pager_limit, input[type="number"]');
            if (pageInput) {
                return parseInt(pageInput.value) || 1;
            }
            // Fallback: try to get from pager text
            const pagerText = pager.textContent || '';
            const match = pagerText.match(/(\d+)\s*-\s*(\d+)/);
            if (match) {
                return Math.ceil(parseInt(match[1]) / 15); // Assuming 15 per page
            }
            return 1;
        }

        // Function to set page on pager
        function setPage(pager, page) {
            const pageInput = pager.querySelector('input.o_pager_limit, input[type="number"]');
            if (pageInput) {
                const currentPage = parseInt(pageInput.value) || 1;
                if (currentPage !== page) {
                    pageInput.value = page;
                    // Trigger input event
                    const inputEvent = new Event('input', { bubbles: true });
                    pageInput.dispatchEvent(inputEvent);
                    // Trigger change event
                    const changeEvent = new Event('change', { bubbles: true });
                    pageInput.dispatchEvent(changeEvent);
                }
            }
        }

        // Function to click navigation button
        function clickNavButton(pager, action) {
            const button = pager.querySelector(`button[data-pager-action="${action}"], button.o_pager_button[data-pager-action="${action}"]`);
            if (button && !button.disabled) {
                button.click();
            }
        }

        // Sync pagination when Sale table paginates (only visible pager)
        const saleNavButtons = salePager.querySelectorAll('button[data-pager-action], button.o_pager_button');
        saleNavButtons.forEach(button => {
            button.addEventListener('click', function(e) {
                const action = button.getAttribute('data-pager-action');
                if (action && sapressPager) {
                    // Wait a bit for the page to update, then sync
                    setTimeout(() => {
                        // Click the same button on sapress pager to sync
                        clickNavButton(sapressPager, action);
                    }, 100);
                }
            });
        });

        // Also sync on page input changes in Sale pager
        const salePageInput = salePager.querySelector('input.o_pager_limit, input[type="number"]');
        
        if (salePageInput && sapressPager) {
            salePageInput.addEventListener('change', function() {
                const page = parseInt(this.value) || 1;
                // Trigger the same page change on sapress pager
                const sapressPageInput = sapressPager.querySelector('input.o_pager_limit, input[type="number"]');
                if (sapressPageInput) {
                    sapressPageInput.value = page;
                    const changeEvent = new Event('change', { bubbles: true });
                    sapressPageInput.dispatchEvent(changeEvent);
                }
            });
        }
        
        // Listen for pager limit changes (rows per page)
        const saleLimitSelect = salePager.querySelector('select.o_pager_limit');
        if (saleLimitSelect && sapressPager) {
            saleLimitSelect.addEventListener('change', function() {
                const limit = this.value;
                const sapressLimitSelect = sapressPager.querySelector('select.o_pager_limit');
                if (sapressLimitSelect && sapressLimitSelect.value !== limit) {
                    sapressLimitSelect.value = limit;
                    const changeEvent = new Event('change', { bubbles: true });
                    sapressLimitSelect.dispatchEvent(changeEvent);
                }
            });
        }
    }

    // Run when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function() {
            setTimeout(syncPagination, 1000);
        });
    } else {
        setTimeout(syncPagination, 1000);
    }

    // Watch for dynamic content (Odoo loads views dynamically)
    const observer = new MutationObserver(function(mutations) {
        if (document.querySelector('.sapress-matched-tables')) {
            setTimeout(syncPagination, 500);
        }
    });
    
    if (document.body) {
        observer.observe(document.body, {
            childList: true,
            subtree: true
        });
    }
})();
