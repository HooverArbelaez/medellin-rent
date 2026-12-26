from . import catalog

name = "Casa Baluarte"
host = "https://www.inmobiliariacasabaluarte.com"


def collect():
    return catalog.collect(name, host)
