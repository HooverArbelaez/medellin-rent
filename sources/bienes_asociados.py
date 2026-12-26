from . import catalog

name = "Bienes y Asociados"
host = "https://www.bienesyasociados.co"


def collect():
    return catalog.collect(name, host)
