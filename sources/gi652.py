from . import catalog

name = "652 GI"
host = "https://652gi.com"


def collect():
    return catalog.collect(name, host)
