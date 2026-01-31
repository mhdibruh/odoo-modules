"""Server-side models for search_serial_pos.

Intentionally empty: POS lot/serial resolution is done client-side via RPC to
avoid preloading lots (which can be very large) into the POS payload.
"""
