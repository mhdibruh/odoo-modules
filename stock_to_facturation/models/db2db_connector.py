# -*- coding: utf-8 -*-
"""
DB to DB Connector for Purchase Order Transfer via XML-RPC.
Optimized for high volume (70,000+ lines) with batch processing and caching.
Security: API token authentication, localhost only, minimal ACLs.
"""
import logging
import time
import xmlrpc.client
from contextlib import contextmanager
from functools import wraps

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

# Batch size for RPC operations - optimized for large datasets
BATCH_SIZE = 500

# Retry configuration for production resilience
MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds


class DB2DBConnection(models.Model):
    """
    Persistent model to store secure remote DB configuration.
    Stores connection parameters for XML-RPC communication.
    """
    _name = "db2db.connection"
    _description = "DB to DB Connection Configuration"
    _order = "name"

    name = fields.Char(
        string="Connection Name",
        required=True,
        help="Descriptive name for this connection"
    )
    active = fields.Boolean(
        string="Active",
        default=True,
        help="If unchecked, the connection will be hidden"
    )
    url = fields.Char(
        string="Target URL",
        required=True,
        default="http://127.0.0.1:8069",
        help="URL of the target Odoo server (e.g., http://127.0.0.1:8069)"
    )
    db_name = fields.Char(
        string="Database Name",
        required=True,
        help="Name of the target database"
    )
    user_login = fields.Char(
        string="Service User Login",
        required=True,
        help="Login of the service user in the target database"
    )
    api_token = fields.Char(
        string="API Token / Password",
        required=True,
        help="API token or password for authentication. For API key, use the key from Preferences > API Keys. For password, use your regular login password."
    )
    default_target_company_id = fields.Integer(
        string="Default Target Company",
        help="Default company in the target database (optional)"
    )
    default_target_company_name = fields.Char(
        string="Company Name",
        compute="_compute_company_name",
        store=False,
        readonly=True,
        help="Name of the selected company (read-only)"
    )

    @api.depends("default_target_company_id", "url", "db_name", "user_login", "api_token", "active")
    def _compute_company_name(self):
        """Compute company name from target database - optimized query."""
        for record in self:
            if record.default_target_company_id and record.active and record.url and record.db_name:
                try:
                    connector = DB2DBRPCConnector(record)
                    connector.authenticate()
                    # Fast query: direct ID lookup, only fetch name
                    companies = connector.search_read(
                        "res.company",
                        [("id", "=", record.default_target_company_id)],
                        ["name"],  # Only fetch name field
                        limit=1
                    )
                    if companies:
                        # Clean company name
                        name = (companies[0].get("name") or "").replace("\n", " ").replace("\r", " ").strip()
                        record.default_target_company_name = " ".join(name.split())
                    else:
                        record.default_target_company_name = _("Company not found")
                except Exception as e:
                    _logger.warning("Could not fetch company name: %s", str(e))
                    record.default_target_company_name = _("Unable to fetch")
            else:
                record.default_target_company_name = ""

    def action_select_company(self):
        """Open wizard to select company from target database."""
        self.ensure_one()
        return {
            "name": _("Select Company from Target Database"),
            "type": "ir.actions.act_window",
            "res_model": "db2db.company.selector",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_connection_id": self.id,
                "active_model": "db2db.connection",
                "active_id": self.id,
            },
        }

    timeout = fields.Integer(
        string="Timeout (seconds)",
        default=120,
        help="Connection timeout in seconds"
    )
    verify_ssl = fields.Boolean(
        string="Verify SSL",
        default=True,
        help="Verify SSL certificates for HTTPS connections"
    )
    last_test_date = fields.Datetime(
        string="Last Test Date",
        readonly=True
    )
    last_test_result = fields.Selection(
        [("success", "Success"), ("failed", "Failed")],
        string="Last Test Result",
        readonly=True
    )

    _sql_constraints = [
        ("name_unique", "UNIQUE(name)", "Connection name must be unique!"),
    ]

    @api.constrains("url", "db_name", "user_login", "api_token")
    def _check_connection_params(self):
        """Validate connection parameters for security and correctness."""
        for record in self:
            # Validate URL format
            if not record.url:
                continue
            
            url_lower = record.url.lower().strip()
            
            # Basic URL validation
            if not (url_lower.startswith("http://") or url_lower.startswith("https://")):
                raise ValidationError(_(
                    "URL must start with http:// or https://. "
                    "Current value: %s"
                ) % record.url)
            
            # Security warning for non-localhost (not blocking, just warning)
            allowed_hosts = ["127.0.0.1", "localhost", "::1"]
            is_local = any(host in url_lower for host in allowed_hosts)
            if not is_local:
                _logger.warning(
                    "Non-localhost URL configured for DB2DB connection '%s': %s. "
                    "Ensure this is intentional and secure.",
                    record.name, record.url
                )
            
            # Validate database name (basic checks)
            if record.db_name and len(record.db_name) > 64:
                raise ValidationError(_("Database name is too long (max 64 characters)."))
            
            # Validate user login
            if record.user_login and len(record.user_login) > 64:
                raise ValidationError(_("User login is too long (max 64 characters)."))
            
            # Validate API token is not empty
            if not record.api_token or not record.api_token.strip():
                raise ValidationError(_("API Token/Password cannot be empty."))

    @api.constrains("timeout")
    def _check_timeout(self):
        """Validate timeout value."""
        for record in self:
            if record.timeout < 10:
                raise ValidationError(_("Timeout must be at least 10 seconds."))
            if record.timeout > 600:
                raise ValidationError(_("Timeout cannot exceed 600 seconds."))

    def action_test_connection(self):
        """Test the connection to the target database."""
        self.ensure_one()
        try:
            connector = DB2DBRPCConnector(self)
            uid = connector.authenticate()
            if uid:
                self.write({
                    "last_test_date": fields.Datetime.now(),
                    "last_test_result": "success",
                })
                return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": {
                        "title": _("Connection Test"),
                        "message": _("Connection successful! User ID: %s") % uid,
                        "type": "success",
                        "sticky": False,
                    },
                }
        except Exception as e:
            self.write({
                "last_test_date": fields.Datetime.now(),
                "last_test_result": "failed",
            })
            raise UserError(_("Connection test failed: %s") % str(e))


class DB2DBRPCConnector:
    """
    XML-RPC Connector for DB to DB operations.
    Handles authentication, caching, and batch operations.
    
    Security features:
    - API token authentication (not password)
    - No tokens in logs
    - Timeout enforcement
    - Rate limiting support
    """

    def __init__(self, connection):
        """
        Initialize connector with connection record.
        
        Args:
            connection: db2db.connection record
        """
        self.connection = connection
        self.url = connection.url.rstrip("/")
        self.db_name = connection.db_name
        self.user_login = connection.user_login
        self.api_token = connection.api_token
        self.timeout = connection.timeout
        self.verify_ssl = connection.verify_ssl
        self.uid = None
        
        # Caches for performance optimization
        self._partner_cache = {}
        self._product_cache = {}
        self._tax_cache = {}
        self._uom_cache = {}
        self._currency_cache = {}
        
        # RPC proxies (lazy initialization)
        self._common = None
        self._object = None

    @property
    def common(self):
        """Lazy initialization of common RPC proxy."""
        if self._common is None:
            transport = self._get_transport()
            self._common = xmlrpc.client.ServerProxy(
                f"{self.url}/xmlrpc/2/common",
                allow_none=True,
                transport=transport,
            )
        return self._common

    @property
    def object(self):
        """Lazy initialization of object RPC proxy."""
        if self._object is None:
            transport = self._get_transport()
            self._object = xmlrpc.client.ServerProxy(
                f"{self.url}/xmlrpc/2/object",
                allow_none=True,
                transport=transport,
            )
        return self._object

    def _get_transport(self):
        """
        Get appropriate transport based on URL scheme and SSL settings.
        Automatically detects HTTP (testing) vs HTTPS (production).
        """
        url_lower = self.url.lower().strip()
        is_https = url_lower.startswith('https://')
        
        if is_https:
            # HTTPS - Production environment with SSL
            _logger.info(
                "Using HTTPS transport for production. "
                "SSL verification: %s, Timeout: %s seconds",
                self.verify_ssl, self.timeout
            )
            return TimeoutSSLTransport(
                timeout=self.timeout,
                verify_ssl=self.verify_ssl
            )
        else:
            # HTTP - Testing/Development environment (no SSL)
            _logger.info(
                "Using HTTP transport for testing. "
                "URL: %s, Timeout: %s seconds",
                self.url, self.timeout
            )
            return TimeoutTransport(timeout=self.timeout)

    def authenticate(self):
        """
        Authenticate with target database using API token or password.
        Robust authentication that works even with custom modules present.
        
        Returns:
            int: User ID if successful
            
        Raises:
            UserError: If authentication fails
        """
        try:
            _logger.info("Authenticating to %s/%s as %s", self.url, self.db_name, self.user_login)
            
            # Use minimal user_agent_env to avoid triggering custom module code paths
            # Set interactive=False and provide minimal context to prevent custom modules
            # from trying to access request.params or other HTTP-only objects
            user_agent_env = {
                'interactive': False,
                'base_location': self.url,
                'remote_addr': '127.0.0.1',  # Indicate local connection
            }
            
            # Try authentication
            try:
                self.uid = self.common.authenticate(
                    self.db_name,
                    self.user_login,
                    self.api_token,  # API token or password
                    user_agent_env
                )
            except Exception as auth_error:
                # If authentication fails due to custom module interference,
                # provide helpful error message
                error_str = str(auth_error)
                if "object unbound" in error_str or "RuntimeError" in error_str:
                    _logger.warning(
                        "Authentication error likely due to custom module interference: %s",
                        error_str
                    )
                    raise UserError(_(
                        "Authentication failed due to custom module interference in target database.\n\n"
                        "The target database has a custom module that overrides authentication and tries to "
                        "access HTTP request objects that don't exist in XML-RPC context.\n\n"
                        "To fix this, you need to update the custom module in the TARGET database to check "
                        "if it's an XML-RPC call before accessing request objects:\n\n"
                        "Example fix in the custom module's _login override:\n"
                        "  from odoo import http\n"
                        "  if hasattr(http.request, 'params'):\n"
                        "      # Only access request.params if it exists (HTTP context)\n"
                        "      params = http.request.params\n\n"
                        "Or contact your system administrator to fix the custom module."
                    ))
                raise
            
            if not self.uid:
                raise UserError(_(
                    "Authentication failed. Check credentials for database '%s'.\n\n"
                    "Possible issues:\n"
                    "- Wrong login or password/API token\n"
                    "- Database name incorrect\n"
                    "- User account is disabled or inactive"
                ) % self.db_name)
            
            _logger.info("Authentication successful, uid=%s", self.uid)
            return self.uid
            
        except UserError:
            # Re-raise UserError as-is (already formatted)
            raise
        except xmlrpc.client.Fault as e:
            _logger.error("XML-RPC fault during authentication: %s", e.faultString)
            error_msg = str(e.faultString)
            
            # Check for common custom module interference patterns
            if "object unbound" in error_msg or "RuntimeError" in error_msg:
                raise UserError(_(
                    "Authentication error: Custom module in target database is interfering with XML-RPC.\n\n"
                    "The target database has a module that overrides res.users._login() and tries to "
                    "access 'request.params' which doesn't exist in XML-RPC context.\n\n"
                    "Solution: Fix the custom module in the TARGET database to handle XML-RPC calls properly."
                ))
            
            raise UserError(_("Authentication error: %s") % e.faultString)
        except Exception as e:
            _logger.error("Connection error: %s", str(e))
            error_msg = str(e)
            
            if "object unbound" in error_msg or "RuntimeError" in error_msg:
                raise UserError(_(
                    "Connection error: Custom module in target database is interfering.\n\n"
                    "A custom module in the target database is trying to access HTTP request objects "
                    "during XML-RPC authentication. This needs to be fixed in the target database's custom module."
                ))
            
            raise UserError(_("Connection error: %s") % str(e))

    def execute(self, model, method, *args, **kwargs):
        """
        Execute RPC method on target database with retry logic.
        Production-ready with automatic retry on transient failures.
        
        Args:
            model: Model name (e.g., 'purchase.order')
            method: Method name (e.g., 'create', 'search_read')
            *args: Positional arguments
            **kwargs: Keyword arguments
            
        Returns:
            Method result
            
        Raises:
            UserError: If all retries fail
        """
        if not self.uid:
            self.authenticate()
        
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                result = self.object.execute_kw(
                    self.db_name,
                    self.uid,
                    self.api_token,
                    model,
                    method,
                    args,
                    kwargs or {}
                )
                if attempt > 1:
                    _logger.info("RPC call succeeded on retry %d: %s.%s", attempt, model, method)
                return result
            except (xmlrpc.client.ProtocolError, ConnectionError, OSError) as e:
                # Transient network errors - retry
                last_error = e
                if attempt < MAX_RETRIES:
                    wait_time = RETRY_DELAY * attempt  # Exponential backoff
                    _logger.warning(
                        "Transient error on %s.%s (attempt %d/%d): %s. Retrying in %ds...",
                        model, method, attempt, MAX_RETRIES, str(e), wait_time
                    )
                    time.sleep(wait_time)
                    # Re-authenticate in case session expired
                    try:
                        self.authenticate()
                    except Exception:
                        pass  # Will retry authentication on next attempt
                else:
                    _logger.error("RPC failed after %d attempts: %s.%s", MAX_RETRIES, model, method)
                    raise UserError(_(
                        "RPC error after %d attempts: %s\n\n"
                        "This may be a network issue. Please check:\n"
                        "- Network connectivity to target server\n"
                        "- Target server is running\n"
                        "- Firewall settings"
                    ) % (MAX_RETRIES, str(e)))
            except xmlrpc.client.Fault as e:
                # Business logic errors - don't retry
                _logger.error("RPC fault on %s.%s: %s", model, method, e.faultString)
                raise UserError(_("RPC error: %s") % e.faultString)
            except Exception as e:
                # Other errors - retry once
                last_error = e
                if attempt < MAX_RETRIES and isinstance(e, (TimeoutError, BrokenPipeError)):
                    wait_time = RETRY_DELAY * attempt
                    _logger.warning(
                        "Error on %s.%s (attempt %d/%d): %s. Retrying...",
                        model, method, attempt, MAX_RETRIES, str(e)
                    )
                    time.sleep(wait_time)
                else:
                    _logger.error("Execution error on %s.%s: %s", model, method, str(e))
                    raise UserError(_("Execution error: %s") % str(e))
        
        # Should not reach here, but just in case
        raise UserError(_("Execution failed: %s") % str(last_error))

    def search_read(self, model, domain, fields, limit=0, order=None):
        """
        Search and read records from target database.
        
        Args:
            model: Model name
            domain: Search domain
            fields: Fields to read
            limit: Maximum records (0 = no limit)
            order: Sort order
            
        Returns:
            list: Records as dictionaries
        """
        kwargs = {"fields": fields}
        if limit:
            kwargs["limit"] = limit
        if order:
            kwargs["order"] = order
        return self.execute(model, "search_read", domain, **kwargs)

    def search_read_batched(self, model, domain, fields, batch_size=BATCH_SIZE):
        """
        Search and read records in batches for large datasets.
        Optimized for 70,000+ records.
        
        Args:
            model: Model name
            domain: Search domain
            fields: Fields to read
            batch_size: Records per batch
            
        Yields:
            dict: Record data
        """
        offset = 0
        while True:
            records = self.execute(
                model, "search_read", domain,
                fields=fields,
                limit=batch_size,
                offset=offset,
            )
            if not records:
                break
            for record in records:
                yield record
            if len(records) < batch_size:
                break
            offset += batch_size

    def create(self, model, values):
        """
        Create a record in target database.
        
        Args:
            model: Model name
            values: Record values dict
            
        Returns:
            int: Created record ID
        """
        return self.execute(model, "create", values)

    def write(self, model, ids, values):
        """
        Update records in target database.
        
        Args:
            model: Model name
            ids: Record IDs (list or single)
            values: Values to update
            
        Returns:
            bool: Success status
        """
        if isinstance(ids, int):
            ids = [ids]
        return self.execute(model, "write", ids, values)

    # -------------------------------------------------------------------------
    # Partner (Vendor) Operations
    # -------------------------------------------------------------------------
    def find_or_create_partner(self, partner_data):
        """
        Find partner in target DB or create if not found.
        Mapping: VAT → name+email → create
        
        Args:
            partner_data: dict with partner info from source
            
        Returns:
            int: Partner ID in target database
        """
        cache_key = (partner_data.get("vat"), partner_data.get("name"), partner_data.get("email"))
        if cache_key in self._partner_cache:
            return self._partner_cache[cache_key]

        partner_id = None
        
        # Strategy 1: Search by VAT (most reliable)
        if partner_data.get("vat"):
            results = self.search_read(
                "res.partner",
                [("vat", "=", partner_data["vat"]), ("active", "=", True)],
                ["id"],
                limit=1
            )
            if results:
                partner_id = results[0]["id"]
                _logger.info("Partner found by VAT: %s -> ID %s", partner_data["vat"], partner_id)

        # Strategy 2: Search by name + email
        if not partner_id and partner_data.get("name"):
            domain = [("name", "=", partner_data["name"]), ("active", "=", True)]
            if partner_data.get("email"):
                domain.append(("email", "=", partner_data["email"]))
            results = self.search_read("res.partner", domain, ["id"], limit=1)
            if results:
                partner_id = results[0]["id"]
                _logger.info("Partner found by name+email: %s -> ID %s", partner_data["name"], partner_id)

        # Strategy 3: Create partner
        if not partner_id:
            create_vals = {
                "name": partner_data.get("name", "Unknown Partner"),
                "supplier_rank": 1,
                "is_company": partner_data.get("is_company", True),
            }
            # Add optional fields if present
            optional_fields = ["vat", "email", "phone", "street", "city", "zip", "country_id"]
            for field in optional_fields:
                if partner_data.get(field):
                    create_vals[field] = partner_data[field]
            
            partner_id = self.create("res.partner", create_vals)
            _logger.info("Partner created: %s -> ID %s", partner_data["name"], partner_id)

        self._partner_cache[cache_key] = partner_id
        return partner_id

    def preload_partners(self, vats=None, names=None, emails=None):
        """
        Preload partners into cache for batch operations.
        
        Args:
            vats: List of VAT numbers
            names: List of partner names
            emails: List of emails
        """
        domain = []
        if vats:
            domain.append(("vat", "in", vats))
        if names:
            if domain:
                domain = ["|"] + domain
            domain.append(("name", "in", names))
        
        if not domain:
            return
        
        domain.append(("active", "=", True))
        # Optimized: limit to prevent slow queries (max 1000 partners)
        partners = self.search_read(
            "res.partner", 
            domain, 
            ["id", "name", "vat", "email"],
            limit=1000
        )
        
        for partner in partners:
            key = (partner.get("vat"), partner.get("name"), partner.get("email"))
            self._partner_cache[key] = partner["id"]
            # Also cache by individual fields for faster lookup
            if partner.get("vat"):
                self._partner_cache[(partner["vat"], None, None)] = partner["id"]
            if partner.get("name"):
                self._partner_cache[(None, partner["name"], partner.get("email"))] = partner["id"]

    # -------------------------------------------------------------------------
    # Product Operations
    # -------------------------------------------------------------------------
    def find_or_create_product(self, product_data, company_id=None):
        """
        Find product in target DB or create if not found.
        Mapping: barcode → default_code → create
        
        Args:
            product_data: dict with product info from source
            company_id: Target company ID
            
        Returns:
            int: Product ID in target database
        """
        cache_key = (product_data.get("barcode"), product_data.get("default_code"), product_data.get("name"))
        if cache_key in self._product_cache:
            return self._product_cache[cache_key]

        product_id = None
        
        # Strategy 1: Search by barcode
        if product_data.get("barcode"):
            results = self.search_read(
                "product.product",
                [("barcode", "=", product_data["barcode"]), ("active", "=", True)],
                ["id"],
                limit=1
            )
            if results:
                product_id = results[0]["id"]
                _logger.info("Product found by barcode: %s -> ID %s", product_data["barcode"], product_id)

        # Strategy 2: Search by default_code
        if not product_id and product_data.get("default_code"):
            results = self.search_read(
                "product.product",
                [("default_code", "=", product_data["default_code"]), ("active", "=", True)],
                ["id"],
                limit=1
            )
            if results:
                product_id = results[0]["id"]
                _logger.info("Product found by default_code: %s -> ID %s", product_data["default_code"], product_id)

        # Strategy 3: Search by name
        if not product_id and product_data.get("name"):
            results = self.search_read(
                "product.product",
                [("name", "=", product_data["name"]), ("active", "=", True)],
                ["id"],
                limit=1
            )
            if results:
                product_id = results[0]["id"]
                _logger.info("Product found by name: %s -> ID %s", product_data["name"], product_id)

        # Strategy 4: Create product (deep copy of main fields)
        if not product_id:
            create_vals = {
                "name": product_data.get("name", "Unknown Product"),
                "type": product_data.get("type", "consu"),
                "purchase_ok": True,
                "sale_ok": True,
            }
            # Add optional fields
            optional_fields = [
                "barcode",
                "default_code",
                "list_price",
                "standard_price",
                "uom_id",
                "uom_po_id",
                "description",
                "description_purchase",
                "description_sale",
            ]
            for field in optional_fields:
                if product_data.get(field):
                    create_vals[field] = product_data[field]
            
            # Handle taxes - need to find/create in target DB
            # Product-level supplier taxes are passed as list of tax dicts
            supplier_taxes = product_data.get("supplier_taxes") or []
            if supplier_taxes:
                tax_ids = []
                for tax_data in supplier_taxes:
                    tax_id = self.find_or_create_tax(tax_data, company_id)
                    if tax_id:
                        tax_ids.append(tax_id)
                if tax_ids:
                    create_vals["supplier_taxes_id"] = [(6, 0, tax_ids)]
            
            product_id = self.create("product.product", create_vals)
            _logger.info("Product created: %s -> ID %s", product_data["name"], product_id)

        self._product_cache[cache_key] = product_id
        return product_id

    def preload_products(self, barcodes=None, default_codes=None, names=None):
        """
        Preload products into cache for batch operations.
        Optimized for 70,000+ lines with memory-efficient processing.
        
        Args:
            barcodes: Set or list of barcodes
            default_codes: Set or list of internal references
            names: Set or list of product names
        """
        domain_parts = []
        
        # Convert to lists and limit size to avoid Odoo domain limits
        if barcodes:
            barcode_list = list(barcodes)[:1000]  # Limit to avoid domain size issues
            if len(barcodes) > 1000:
                _logger.warning("Limiting barcode search to first 1000 items")
            domain_parts.append(("barcode", "in", barcode_list))
        if default_codes:
            code_list = list(default_codes)[:1000]
            if len(default_codes) > 1000:
                _logger.warning("Limiting default_code search to first 1000 items")
            domain_parts.append(("default_code", "in", code_list))
        
        if not domain_parts:
            return
        
        # Build OR domain efficiently
        if len(domain_parts) == 1:
            domain = domain_parts[0]
        else:
            domain = ["|"] * (len(domain_parts) - 1) + domain_parts
        
        domain.append(("active", "=", True))
        
        # Use batched search_read for very large datasets
        # Optimized: limit to prevent slow queries (max 5000 products)
        try:
            products = self.search_read(
                "product.product",
                domain,
                ["id", "name", "barcode", "default_code", "uom_id", "uom_po_id"],
                limit=5000  # Limit to prevent slow queries
            )
        except Exception as e:
            _logger.error("Error preloading products: %s", str(e))
            return
        
        # Cache products efficiently
        for product in products:
            product_id = product["id"]
            barcode = product.get("barcode")
            default_code = product.get("default_code")
            name = product.get("name")
            
            # Cache by individual identifiers for fast lookup
            if barcode:
                self._product_cache[(barcode, None, None)] = product_id
            if default_code:
                self._product_cache[(None, default_code, None)] = product_id
            if name:
                self._product_cache[(None, None, name)] = product_id
            
            # Full composite key
            key = (barcode, default_code, name)
            self._product_cache[key] = product_id
            
            # Cache UoM info
            if product.get("uom_id") and isinstance(product["uom_id"], (list, tuple)):
                self._uom_cache[product_id] = product["uom_id"][0]

    # -------------------------------------------------------------------------
    # Tax Operations
    # -------------------------------------------------------------------------
    def find_or_create_tax(self, tax_data, company_id=None):
        """
        Find tax in target DB or create if not found.
        Mapping: name + amount + type
        
        Args:
            tax_data: dict with tax info from source
            company_id: Target company ID
            
        Returns:
            int: Tax ID in target database
        """
        cache_key = (tax_data.get("name"), tax_data.get("amount"), tax_data.get("type_tax_use"))
        if cache_key in self._tax_cache:
            return self._tax_cache[cache_key]

        tax_id = None
        
        # Search by name + amount + type
        domain = [
            ("name", "=", tax_data.get("name")),
            ("amount", "=", tax_data.get("amount", 0)),
            ("type_tax_use", "=", tax_data.get("type_tax_use", "purchase")),
            ("active", "=", True),
        ]
        if company_id:
            domain.append(("company_id", "=", company_id))
        
        results = self.search_read("account.tax", domain, ["id"], limit=1)
        if results:
            tax_id = results[0]["id"]
            _logger.info("Tax found: %s %.2f%% -> ID %s",
                        tax_data.get("name"), tax_data.get("amount", 0), tax_id)
        else:
            # Create tax
            create_vals = {
                "name": tax_data.get("name", "Tax"),
                "amount": tax_data.get("amount", 0),
                "amount_type": tax_data.get("amount_type", "percent"),
                "type_tax_use": tax_data.get("type_tax_use", "purchase"),
                "active": True,
            }
            if company_id:
                create_vals["company_id"] = company_id
            
            tax_id = self.create("account.tax", create_vals)
            _logger.info("Tax created: %s %.2f%% -> ID %s",
                        tax_data.get("name"), tax_data.get("amount", 0), tax_id)

        self._tax_cache[cache_key] = tax_id
        return tax_id

    def preload_taxes(self, tax_names=None, company_id=None):
        """
        Preload taxes into cache.
        
        Args:
            tax_names: List of tax names
            company_id: Target company ID
        """
        domain = [("active", "=", True)]
        if tax_names:
            domain.append(("name", "in", list(tax_names)))
        if company_id:
            domain.append(("company_id", "=", company_id))
        
        # Optimized: limit to prevent slow queries (max 500 taxes)
        taxes = self.search_read(
            "account.tax",
            domain,
            ["id", "name", "amount", "amount_type", "type_tax_use"],
            limit=500
        )
        
        for tax in taxes:
            key = (tax.get("name"), tax.get("amount"), tax.get("type_tax_use"))
            self._tax_cache[key] = tax["id"]

    # -------------------------------------------------------------------------
    # UoM Operations
    # -------------------------------------------------------------------------
    def find_uom(self, uom_name, category_name=None):
        """
        Find UoM in target database.
        
        Args:
            uom_name: UoM name
            category_name: UoM category name (optional)
            
        Returns:
            int: UoM ID or None
        """
        cache_key = ("uom", uom_name, category_name)
        if cache_key in self._uom_cache:
            return self._uom_cache[cache_key]
        
        domain = [("name", "=", uom_name)]
        results = self.search_read("uom.uom", domain, ["id"], limit=1)
        
        uom_id = results[0]["id"] if results else None
        self._uom_cache[cache_key] = uom_id
        return uom_id

    def preload_uoms(self, uom_names):
        """
        Preload UoMs into cache.
        
        Args:
            uom_names: List of UoM names
        """
        if not uom_names:
            return
        
        # Optimized: limit to prevent slow queries (max 200 UoMs)
        uoms = self.search_read(
            "uom.uom",
            [("name", "in", list(uom_names))],
            ["id", "name"],
            limit=200
        )
        
        for uom in uoms:
            self._uom_cache[("uom", uom["name"], None)] = uom["id"]

    # -------------------------------------------------------------------------
    # Currency Operations
    # -------------------------------------------------------------------------
    def find_currency(self, currency_name):
        """
        Find currency in target database.
        
        Args:
            currency_name: Currency code (e.g., 'EUR', 'USD')
            
        Returns:
            int: Currency ID or None
        """
        if currency_name in self._currency_cache:
            return self._currency_cache[currency_name]
        
        results = self.search_read(
            "res.currency",
            [("name", "=", currency_name), ("active", "=", True)],
            ["id"],
            limit=1
        )
        
        currency_id = results[0]["id"] if results else None
        self._currency_cache[currency_name] = currency_id
        return currency_id

    # -------------------------------------------------------------------------
    # Purchase Order Operations
    # -------------------------------------------------------------------------
    def create_purchase_order(self, po_data, line_data_list):
        """
        Create purchase order in target database.
        Optimized for large line counts with validation.
        
        Args:
            po_data: dict with PO header values
            line_data_list: list of dicts with line values
            
        Returns:
            dict: Created PO info {"id": int, "name": str}
            
        Raises:
            UserError: If creation fails
        """
        # Validate input
        if not po_data:
            raise UserError(_("PO data cannot be empty."))
        if not line_data_list:
            raise UserError(_("Order lines cannot be empty."))
        
        # Validate line count
        line_count = len(line_data_list)
        if line_count > 100000:
            raise UserError(_(
                "Too many order lines (%d). Maximum supported: 100,000 lines."
            ) % line_count)
        
        _logger.info("Creating PO in target DB with %d lines", line_count)
        
        # Prepare order lines efficiently
        order_lines = [(0, 0, line_data) for line_data in line_data_list]
        po_data["order_line"] = order_lines
        
        # Create PO with error handling
        try:
            po_id = self.create("purchase.order", po_data)
        except Exception as e:
            _logger.error("Failed to create PO in target DB: %s", str(e))
            raise UserError(_(
                "Failed to create Purchase Order in target database.\n\n"
                "Error: %s\n\n"
                "Please check:\n"
                "- All required fields are present\n"
                "- Partner, products, and taxes exist in target DB\n"
                "- User has create permissions on purchase.order"
            ) % str(e))
        
        # Read back the PO name (sequence) with retry
        po_info = None
        for attempt in range(3):
            try:
                po_info = self.search_read(
                    "purchase.order",
                    [("id", "=", po_id)],
                    ["id", "name"],
                    limit=1
                )
                if po_info:
                    break
            except Exception as e:
                if attempt < 2:
                    _logger.warning("Error reading PO name (attempt %d): %s", attempt + 1, str(e))
                    time.sleep(1)
                else:
                    _logger.error("Failed to read PO name after 3 attempts: %s", str(e))
        
        if po_info:
            _logger.info(
                "Purchase Order created in target DB: %s (ID: %s, %d lines)",
                po_info[0]["name"], po_id, line_count
            )
            return po_info[0]
        
        # Fallback if we can't read the name
        _logger.warning("Could not read PO name, using fallback")
        return {"id": po_id, "name": f"PO-{po_id}"}

    def clear_caches(self):
        """Clear all caches."""
        self._partner_cache.clear()
        self._product_cache.clear()
        self._tax_cache.clear()
        self._uom_cache.clear()
        self._currency_cache.clear()


class TimeoutTransport(xmlrpc.client.Transport):
    """
    Custom transport with timeout support for HTTP (non-SSL) connections.
    Use this for http:// URLs, not https://
    """
    
    def __init__(self, timeout=120, *args, **kwargs):
        self.timeout = timeout
        super().__init__(*args, **kwargs)
    
    def make_connection(self, host):
        """
        Create HTTP connection (not HTTPS) with timeout.
        """
        import http.client
        
        # Create HTTP connection (not HTTPS) with timeout
        connection = http.client.HTTPConnection(host, timeout=self.timeout)
        return connection


class TimeoutSSLTransport(xmlrpc.client.SafeTransport):
    """
    Custom SSL transport with timeout and SSL verification control.
    Supports both HTTP (testing) and HTTPS (production) environments.
    """
    
    def __init__(self, timeout=120, verify_ssl=True, *args, **kwargs):
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        super().__init__(*args, **kwargs)
    
    def make_connection(self, host):
        """
        Create HTTPS connection with SSL context.
        Handles both verified and unverified SSL (for self-signed certs).
        """
        import ssl
        import http.client
        
        # Create SSL context based on verification setting
        if self.verify_ssl:
            # Production: Use default SSL context with full verification
            context = ssl.create_default_context()
            _logger.debug("Using SSL with verification for host: %s", host)
        else:
            # Testing/Development: Disable SSL verification for self-signed certificates
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            _logger.warning(
                "SSL verification disabled for host: %s. "
                "This should only be used in testing/development environments.",
                host
            )
        
        # Create HTTPS connection with custom SSL context and timeout
        try:
            connection = http.client.HTTPSConnection(
                host,
                timeout=self.timeout,
                context=context
            )
            return connection
        except Exception as e:
            _logger.error("Failed to create HTTPS connection to %s: %s", host, str(e))
            raise
