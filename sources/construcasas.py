from . import catalog

name = "Construcasas"
host = "https://www.construcasas.com.co"


def collect():
    return catalog.collect(name, host)


def parse(html, i):
    return catalog.parse(html, i, name, host)
