from . import catalog

name = "Trianon"
host = "https://www.inmobiliariatrianon.com"


def collect():
    return catalog.collect(name, host)
