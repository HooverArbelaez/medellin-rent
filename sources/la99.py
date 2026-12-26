from . import catalog

name = "La 99"
host = "https://www.arrendamientosla99.com"


def collect():
    return catalog.collect(name, host)
