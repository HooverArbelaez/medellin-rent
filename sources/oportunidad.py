from . import catalog

name = "Oportunidad Inmobiliaria"
host = "https://www.oportunidadinmobiliaria.com"


def collect():
    return catalog.collect(name, host)
