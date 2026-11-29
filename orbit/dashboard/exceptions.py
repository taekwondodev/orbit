"""Horizon imports this module through the panel's enabled file while reading
its settings: it must import nothing from Horizon.
"""


class OrbitError(Exception):
    status = 503


class OrbNotFound(OrbitError):
    status = 404


class OrbitUnauthorized(OrbitError):
    status = 401
