from . import catalog

name = "Metrópolis"
host = "https://www.arrendamientosmetropolis.com.co"


def collect():
    return catalog.collect(name, host)
