"""Post-init hook to update sequence prefix and initialize mail.thread."""

from odoo import api, SUPERUSER_ID


def post_init_hook(cr, registry):
    """Update sequence prefix and initialize mail.thread fields."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    # Update sequence prefix to FAC-SAPR/ if it exists with old prefix
    sequences = env["ir.sequence"].search([("code", "=", "sapress.bon")])
    for sequence in sequences:
        if sequence.prefix != "FAC-SAPR/":
            sequence.write({"prefix": "FAC-SAPR/"})
    
    # Initialize mail.thread fields on existing records if needed
    # This ensures chatter works on records created before mail.thread was added
    Bon = env["sapress.bon"]
    BonLine = env["sapress.bon.line"]
    
    # Touch existing records to initialize mail.thread fields
    if Bon.search_count([]) > 0:
        # This will initialize message_follower_ids and related fields
        env["mail.followers"]._add_followers(
            Bon._name,
            Bon.search([]).ids,
            {Bon.search([]).ids[0]: [(4, env.user.partner_id.id)]},
            {},
            skip_existing=True,
        )
    
    if BonLine.search_count([]) > 0:
        env["mail.followers"]._add_followers(
            BonLine._name,
            BonLine.search([]).ids,
            {BonLine.search([]).ids[0]: [(4, env.user.partner_id.id)]},
            {},
            skip_existing=True,
        )