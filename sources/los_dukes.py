from . import catalog

name = "Los Dukes"
host = "https://www.inmobiliarialosdukes.co"


def collect():
    return catalog.collect(name, host)
