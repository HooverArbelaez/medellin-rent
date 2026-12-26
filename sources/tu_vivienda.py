from . import catalog

name = "Tu Vivienda"
host = "https://www.tuvivienda.com.co"


def collect():
    return catalog.collect(name, host)
