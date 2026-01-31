# -*- coding: utf-8 -*-
import base64
import html
import unicodedata
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools.image import image_data_uri
from odoo.tools.misc import file_open, format_datetime, formatLang
from markupsafe import Markup


def convert_french_to_html_entities(text):
    """
    Convert French accented characters to HTML entities.
    This ensures 100% compatibility with wkhtmltopdf regardless of encoding.
    Returns Markup object so QWeb doesn't escape the entities.
    """
    if not text:
        return text
    
    if isinstance(text, bytes):
        text = text.decode('utf-8', errors='replace')
    
    # Normalize Unicode first
    text = unicodedata.normalize('NFC', text)
    
    # Convert French characters to HTML entities
    # This mapping covers all common French accented characters
    french_to_entity = {
        'é': '&eacute;', 'è': '&egrave;', 'ê': '&ecirc;', 'ë': '&euml;',
        'à': '&agrave;', 'â': '&acirc;', 'ä': '&auml;',
        'ù': '&ugrave;', 'û': '&ucirc;', 'ü': '&uuml;',
        'ô': '&ocirc;', 'ö': '&ouml;',
        'î': '&icirc;', 'ï': '&iuml;',
        'ç': '&ccedil;',
        'É': '&Eacute;', 'È': '&Egrave;', 'Ê': '&Ecirc;', 'Ë': '&Euml;',
        'À': '&Agrave;', 'Â': '&Acirc;', 'Ä': '&Auml;',
        'Ù': '&Ugrave;', 'Û': '&Ucirc;', 'Ü': '&Uuml;',
        'Ô': '&Ocirc;', 'Ö': '&Ouml;',
        'Î': '&Icirc;', 'Ï': '&Iuml;',
        'Ç': '&Ccedil;',
    }
    
    # Perform replacements
    for char, entity in french_to_entity.items():
        text = text.replace(char, entity)
    
    # Return as Markup so QWeb treats it as safe HTML and doesn't escape entities
    return Markup(text)


def ensure_utf8_safe(text):
    """
    Ensure text is UTF-8 normalized for proper encoding.
    HTML entity conversion happens later in ir_actions_report.py
    after template rendering to avoid double-escaping issues.
    """
    if not text:
        return text
    
    if isinstance(text, bytes):
        text = text.decode('utf-8', errors='replace')
    
    # Normalize Unicode characters (NFD to NFC) to ensure proper encoding
    try:
        text = unicodedata.normalize('NFC', text)
        # Verify it can be encoded to UTF-8
        text.encode('utf-8')
        return text
    except (UnicodeEncodeError, UnicodeDecodeError):
        # Fallback: remove accents if encoding still fails
        try:
            # Remove diacritics (accents) as last resort
            text = ''.join(
                c for c in unicodedata.normalize('NFD', text)
                if unicodedata.category(c) != 'Mn'
            )
            return text.encode('utf-8').decode('utf-8')
        except Exception:
            # Ultimate fallback: replace problematic chars
            return text.encode('ascii', errors='replace').decode('ascii')


WARRANTY_TERMS_FR = """
Politique de retour

Pour garantir le suivi et le bon traitement des colis qui nous parviennent, une autorisation de retour est nécessaire au préalable.

Vous pouvez demander une autorisation de retour en cas de rétraction (voir les conditions ci-dessous) ou si vous avez reçu un produit défectueux ou pour un produit reçu endommagé ou abimé.


En cas de rétraction

Vous pouvez demander le retour de la totalité ou partie de la commande pour les produits éligibles au retour et remboursement dans un délai de 7 jours suivant la date de livraison.

Un retour et remboursement peut être demandé pour rétractation, les produits ci-dessous ne sont pas éligibles au retour et remboursement pour motif de rétractation :

- Produits sous blister ouvert.
- Les ordinateurs assemblés.

Merci de bien se renseigner avant de confirmer votre commande. En cas de doute vous pouvez vous renseigner auprès de notre service client.

Si vous avez changé d'avis et que vous souhaitez vous rétracter, les frais de retour sont à votre charge.


En cas de produit défectueux ou endommagé

Pour toute demande de retour SAV, vous devez contacter notre service après-vente afin de valider l'éligibilité de votre retour et vous assigner un numéro de retour ainsi que le formulaire de retour et l’étiquette et bon d’enlèvement nécessaires pour le ramassage de votre produit. Une fois de possession de ces pièces, merci de suivre les étapes suivantes :

1. Imprimez l'étiquette retour et deux copies de bon d'enlèvement (une copie sera cachetée par l'agent de ramassage et restera chez vous)
2. Joignez le formulaire retour et échanges à vos articles dans le colis.
3. Attachez l'étiquette de retour au colis, assurez-vous de la coller à un endroit bien visible.

Une fois votre colis est prêt, les quelques consignes suivantes garantiront un traitement optimal :

·         Le retour de produits est organisé gratuitement et un livreur vous contactera pour ramasser le colis dans un délai maximale de 7 jours après validation de retour. Merci de vous assurer que le colis est bien emballé et scellé dans l'emballage d'origine ou un autre emballage (carton, sachet) ;

·         Les emballages d'origine doivent être conservés, autant que possible. Eux seuls permettent d'assurer le transport du produit dans de bonnes conditions. Nous attirons particulièrement votre attention sur les emballages de périphériques (écrans, casques, souris et claviers) et de boitier PC, qui sont difficiles à remplacer ;

·         Les étiquettes apposées sur les produits par le constructeur sont indispensables pour bénéficier pleinement de la garantie ;

·         Emballez les éléments avec des matériaux absorbant les chocs. Disposés en quantité suffisante tout autour de l'objet, ils éviteront toute détérioration de votre produit durant son acheminement ;

·         Faites apparaitre clairement le numéro de retour à l'extérieur du colis (près de l'adresse d'expédition, précédé de la mention "SAV" en gros caractères) ;

·         Les pièces doivent être retournées dans leur état d'origine (boîtes, câbles, etc.), hormis spécification contraire du technicien lors de la création du dossier de retour ;
"""


class ReportPosWarranty(models.AbstractModel):
    _name = "report.warranty_print.report_pos_warranty"
    _description = "POS Warranty PDF Report"

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env["pos.order"].browse(docids).exists()

        logo_uri = False
        # Keep logo static (module image) but embed as data URI for wkhtmltopdf reliability.
        try:
            with file_open("warranty_print/static/src/img/image.png", "rb") as f:
                # image_data_uri expects base64-encoded bytes, so encode the raw PNG bytes first
                logo_bytes = f.read()
                logo_base64 = base64.b64encode(logo_bytes)
                logo_uri = image_data_uri(logo_base64)
        except (IOError, OSError, Exception):
            # If logo file is missing or unreadable, continue without it
            logo_uri = False

        warranty_end_by_id = {}
        for order in docs:
            dt = fields.Datetime.to_datetime(order.date_order) if order.date_order else False
            warranty_end_by_id[order.id] = (dt + relativedelta(years=1)) if dt else False

        # Helper function for safe datetime formatting
        def format_datetime_safe(dt_value):
            if not dt_value:
                return ""
            return format_datetime(self.env, dt_value, dt_format="short")

        # Helper function for formatLang that binds env
        def formatLang_safe(value, **kwargs):
            if value is None or value is False:
                return ""
            return formatLang(self.env, value, **kwargs)

        # Helper function for safe value display (handles None, empty strings, etc.)
        def safe_str(value):
            if value is None or value == "" or value is False:
                return ""
            return str(value)

        # Convert warranty terms French characters to HTML entities
        # Wrap in Markup so t-esc/t-out doesn't escape the entities
        warranty_terms_utf8 = convert_french_to_html_entities(WARRANTY_TERMS_FR)

        return {
            "doc_ids": docs.ids,
            "doc_model": "pos.order",
            "docs": docs,
            "logo_uri": logo_uri,
            "warranty_terms": warranty_terms_utf8,
            "warranty_end_by_id": warranty_end_by_id,
            "format_datetime": format_datetime_safe,
            "formatLang": formatLang_safe,
            "safe_str": safe_str,
        }

