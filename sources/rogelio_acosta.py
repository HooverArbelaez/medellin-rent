from . import catalog

name = "Rogelio Acosta"
host = "https://www.arrendamientosrogelioacosta.com"


def collect():
    return catalog.collect(name, host)
