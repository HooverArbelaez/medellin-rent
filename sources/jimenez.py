from . import catalog

name = "Jiménez Asociados"
host = "https://www.jimenezasociados.com.co"


def collect():
    return catalog.collect(name, host)
