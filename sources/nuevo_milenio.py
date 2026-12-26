from . import catalog

name = "Nuevo Milenio"
host = "https://arrendamientosnuevomilenio.com"


def collect():
    return catalog.collect(name, host)
