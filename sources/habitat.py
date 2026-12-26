from . import catalog

name = "Hábitat Grupo"
host = "https://www.habitatgrupo.com"


def collect():
    return catalog.collect(name, host)
