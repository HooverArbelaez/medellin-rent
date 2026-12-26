from . import catalog

name = "Futurama"
host = "https://arrendamientosfuturama.com"


def collect():
    return catalog.collect(name, host)
