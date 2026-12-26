from . import catalog

name = "Integridad"
host = "https://www.arrendamientosintegridad.com.co"


def collect():
    return catalog.collect(name, host)
