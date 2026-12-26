from . import catalog

name = "Ramírez H"
host = "https://www.arrendamientosramirezh.com.co"


def collect():
    return catalog.collect(name, host)
